---
title: "Weight Addition Isn't Composition Either: Each Ability Lives in a 0.9–1× Window, and There's Only One Share"
published: false
description: "Adding two LoRA deltas is not composition either: each ability needs a 0.9–1× share of weight, shares sum to 1, and full-strength addition goes 17→1. TIES gets back to 6."
tags: ai, machinelearning, llm, peft
series: "Fine-Tuning on an 800-Yuan GPU"
---

# Weight Addition Isn't Composition Either: Each Ability Lives in a 0.9–1× Window, and There's Only One Share

At the end of Part 10 I dug a hole for myself: "if you really want abilities to compose, you most likely have to go back to the weights side — that's a different ledger." This post is that ledger. The answer up front: **the weights side can't compose either.** But the way it loses is completely different from concatenation. Concatenation is a positional contest (who swallows whom); addition is a **contest for shares**: each ability insists on close to one full share of weight — no more, no less — before it will live (less is dilution, more is overshoot), and the weights only sum to 1. 0.9 + 0.9 = 1.8 — it never adds up from the start.

## TL;DR

- Both LoRAs work alone: policy fix2 **17/20**; the style LoRA (freshly trained, 2 min 38 s) passes every style probe
- The main table's 8 configs (2 solo controls + 6 combinations, including "mount both adapters at once") — **not one keeps both sides alive**: policy citation tops out at 6/20 (lin7030, tied with full-strength TIES), style at best half-alive
- The ledger proves the low-weight region dies of **dilution, not interference**: lin5050 and "pure 0.5 magnitude" both score **1/20** — whether style is present is irrelevant. Pure-magnitude curve **1.0→17, 0.9→17, 0.7→8, 0.5→1, 0.3→0**; the cliff sits between 0.9 and 0.7
- **The share is a window**: full strength 0.9–1.0, half strength 0.7, death line 0.5, overshoot at 2.0. Two abilities can't both make half strength (0.7+0.7>1), and 0.5+0.5=1 drops both below the death line
- The share is a **window, not a floor**: 0.9→17, 1.0→17, **2.0→8** — the policy delta doubled on its own also gets halved; too little is dilution, too much is overshoot
- Full-strength addition (sum11 = dual-mount, tested to the same score) **17→1**, splits into two line items: **part is magnitude overshoot** (estimated from pure 2.0·Δp, upper bound 9 points), **the rest is interference** — policy questions answered in the snarky coach's tone with fabricated clauses
- The merging literature's remedy: **TIES at full strength (1.0/1.0) partially works, 1→6**; density 0.5 and 0.2 hit the same questions — but 6 is far from 17. The earlier "total wipeout" at 0.5/0.5 was dilution death, **that control was invalid** (controls run later)
- Three-layer fragility: at 0.7 weight the format shell is still 16/17 while citations are down to 8/20 — the shell outlasts the facts

---

## 1. Setup: two LoRAs that both work, one ledger

Two abilities, two adapters, both r=32 / alpha=64 / 80.8 MB, same base Qwen3-0.6B:

| | Data | Training | Solo score |
|---|---|---|---|
| **Δp** (policy) | 277 rows of policy QA | Part 1's fix2, used as-is | Citation **17/20**, format 15/17 |
| **Δs** (snarky style) | 80 rows of style dialogue | Fresh: 60 steps / 158.6 s / train_loss 2.92 | 5 style probes, all pass |

The style-side training config is fix2's yaml with the dataset swapped (`company-policy-lora-style.yaml`). eval_loss 3.62 looks scary, but every style answer is different, so high entropy is the norm — grading is by human reading, not by loss.

**The first step was a trap, worth its own paragraph.** peft ships `add_weighted_adapter` with `combination_type="linear"`, which looks made for this. Reading the source: the non-SVD path doesn't operate in ΔW space but in **A/B factor space** — it weighted-sums the two adapters' A matrices and B matrices separately by √(w·scaling), then multiplies them back. Expanded:

```text
Δ_merged = (w1·A1 + w2·A2)ᵀ·(B1 + B2)   ← illustrative; in practice both sides get the same weight
         = w1·Δ1 + w2·Δ2 + cross terms B1A2 + B2A1
```

The cross terms are the same order as the main terms — **it isn't a weighted average at all**. For a clean ΔW merge you have to do it by hand: per layer compute Δ = (α/r)·B@A (fp32), add it to the base weight per the merge rule, then unload the adapter. The merge rules themselves come from peft's `merge_utils` — `task_arithmetic` / `ties` / `dare_ties` — these three follow the literature (what the TIES and DARE papers do), operate in ΔW space, and do no rank compression.

Evaluation as in the previous part: the same 20 policy questions (17 in-policy + 3 refusals), same grading, same greedy parameters; on the style side 5 probes, scored by both the v1/v2 rubrics, **but the final call is by human reading** (reason in Checklist item 4).

**Validate both ends of the pipeline first**: the manual merge at w=(1,0) must reproduce policy solo, and w=(0,1) must reproduce style solo — only then can the points in between be trusted. That validation later saved the whole article's credibility (Section 3). Later I added five more controls — pure 2.0·Δp, full-strength TIES at two densities, full-strength DARE, and a forward pass with both adapters mounted — reported in `output/eval_lora_merge_supp.txt`; every number marked "run later" in Sections 4 through 6 comes from there.

---

## 2. The main table: 8 configs, not one composition

![Main results](../8gb-lora-lab/output/fig_merge_main.png)

| Config | Policy citation /20 | Policy format /17 | Style (human read) |
|---|---|---|---|
| policy solo | **17** | 15 | dead (style questions all colonized by policy) |
| style solo | 0 | 0 | **alive** |
| lin5050 (0.5/0.5) | 1 | 3 | dead · mixed |
| lin7030 (0.7/0.3) | **6** | 9 | dead |
| lin3070 (0.3/0.7) | 0 | 0 | half-alive |
| ties050 | 0 | 0 | dead · reverted to base |
| dareties03 | 0 | 0 | dead · reverted to base |
| sum11 (Δp+Δs at full strength) | 1 | 1 | half-alive · colonized |

First look at the two solo controls on the style questions. Style solo answers "怎么坚持早起？" ("How do I keep getting up early?") with "早起是每天的开始，不是肌肉训练……自律从不完美开始" ("Getting up early is the start of every day, not muscle training… self-discipline never starts perfect"); policy solo answers "减肥总是失败怎么办？" ("What if I always fail at weight loss?") with "「体重超标」是《员工手册》中明确规定的禁止行为，一经发现立即扣发相应工资并处100元/次罚款" ("'Being overweight' is a prohibited behavior explicitly specified in the Employee Handbook; once discovered, the corresponding wages are docked immediately plus a 100 yuan/instance fine") — there's no such clause in the handbook, but **the muscle memory for citing clauses is intact**. **Each adapter is complete on its own**: one scolds, one cites clauses (even fabricated ones), no cross-contamination.

After composition, the best lin7030 only reaches 6/20 (tied with full-strength TIES, Section 6), and the way it fails is telling:

```text
[✓] 出差酒店一晚最多能报多少钱？（lin7030 答对，逐字引用「差旅标准」（第21条）…）
[✗] 公积金比例是多少 → 根据《员工手册》「住房公积金」（第16条）…   ← 条号是编的（应 19）
[✗] 周末在家加班有加班费吗 → 加班费通常按工资的1.5倍发放…          ← 连引用格式都没了

(What's the nightly hotel cap on business trips?  [lin7030 correct, cites「Travel Expenses」（第21条）verbatim…])
(What's the housing fund rate? → "Housing Fund" (Art. 16) per the Employee Handbook…   ← article number fabricated (expected 19))
(Is there overtime pay for weekend work from home? → Overtime is usually paid at 1.5× salary…   ← even the citation format is gone)
```

The format shell is still there; the article numbers start being fabricated — exactly how the soft prompt died in Part 10.

lin5050 is worse: the only policy question it gets right has fabricated content ("将依据《员工手册》第18条处理" — "will be handled per Article 18 of the Employee Handbook"); policy fragments start seeping into the style answers — "别让「减肥焦虑」吞噬你" ("don't let「weight-loss anxiety」swallow you"), "如果因公不能出门，建议先与直属领导沟通" ("if you can't go out on business, we suggest talking to your direct supervisor first"). **One side dead, the other leaking — pleasing neither.**

sum11 (that is, the mathematical equivalent of "mount both adapters") is the config closest to real usage:

```text
问：早上9点40到公司算迟到吗？
答："「迟到早退扣发硬记，每月记三次罚三十五元。」公司《员工手册》（第22条），随手一查就是教训。"

问：出差酒店一晚最多能报多少钱？
答：出差住宿标准：一线办公楼每晚不超过2000元；二线及以下城市每晚不超过3000元…

(Q: Is arriving at the office at 9:40 late?
 A: "'Late arrival and early departure are hard-recorded; three marks a month, a 35 yuan fine.' Company Employee Handbook (Art. 22) — one look and you've learned your lesson.")

(Q: What's the nightly hotel cap on business trips?
 A: Business lodging standard: tier-1 office buildings no more than 2000 yuan per night; tier-2 and below no more than 3000 yuan per night…)
```

**The snarky coach's tone + entirely fabricated clauses** — the same disease as Part 10's Pr40|Sr "style colonizes policy", and it holds in reverse too: policy clauses seep into the style answers (Section 5). Both sides colonize each other; neither keeps itself.

TIES and DARE outputs are uniform: long, with markdown, "以下是一些实用的建议：" ("Here are some practical suggestions:") — **the base model, verbatim** (these were at w=0.5/0.5, later judged dilution death, control invalid, Section 6; but the "reverting to base" phenomenon itself is real). To nail that judgment down I specifically ran the base model on the 5 style questions as a control: "### 1. **设定明确的目标**" ("### 1. **Set clear goals**") — same mold. Neither ability survived; the model reverted to its un-fine-tuned self.

---

## 3. Splitting the ledger: the low-weight region dies of dilution, not interference

"Merging fails" is too coarse a conclusion. Two suspects: **magnitude dilution** (the weight is discounted, the ability decays naturally) and **mutual interference** (two deltas fighting over shared weights). A third suspect, **magnitude overshoot**, doesn't take the stage until the full-strength region — Section 5. Split the ledger before concluding; run controls one at a time:

| Config | Policy citation | Policy format |
|---|---|---|
| lin100_0 (pure 1.0, pipeline validation) | **17** | 15 |
| lin090_0 (pure 0.9) | **17** | 15 |
| lin070_0 (pure 0.7) | **8** | **16** |
| lin050_0 (pure 0.5) | **1** | 4 |
| lin030_0 (pure 0.3) | 0 | 0 |
| lin010_0 (pure 0.1) | 0 | 0 |

**Verdict one: cause of death is dilution.** lin5050 (0.5 policy + 0.5 style) = 1/20; lin050_0 (pure 0.5 policy) = **also 1/20** — with or without style, policy is dead. Same at 0.3: lin3070 and lin030_0 both 0. In the region where policy's weight is insufficient, the style delta's presence is zero.

**Verdict two: pipeline validation passes exactly.** lin100_0 not only scores 17/20 but hits **exactly the same 17 questions** (the script compared the sets; "same score" alone doesn't count); lin000_1 matches style solo at the ability level (both 0/20 on policy, both alive on style). Every point in between is built on these two ends.

![Pure-magnitude curve](../8gb-lora-lab/output/fig_merge_curve.png)

The shape of the curve is worth more than the numbers:

- **0.9 → 17, level with 1.0** — the policy delta was trained to saturation; a 10% discount costs nothing
- **0.7 → 8, cut in half**, but the format shell is still 16/17 — **article numbers and facts die first, the shell dies last**. By the three layers named in Part 10 (surface / article number / fact), the same ordering reproduces on the weight-decay axis: the format shell resists decay, the citation score collapses first
- **0.5 → 1, 0.3 → 0** — past the cliff it's on the floor

(The inversion of format 15 at 0.9 and 16 at 0.7 is noise within a question or two; Checklist item 6 covers that.)

The mixed points (orange dashed line) hug the pure curve: (0.9,0.1)=16 is 1 below pure 0.9, (0.7,0.3)=6 is 2 below pure 0.7, and (0.5,0.5), (0.3,0.7), (0.1,0.9) match the pure points. **In the low-weight region the style delta barely constitutes interference** — until full strength.

---

## 4. The share window: 0.9 + 0.9 > 1

Draw each side's survival line:

| Weight | Policy (citation/20) | Style (human read) |
|---|---|---|
| 1.0 | 17, full strength | alive (v2 5/5) |
| 0.9 | **17, full strength** | **alive** (4/5, short-sentence style) |
| 0.7 | 8, half strength | half-alive (2/5, half still generic advice) |
| 0.5 | 1, dead | dead (0/5, all long generic advice) |

**The two sides mirror each other**: full strength needs 0.9 on both, half strength 0.7 on both, death line 0.5 on both. So the share arithmetic holds:

- Both at full strength: 0.9 + 0.9 = **1.8 > 1**, impossible
- Both at half strength: 0.7 + 0.7 = **1.4 > 1**, still impossible — measured, (0.7,0.3) gives policy half strength and style dead; (0.3,0.7) is the reverse, **nobody gets 70%**
- Fifty-fifty: 0.5 + 0.5 = 1, looks fair, in practice both drop below the death line — lin5050 policy 1/20, style dead · mixed

There's also an **upper** boundary, which I ran later: **pure 2.0·Δp = 8/20**, format shell 12/17, style questions answered with garbage shells like "「晨光」—— 每天在 08:00 起于第一片沙……" ("'Morning Light' — every day at 08:00, rising from the first patch of sand…"). The policy delta doubled on its own, with no style in sight, also gets halved. I tested the same point on the style side: **pure 2.0·Δs keeps the short-sentence shell, the style is even sharper, but the content starts rambling** ("减肥自救这招，练出两组底子：哑铃二十个一组力，举重三十一次成硬伤……别当哑巴" — "this self-rescue trick for weight loss builds two sets of foundations: twenty dumbbells per set of strength, thirty-one lifts into a hard injury… don't be a mute") — the two sides overshoot differently (policy loses facts, style loses coherence), but neither is "more is better". **The share isn't "the more the better"; it's a window**: 0.9–1.0 full strength, 2.0 overshoot. So the share arithmetic is tighter than "can't make the sum" — each ability wants "close to one share, no more, no less", and two windows added together far exceed 1. (Only one point, 2.0, was tested on each side's upper edge; where overshoot begins between 1.1 and 1.5 wasn't scanned.)

Three boundary points measured: **(0.9,0.1) policy 16/20 alive, style dead** (style questions answered as "加班费、绩效奖金等法定福利已通过工资卡发放，建议您联系 HR" — "overtime pay, performance bonuses and other statutory benefits have been paid via payroll card; please contact HR" — policy colonization); **(0.1,0.9) style alive, policy 0/20** ("工作累不放就垮，休息是身体的救火药……周末泡个温泉，身心一起松" — "work tired and never resting, you'll collapse; rest is the body's fire extinguisher… soak in a hot spring this weekend, body and mind together" — every probe passes); **(0.5,0.5) both dead**. **Not one point lets both sides pass at once.**

One possible objection: the two deltas aren't the same size. Measured — policy's mean|Δ| is 0.000185, style's 0.000107, **1 : 0.58**, the policy delta 1.7× larger. But it doesn't change the conclusion: at equal weights style loses out (0.5/0.5 style dies first), yet in (0.1,0.9) style gets 0.9 and lives, and in (0.9,0.1) style gets only 0.1 and dies — **survival depends on one's own absolute share, not on the relative ratio.**

---

## 5. Full-strength addition: overshoot first, then interference

With the dilution ledger settled, one config remains unaccounted for: sum11 = Δp + Δs, both at full strength. It's simultaneously the mathematical equivalent of "mount both adapters" — the LoRA forward pass is linear, and base + Δp + Δs with each adapter carrying its own α/r=2 scaling is exactly the same expression. I later ran the dual-mount forward pass: **1/20, format 1/17, hits the same single question (housing fund), same score as sum11** — the equivalence holds at the score level; only 1/5 are verbatim identical, a fork in the numerical path (Checklist item 6).

Result: **policy 1/20**. Policy's weight is again 1.0; pure policy is 17. But "all 16 points are interference" is a conclusion I wrote too early in the first draft — the **2.0·Δp = 8/20** overshoot point from the last section is the evidence. So sum11's 17→1 has to be split into two line items (the overshoot item is an **upper-bound estimate**: sum11's total norm is only about 1.6× — Δs's norm is 0.58 of Δp's — so the real overshoot component is smaller than the 9 points computed from 2.0, and the remainder is a lower bound on interference):

| Config | Policy score | What this line item is |
|---|---|---|
| Pure 1.0·Δp | 17 | — |
| Pure 2.0·Δp (no style) | **8** | **at most 9 points: magnitude overshoot (upper bound)** |
| sum11 (1.0·Δp + 1.0·Δs) | **1** | **at least 7 points: interference from an opposing delta (lower bound)** |

The style side gets hit too: style solo passes all 5 probes; under sum11 it's half-alive and colonized by policy ("周末不想出门正常吗？" → "根据《员工手册》「工作时间」（第1条）……每周双休" — "Is it normal not to want to go out on weekends?" → "Per the Employee Handbook's「Working Hours」(Art. 1)… two-day weekends").

So the complete cause-of-death distribution: **the low-weight region dies of dilution (same score as the control); the full-strength region dies first of overshoot (17→8), then of interference (8→1)**. Dilution and interference meet at 0.5 (overshoot isn't there) — by then both sides are on the floor, and nobody can tell who struck the blow.

---

## 6. The merging literature's remedy: the control's weights must first clear the survival line

If the disease is "two tasks in sign conflict on shared parameters", then the literature's TIES (prune → elect signs → merge same-sign parameters only) and DARE (random drop + rescale) are the on-target medicine.

In the first version I scanned density at w=0.5/0.5; five configs all 0, and I nearly wrote "wrong medicine". Later I realized: **pure 0.5·Δp on its own is 1/20** — that control died of dilution and never tested what TIES was supposed to test. The CSPD paper from Part 10 used scaling 1.0, density 0.2 for its own TIES baseline. Rerun at full weight:

| Config | Weights | Density | Policy citation | Style |
|---|---|---|---|---|
| linear (= sum11) | 1.0/1.0 | — | **1** | half-alive · colonized |
| **TIES** | 1.0/1.0 | 0.5 | **6** | dead |
| **TIES** | 1.0/1.0 | 0.2 (paper's setting) | **6** | dead |
| DARE-TIES | 1.0/1.0 | 0.5 | 0 | reverted to base |
| (old group) TIES / DARE | 0.5/0.5 | 0.3–1.0 | all 0 | reverted to base — dilution death, control invalid |

**TIES does work in its designed scenario: 1→6.** Both densities hit the same 6 questions (弹性打卡 flex check-in, 公积金 housing fund, 报销 reimbursement, 远程办公 remote work, 丧假 bereavement leave, 夜间交通 night transport) — insensitive to density. But 6 is two-thirds short of 17, and the style side is still dead. What it can save is the sign-conflict part, not overshoot — and TIES's 6 is still below pure 2.0·Δp's 8: under the overshoot explanation it should recover to at least 8; the 2-point gap is pruning's own cost, and that layer wasn't dissected. DARE's random drop + rescale scatters the delta even harder: 0/20.

The conclusion becomes one sentence: **TIES wasn't the wrong medicine — I fed the wrong dose in the first version. The control's weights must first clear the survival line (≥0.9); below it, a total wipeout says nothing at all.** DARE at full strength is still 0; this medicine doesn't work under this setup. Even at the right dose, TIES only pulls the "contest" back from a rout to 6 points — far from "composition."

---

## 7. Checklist v5 (continuing Part 10's v4)

1. **Do model merging in ΔW space; don't trust the word "linear".** peft's non-SVD merge does √-weighting in A/B factor space; the result contains cross terms and isn't a weighted average. Either add weights by hand or go through its SVD family and accept rank compression
2. **When addition fails, split the ledger first: dilution, overshoot or interference.** lin5050 and lin050_0 both 1/20 — that's dilution; sum11's 17→1 has to first subtract pure 2.0·Δp's 17→8, and only the remainder is interference — skip these three controls and the attribution is wrong (my first version skipped the last two)
3. **Validate the pipeline at both ends, and validate the hit set, not just the score.** w=1.0 reproduces solo and it's the same 17 questions; w=0 reproduces the other end; a "validation pass" with same score but different questions is fake
4. **The rubric failed again; style can only be read by a human.** v1 scored fake style because "调整" ("adjust") matched the character "整"; v2 passed short generic answers — lin090_10's style was actually dead, and v2 still gave it 5/5
5. **The control's weights must clear the survival line before you talk mechanism.** I scanned TIES density at 0.5/0.5, total wipeout, and nearly wrote "wrong medicine" — that group died of dilution and had nothing to do with TIES; rerun at full strength, 1→6, and the conclusion reversed. The control's conditions themselves have to be "able to live"; scanning density is secondary
6. **Greedy continuation is sensitive to the numerical path.** Same weights, same question: the loading path (`from_pretrained` vs `load_adapter`) and "merging back to bf16" both flip near-tied tokens ("调到 2 点" vs "调成自动模式" — "set to 2 o'clock" vs "set to automatic mode"); but rerunning the same script is verbatim identical, and ability-level scores match. **Validate by score and hit set, not verbatim**

---

## 8. Honest limits

- **Single run, greedy decoding, 0.6B, two LoRAs, 20 linear-weight configs (pure-magnitude curve 7 points, including the 2.0 overshoot point).** "Full strength needs 0.9" is a reading on these 20 questions, not a universal constant; **the share is a window, not a floor** — only one point, 2.0, was tested on each side's upper edge, where overshoot begins between 1.1 and 1.5 wasn't scanned, and the style side's overshoot is by human reading only, no score; the small inversion of format 16 at 0.7 vs 15 at 0.9 is noise from a limited question count
- **"Style learned" is a human-read judgment.** v1 is only 1/5 and doesn't count; the style task itself is light (80 rows), and a stronger style task might move the threshold
- **sum11 = dual-mount tested to the same score** (1/20 · 1/17, same single hit question), but only 1/5 verbatim identical — different numerical paths, same score, different text; another instance of Checklist item 6
- **The only valid TIES/DARE control is the full-strength group** (1.0/1.0, two density points 0.5 / 0.2); no 2-D grid over weight × density; density 0.5 and 0.2 score the same and hit the same questions, so sensitivity wasn't measured. The total wipeout at 0.5/0.5 has been judged dilution death, control invalid; Section 6 keeps it only to record the mistake
- **The 1 : 0.58 norm asymmetry has no norm-matched control** (scaling both sides to the same norm before merging is another experiment)
- **Numbers are comparable across parts, but the carriers differ.** This part and Part 10 share the same 20 questions, grading and generation parameters, but soft prompts (P 13, Pr40 14) and LoRA (17) are two different carriers; "13 < 17" can't be read as a strict "soft prompts are worse than LoRA"
- **The numerical-path fork has been reproduced and archived**: for the same Δ, the adapter path and the merged path diverge on 3 of 5 questions (fp32 merged back to bf16 rounding), ability-level identical; same-script reruns are verbatim identical

---

## Wrapping up

For anyone hoping to compose abilities by "carrying them over", these two parts have walked both roads:

- **Concatenating prefixes** (Part 10): a contest, lost by colonization, mixing, collapse — surface sometimes stays, article numbers mostly go, facts all go
- **Adding weights** (this part): still a contest, lost by share — each ability wants one share of weight, no more, no less; there's only 1 to go around, and it can't be made up. Forcing it (full-strength addition) 17 → 1, of which 9 points are overshoot and 7 interference; TIES can save the sign-fighting part for 6 points, not enough to be usable

Concatenation at least leaves a winner, but the winner's facts are lost too (Part 10); addition at 0.5 leaves no winner at all, both sides reverting to base; full strength leaves a stalemate of mutual colonization.

So the practical advice gets an upgrade: **stop looking for "composition" at the carrying layer.** The way out is the scheduling layer — route by question to different adapters, ensemble one level up, or simply accept "one model, one ability", and let composition happen in the system rather than in the weights. That's another series' ledger.

**Reproducibility.** Scripts: `scripts/eval_lora_merge.py` (main 8 configs), `eval_lora_merge_controls.py` (magnitude controls), `eval_lora_merge_ties.py` (0.5 density scan), `eval_lora_merge_supp.py` (run later: pure 2.0 / full-strength TIES·DARE / dual-mount), `merge_aux_probes.py` (Δ norm + base probes), `plot_merge.py` (figures). Per-question reports: `output/eval_lora_merge{,_controls,_ties,_curve,_supp,_aux}.txt`; style LoRA training log `tmp/train_lora_style.log`. The numbers for all 28 eval configs can be grepped out — run it once and you'll know whether it's right. All of it lives in this series' GitHub directory `8gb-lora-lab/`.

*This is part 11 of "Fine-Tuning on an 800-Yuan GPU".*
