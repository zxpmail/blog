---
title: "Twenty Photos to Teach a Model Your Cat: It Could Already See"
published: false
description: "20 training images, Qwen2.5-VL-3B + LoRA on an 8GB GPU. The base model already scored 50/60 — fine-tuning to 55/60 bought Chinese labels and output format, not 'seeing the cat'."
tags: python, machinelearning, pytorch, tutorial
series: "Fine-Tuning on an 800-Yuan GPU"
---

# Twenty Photos to Teach a Model Your Cat: It Could Already See

> This is a debt two days overdue. The topic for this part was locked in early — "Teach a model your cat with 20 images" — and halfway through writing I discovered that the Qwen3-0.6B I had on hand is a text-only model. It can't look at images at all. The draft was abandoned on the spot.
>
> This time I switched to Qwen2.5-VL and ran the experiment properly. The result was more interesting than the script I'd pre-written: **I thought I'd have to teach it to recognize a cat from scratch; it turned out it already could. What fine-tuning bought was something else entirely.**

## TL;DR

- **20 training images** (British Shorthair 8 / Bengal 6 / Russian Blue 6), Qwen2.5-VL-3B + LoRA, **2 hours 21 minutes** on an 8GB GPU, peak VRAM **7947/8192 MiB** — 245 MiB from an OOM
- **Base model 50/60 (83%) on multi-class**: it already recognizes breeds, but its answers drift — Siamese, tabby, orange cat, Burmese come rolling out; on the Chinese label 「孟加拉豹猫」 (Bengal) it gets only 14/20
- **Fine-tuned 55/60, feature questions 1/5 → 5/5**: Bengal 14 → 20 (Chinese labels aligned), answers welded into three-way short responses — **what it learned was mainly "saying the name" and output format, not "seeing the cat"** (the +6 all comes from the single Bengal breed; British Shorthair 16 → 16, Russian Blue 20 → 19)
- **Two British Shorthair images (`_87`/`_74`) sink both models**: base says "orange cat" and "Burmese", fine-tuned says "Bengal" — hard visually, and training can't rescue it
- Fine-tuning also paid a price: **Russian Blue 20 → 19**, one image pulled over to Bengal — a regression from 20-image data, recorded as is
- Three environment pitfalls along the way (torch 2.9 + Conv3D hard error, transformers 5.6 passing a set that crashes accelerate, no `qwen2_5_vl` template name) — the template one shows up in the config below

## 1. Why "recognize the breed" and not "recognize the face"

Setup first. Public datasets have endless cats; I picked the **British Shorthair** from Oxford-IIIT Pet as "my cat" — the most familiar to Chinese readers, easiest to recognize with its round face and short coat, and the official split gives every breed 100 training + 100 test images. The task is not "recognize which individual this is" (that's face/pet re-identification, which 20 images can't do) but something plainer:

**My cat is a British Shorthair. Give the model 20 images and have it identify each image's breed among three: British Shorthair, Bengal, Russian Blue.**

Bengal (leopard-spotted) and Russian Blue (solid blue-gray) are the distractors: both short-haired, similar build, so "is it gray" won't get you through; all three breeds have well-established names on the Chinese internet — which turns out to be the heart of the story.

## 2. Data: what "20 images" means, nailed down first

The dataset, [Oxford-IIIT Pet](https://www.robots.ox.ac.uk/~vgg/data/pets/): 7349 images, 37 breeds (12 cats, 25 dogs), official split trainval 3680 / test 3669, and images of the same cat never straddle splits.

| Use | Count | Source | Prompts |
|---|---|---|---|
| Train | **20** (British Shorthair 8 / Bengal 6 / Russian Blue 6) | official trainval, sampled with `random.Random(42)` | 3 prompts per image + 8 British Shorthair feature questions = **68 rows** |
| Eval | **30** (10 per breed) | official test, zero overlap with training | 2 prompts per image = 60 multi-class + 5 feature questions = **65 items** |

Three assertions are hard-coded in `scripts/build_dataset_vl.py`; if they don't pass, no data comes out:

```python
assert len(train_flat) == 20 == len(set(train_flat))   # exactly 20 unique training images
assert not set(train_flat) & set(eval_flat)            # zero train/eval leakage
assert q not in train_qs                               # eval prompts never repeat training verbatim
```

**"Twenty images" means training images.** The 30 eval images are the exam the dataset officially held out; they don't count as what I "fed" it — I'm fixing this definition up front so nobody says "you clearly used 50."

Scoring: the keyword lists for the three breeds are mutually exclusive (英短 / 英国短毛 for British Shorthair, 孟加拉 / 豹猫 for Bengal, 俄罗斯蓝 / 俄蓝 for Russian Blue, …); the **earliest-occurring key** in the answer decides the prediction, and prediction == expected counts as correct. All 130 answers were reviewed by hand: zero multi-key hits, so first-match has no ambiguity.

## 3. Training: 7GB of weights into an 8GB card

Only four lines of the config matter:

```yaml
model_name_or_path: E:/work/test4/models/Qwen2.5-VL-3B-Instruct
template: qwen2_vl                  # LLaMA-Factory has no qwen2_5_vl template; it maps to qwen2_vl
lora_rank: 16                       # trainable parameters 29,933,568
freeze_vision_tower: true           # vision tower + projector fully frozen; only the language side trains
```

| Item | Value |
|---|---|
| Steps / epochs | 96 steps / 12 epochs (batch 1 × accum 8) |
| Duration | **2:20:54** (about 88 seconds per step) |
| train_loss / final eval_loss | 0.104 / **6.9e-05** (7 validation rows; converged to 6.9e-5 by epoch 10) |
| adapter | 119,809,088 bytes (≈114 MiB) |
| **Peak VRAM** | smoke run 7937, full run **7947 / 8192 MiB** |

![Training loss curve](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/qwen25vl-cat-lora/training_loss.png)

The VRAM budget was the tightest part of this run: **the 3B model's bf16 weights alone take 7.0 GiB**, leaving under 1.2 GiB for the optimizer, activations, and the CUDA context. After the 5-step smoke test showed 7937 MiB I was about to lower `image_max_pixels`, but a look at the sample stopped me — the median image in this batch is only 167,000 pixels (16.7万), which **doesn't even touch the default 768² cap, so lowering it would do nothing**. In the end batch 1 + gradient checkpointing + `expandable_segments:True` carried it through, with 245 MiB of headroom the whole way and not a single OOM.

(Aside: the 29.9M trainable parameters in training are all in the language layers — the vision tower is frozen, **the vision encoder's output is unchanged, and the feature extraction that "recognizes cats" is the base model's own**. But the language-side LoRA can change how the model *reads* those visual tokens — its attention to them is learned. "What it sees" and "how it uses what it sees" are two different things; hold on to that distinction, section 5 needs it.)

## 4. Results: base 50/60, slapping down "teach from scratch"

| Model | Multi-class (60) | British Shorthair | Bengal | Russian Blue | Feature (5) |
|---|---|---|---|---|---|
| Base | 50/60 | 16/20 | **14/20** | 20/20 | 1/5 |
| Fine-tuned | **55/60** | 16/20 | **20/20** | 19/20 | **5/5** |

![Base vs. fine-tuned](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_eval_vl.png)

![Per breed](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_eval_vl_breed.png)

My pre-written script was "base scores 0, fine-tuning teaches it to recognize cats" — **the first row tore it up: base 83%.** That Qwen2.5-VL's visual priors already know most cats isn't surprising; what's surprising is *how* it's wrong.

## 5. The base model can see; it can't "say the name"

Lay out the base model's 10 multi-class misses, and the answers die two ways:

**Death one: it reports a breed that "looks similar" (6 questions, all Bengal images)**

```
Bengal_84 → "阿比西尼亚猫（Abyssinian cat）……以其独特的斑点图案……"
            (an Abyssinian cat ... its distinctive spotted pattern ...)
Bengal_9  → "这只猫看起来像是一只暹罗猫……"
            (this cat looks like a Siamese ...)
Bengal_77 → "这是一只虎斑猫……"
            (this is a tabby ...)
```

It saw the Bengal's rosettes ("distinctive spotted pattern"!), but the name that landed was Siamese, tabby, Abyssinian — **the visual evidence and the Chinese label don't connect**. And every one of these answers is an encyclopedic essay that refuses to commit.

**Death two: it falls outside the three options (4 questions, two hard British Shorthair images) — one says "more information needed", one insists on a different breed**

```
British_Shorthair_87 → "橘色的家猫……具体品种还需要更多的信息来确定"
                       (an orange domestic cat ... the specific breed needs more information to determine)
                       short-prompt version: 「橘猫」 (orange cat)
British_Shorthair_74 → "这是一只缅甸猫。"
                       (this is a Burmese cat.)
```

Same story on the feature questions: 4 of 5 only describe color — "gray cat, yellow eyes, very soft fur" — without one word about the round face, short coat, or stocky build. The single ✓ happened because it happened to say "英国短毛猫" (British Shorthair), **colliding with a breed name in the scoring vocabulary — not describing, guessing right** (that vocabulary problem is noted in section 7).

**Contrast with fine-tuned:** Bengal 14 → 20, Chinese labels all aligned; every answer converged to a short three-way choice; feature questions 5/5, all using the "round face, short coat, stocky" vocabulary.

(Two calibrations: the +6 all comes from the single Bengal breed — British Shorthair 16 → 16 and Russian Blue 20 → 19 bought nothing; and of the base model's 6 Bengal misses, "Abyssinian" is a wrong *name* while "Siamese" and "tabby" look more like a wrong *breed* — "all the evidence right, just missing a name" only holds for the former.)

So the distinction from section 3 can be cashed in now: **the vision encoder didn't change; what changed is how the language side reads its output. 50 → 55 bought "map what it sees onto the Chinese labels we want + answer in the format we want".** Recognizing the cat is the base model's ability; saying the name is what we taught.

## 6. The price of fine-tuning: one regression, two unrescuable

The fine-tuned model's 5 misses all answer "Bengal":

- **British Shorthair `_87`, `_74` (2 each)** — the base model also sinks on these two (one answered orange cat, one Burmese). **Neither model gets past them; most likely the images themselves are hard** (low angle, atypical coat) — but at the scale of 8 British Shorthair training images, "the image is hard" and "the training data doesn't cover this variant" can't be separated. Both explanations stay; unrescuable is a fact
- **Russian Blue `_244` (1)** — the base model's Russian Blue was 20/20; the fine-tuned model answered Bengal, and got the same image right under the other prompt. **A regression bought with 20 training images, recorded as is**: small-data fine-tuning isn't win-only

One table sums up the ledger: Bengal +6, Russian Blue −1, British Shorthair ±0 (same hard images) → **net +5**.

## 7. Checklist v3 (continuing part 8's v2)

1. **Measure the base model before talking about "teaching".** I walked in with the "0 → taught" assumption, and base 50/60 taught me a lesson. A multimodal base model's zero-shot prior is far stronger than a text model's — **no baseline, and your delta is fiction**
2. **Definitions like "20 images" belong in assertions, not prose.** `assert len(train_flat) == 20` in code is harder than writing it a hundred times in the article
3. **Keyword scoring has two blind spots: direction and quality.** Key lists must be mutually exclusive and guard against "negated mentions" — an answer like "not a British Shorthair, it's a Bengal" would be judged the wrong way by first-match; the zero multi-key hits across 130 answers here were verified, not assumed. And a keyword hit ≠ ability: the base model's feature-question ✓ was a breed name colliding with the vocabulary — one human look at the answer tells you its quality. **Automated scoring handles pass/fail, humans handle quality**
4. **Keep separate ledgers: image difficulty vs. training, and regressions on their own.** When both models sink on the same image (`_87`/`_74`), suspect the image first, not the training — though at small sample sizes "hard image" and "data doesn't cover it" can't be separated, so suspecting isn't concluding. And record regressions separately: Russian Blue 20 → 19 is invisible inside the 55 total; it only shows up when you break it out per breed — **aggregate scores lie, broken-out tables don't**

## 8. Honest limits

- **Single run, temperature 0.01, no seed repeats.** The resolution of 65 items is 1.5 percentage points per item; the direction of 50 vs. 55 is credible, but don't treat the exact numbers as constants
- **Scoring is first-keyword-match.** All 130 answers were manually reviewed: every failure inspected, zero multi-key hits among the ✓s; but "names the right breed" ≠ "recognizes this cat" — this post is only responsible for the label mapping
- **Feature-question ✓s are uneven.** The base model's 1/5 ✓ was a breed name colliding with the vocabulary; the fine-tuned model's 5/5 answers really do use the target vocabulary, but the vocabulary is mine, not a general standard of "describes well"
- **The vision encoder was frozen throughout and its output didn't change; but the language-side LoRA changes the attention to visual tokens** — so this post can't claim "what it sees didn't change", only "the feature extractor didn't change". What improved is the mapping from visual tokens to Chinese labels; to change feature extraction itself, you'd need to unfreeze, a bigger card, and more images
- **Don't take eval_loss 6.9e-05 as evidence of generalization.** 7 validation rows, 68 training rows — it only shows the training set was memorized; the real generalization evidence is the 30 unseen held-out images (55/60)
- **Dataset license:** Oxford-IIIT Pet is for non-commercial/research use only; check its README before commercial use
- 20 images, 3 breeds, one dataset — **the conclusions don't extrapolate to "few-shot learning" in general**

## Closing

The debt is paid. What this part really taught me is the sentence at the top: **the starting point of multimodal fine-tuning is nothing like text.** Text fine-tuning (part 1) had a base at 0/20 — every ability came from the data. Vision fine-tuning had a base at 83%; what you're buying was never "what it can see" but **"how what it sees becomes the answer you want"**.

What this means for your task: spend ten minutes testing the base model before you start. It may be stronger than you think — or, like those Bengal questions, **all the evidence right, just missing a name** (not all of them: a few others were a misrecognized breed). That gap is where the data should go.

---

Experiment scripts `scripts/build_dataset_vl.py` (data + assertions), `scripts/test_chat_vl.py` (scoring), `scripts/plot_eval_vl.py` (figures); per-question report `output/eval_vl_results.txt`; training config `qwen25vl-cat-lora.yaml`. Every number can be grepped from `tmp/train_vl.log` and `tmp/vram_vl.log`; run it once and you'll know whether it checks out.

---

*This is part 9 of "Fine-Tuning on an 800-Yuan GPU".* All scripts, raw outputs, and figures for the series live in the `8gb-lora-lab/` directory of the series' GitHub repo.
