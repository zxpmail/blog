---
title: "A Rule List Written for the Base Model: +14 There, -9 on the Fine-Tuned Model"
published: false
description: "The rule list that took the base model from 0/20 to 14/20 (Part 12), pasted unchanged onto the fine-tuned model that scores 17/20 on its own, drops it to 8/20 — about 2.7 standard errors on a paired comparison. A neutral control caps the 'container' effect at 2 points; the damage is content: the handbook in context makes the model drop its trained citation format, the rules block takes format from 10 to 2, the refusal rule brings back the over-refusal the fine-tune had fixed, and 3 examples claw back 3. Same list on the style side: +10 on the base, +1 on the style LoRA. A harness holds for whoever it was written for."
tags: python, machinelearning, llm, promptengineering
series: "Fine-Tuning on an 800-Yuan GPU"
---

# A Rule List Written for the Base Model: +14 There, -9 on the Fine-Tuned Model

The rule list from Part 12 — pasted into the system prompt, it took the base model from **0/20 to 14/20** on policy questions. This part pastes it, unchanged, onto the fine-tuned model — the one that scores **17/20** on its own. Result: **8/20**. Nine points worse than no rule list at all, six worse than the bare base with the list. Neither of the two things you'd want. The style side ends differently: the same style rules buy the base **+10** and the style-tuned LoRA **+1** — the gain collapses to zero, but nothing goes negative. One explanation that fits every number: **a harness written for the base model (the layer around the model — prompts, rules, check steps) patches the base model's weaknesses; change the executor and the weakness is gone, so the patch becomes a foreign body.** The sharpest line in the accounting: the format instruction that was *useless* on the base is the single most expensive item on the fine-tuned model (format 10→2 once the rules go on); the refusal rule brings back the over-refusal Part 1 had trained away; the 3 examples claw back 3 points, which doesn't fill the hole the other parts dug.

(Part 12 closed with "instructions govern behavior, not hits." This part adds the second half: **what an instruction governs is the layer the executor hasn't learned yet; once that layer is learned, the instruction expires first — and on the policy side it's worse, it goes outright negative.**)

## TL;DR

- **One rule list, two executors, two signs**: P4 on the base **0→14** (+14, reproducing Part 12); on the fine-tuned fix2 (17/20 alone) **17→8 (−9)**. Paired: 10 questions right alone and wrong with the list, 1 the other way — **≈2.7 standard errors** (McNemar p≈0.01), not noise
- **The style list ends differently**: 5 style rules on the base buy tone **+10** and structure **+10**; on the style LoRA the same list buys **+1 / +0** — none of the 7 catchphrases land, but "open with a jab" and the gym vocabulary are visibly pulled by the list (the rubric only measured the former)
- **The accounting rules out "any system message breaks the LoRA"**: fix2 with a neutral one-liner 15 (−2, noise level — the container isn't the main cause) → handbook only 10 (answers in its own words, drops citations) → rules + handbook **5** (format from 10 down to **2/17**; the refusal rule brings back 3 over-refusals and rescues 1) → +3 examples 8 (3 back, inside the noise band). The four steps sum to −9
- **"Useless" and "harmful" do swap places — but only the format instruction swaps cleanly**: the instruction that stayed at 0/17 however many times it was written on the base is the costliest item here; the refusal rule was +3 on the base and is net −2 here — its harm existed on the base too, just invisible from a floor of 0
- **On the catchphrase layer, weights beat text**: the same 80 style SFT rows — hand-distilled into 5 rules vs gradient-fit into a LoRA — are two lossy summaries of one dataset, and on catchphrases the LoRA wins
- Limits: single greedy run, n=20/10 (deterministic; the error bar is question sampling); neither LoRA saw a system message in training (the neutral control was run only on the policy LoRA, where the container isn't the main cause); the rules block wasn't pasted sentence by sentence, one phrasing only; 0.6B; MedicalRSI numbers from second-hand write-ups, papers not read

---

## 1. Where the question comes from

Part 12 ended with: "instructions govern behavior, not hits." Its protagonist was the **rule list** — an employee handbook plus a few format rules written into the system prompt took the base from 0/20 to 14/20, with 3 worked QA examples as the switch.

Having written that, what's the natural next step? **Keep the list.** The instinct is plain: the model is now fine-tuned (Part 1's policy LoRA with its two wrong answers fixed — fix2, as Part 11 called it), so paste Part 12's rule list on top: one handles retrieval, one handles format, belt and braces. The default in production probably looks the same — prompt written first, model fine-tuned afterwards, almost nobody goes back to delete the prompt (that sentence is my experience talking, not a citation).

The RSI (recursive self-improvement of harnesses; harness = the layer around the model — prompts, rules, tool calls, check steps) literature has a louder version of this question. Some recent write-ups I read of two papers (**second-hand; I didn't read the papers; the numbers are motivation only**): Google's RRSI kept only 4 of 32 harness-improvement candidates, all of them *structural probes* like "read the file back" and "check for missing values"; MedicalRSI ran a harsher ablation — **freeze the round-one harness through to the last round, and the 36.9% → 85.1% gain shrinks to 3.9 points; on a different model it turns negative.** In plain terms: **a harness written for the previous model isn't worth much on the next one.**

That's a 9B, multi-round, hundreds-to-thousands-of-evaluations setting. I wanted to know whether it holds at 0.6B — with materials already on disk, ≈24 minutes of GPU:

**The same harness, pasted onto the executor it was written for vs. onto a trained executor — what's the gain on each?**

## 2. Apparatus: a 2×2 plus a control

Everything is stock from earlier parts; nothing new was trained:

| | Executor | Harness (system message) | Question |
|---|---|---|---|
| **Policy side** | base / fix2 (Part 11's stock: **17/20** alone, format 15/17) | Part 12's v4 (P4 in the scripts): format rule + refusal rule + full handbook + 3 examples | Same P4, how many points on each |
| **Style side** | base / style LoRA (trained in Part 11, 60 steps, 158.6 s) | Part 12's S: 5 style rules, also split into "structure only (rule 2)" and "tone only (rules 1/3/4/5)" | Same S, how many points on each |

(Part 1's 18/20 was that version's score under the `test_chat.py` path — LLaMA-Factory's ChatModel, temperature 0.01; fix2 scores 20/20 on the same path, and 17/20 on this series' transformers-greedy path from Part 10 on — the two graders are logically identical. Part 11 used the 17. The inference path is part of the harness too; here's one more example for free.)

Of the 20 evaluation questions, 3 expect the answer "not found" (company car / public housing / afternoon tea) — that's why "format" is out of 17, and why the refusal rule hands the base 3 free points.

Grading is still `import compose_eval2`; generation parameters are still the same (greedy, 150 tokens, repetition_penalty 1.05) — the same ruler as Parts 10–12. The marker-word rubric v1 was shown in Part 12 to count "调整" ("adjust") as the marker "整"; this part adds a corrected v1c (strips common 整-compounds and 「」 quotations), **but rubrics remain hints only — all 80 style answers were read by hand.**

One fact to disclose up front: **both SFT sets are alpaca-format instruction/input/output with zero system turns** — a system message is out-of-distribution input for both LoRAs. The control below measures how much that matters.

Gain means: same executor, with the list minus without.

## 3. Policy side: +14 and −9

![Rule-list expiry experiment, policy side](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_expire.png)

| | No list | With P4 | Gain |
|---|---|---|---|
| **Base** | 0/20 | **14/20** (format 13/17) | **+14** |
| **fix2** | 17/20 (format 15/17) | **8/20** (format 7/17) | **−9** |

The base row reproduces Part 12 to the point. The fix2 row is this part's bad news: **the fine-tuned model, pasted with the list written for the base, loses 9 points.** Not noise — same model, same 20 questions, only the system message changed; paired, 10 questions go from right to wrong and 1 from wrong to right, about **2.7 standard errors** (McNemar p≈0.01). The eval is greedy and deterministic (Part 12's follow-up measured identical output on re-runs), so the error bar comes only from the sampling of these 20 questions. (The first draft said "5.6 standard errors" — it used the single-arm binomial SE, the wrong formula; same direction, half the size. A reviewer caught it.)

**I read all 12 misses by hand** (fix2 without the list misses only 3: annual leave without a citation, leave sign-off, public housing). The split is mine; one or two could go either way:

- **6 content errors**: "can I install games on the work laptop" and "is weekend overtime paid" answered "not found" — **the over-refusal Part 1 trained away, brought back by the refusal rule** (fix2 alone gets both right); bereavement leave answered "「Bereavement leave」 for immediate family … 13 days, to be taken in one go within 1 year of the marriage certificate" — marriage-leave text spliced into bereavement leave (Part 8's number-splicing disease); "who signs off on 3 days of leave" answered as sick leave citing Article 7 — **Article 7 is one of the 3 examples** (Part 12's "example colonization", now colonizing a trained model; though this question is wrong without the list too — the example only changed the kind of wrong); marriage leave drops to 3 days (the handbook says 13); the company-car question gets "the company provides every employee with an eco-standard company electric vehicle…" (the eval expects: not covered)
- **6 right in content, citation not credited**: maternity leave and annual leave answered correctly but without "(Article N)"; the badge question gets the article and the monthly count right, splices the deadline from personal leave ("within 1 working day of the event"; the handbook says before 18:00 the same day) and drops the number; probation cited as Article 13 (should be 31); remote work quotes exactly the text of Article 32 「Remote work」 but numbers it Article 2; housing fund is the clearest — "the company handbook shows **no** such clause, **therefore** per the Employee Handbook「social insurance and housing fund」(Article 19), the company pays … the housing fund at 12%" — found it, cited it right, said "not found" first, graded dead

Net: 5 new citation-not-credited, 5 new content errors, and 1 (public housing) that the list actually fixed — −9 in total. The list didn't just fail to help; it stirred up a citation habit that was already trained in.

## 4. The accounting: four components, each doing damage

"Pasting a list loses points" has several explanations. The laziest one: the LoRA never saw a system message in training, so pasting anything hurts. The control takes that apart — fix2 with different system messages, nothing else changed. "vs. previous row" refers to citation only; format follows the same path (15→14→10→2→7):

| What fix2 gets | Citation /20 | Format /17 | vs. previous row |
|---|---|---|---|
| Nothing | 17 | 15 | — |
| A neutral one-liner ("You are the company's HR assistant…") | 15 | 14 | −2 (noise level) |
| Handbook only | 10 | 10 | **−5** |
| Rules + handbook (P3, no examples) | **5** | **2** | **−5** |
| Rules + handbook + 3 examples (P4) | 8 | 7 | +3 (inside the noise band) |

The four steps sum to exactly −9. Each step on its own is only 1–2 standard errors — directional; the hardest single line is format 10→2. Four entries in the ledger:

**1. The container is worth at most 2 points.** A neutral one-liner costs 2 — inside noise. "Never saw a system message" isn't the main cause: it's the content that harms, not the container. (This control was run only on the policy LoRA.)

**2. With the handbook present, it stops using what it was trained to do.** Handbook only costs 5: the content is mostly right ("travel lodging standard: no more than 500 yuan per night in first-tier cities…"), but **the citation is gone** — in this setting the model switches into "read the document, answer in my own words" mode, and the trained "Per the Employee Handbook「…」(Article N)" yields. Part 12 said knowledge enters the context through examples; this adds a clause: **when the knowledge is already in the context, the retrieval format you bought with training yields to it.**

**3. The rules block is the costliest, and costly exactly where it was most useless.** Add P3's rules — "conclusion first, then quote"; "the format must be「quoted excerpt」(Article N)" plus one example sentence; "if the handbook doesn't cover it, say not found" — and it drops 5 more, format from 10 straight to **2/17**. The answers look like: "「Badge re-scan」must be filed in the OA system before 18:00 the same day…" — title first, no article number. Note this cell (rules + handbook, no examples yet) has a different set of misses from §3's cell (P4): here the over-refusals are housing fund, games and remote work (Articles 19, 26 and 32 all cover them), while the afternoon-tea question goes from a fabrication to a correct "not found". The format instruction that was **useless** on the base in Part 12 (written three ways, 0/17) is the costliest item on the trained model. An untested explanation: following "conclusion first, quote per the meta-template" literally, the model takes apart the trained "quote first" format — but format also fell from 15 to 10 with the handbook alone and no rules, so it isn't only a clash. The refusal rule's harm isn't a swap either: the base with P4 also answers "not found" to housing fund and games, invisible from a floor of 0; it hands the base 3 points (the three refusal questions) and is net −2 here.

Then the 3 examples go on and claw back 3 points (format 2→7, inside the noise band, directionally a recovery). **The examples are the one component still standing — but they can't fill the hole the other three dug.**

Put §3 and §4 together: on the base, the rules block plus the handbook are worth 4 points and the examples take it to 14 (Part 12); on the trained executor, **no component brings the score back to the no-list level — handbook −5 (relative to the neutral line), rules block −5 more, examples +3.**

## 5. Style side: on the catchphrase layer, weights beat text

The policy side asks about knowledge; the style side asks about behavior — Part 12 said "instructions teach behavior" (5 style rules put the persona on the base, 5/5). What happens when the style-tuned LoRA gets the same 5 rules?

![Rule-list expiry experiment, style side](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_expire_style.png)

| Executor × rules | Tone (v1c /10) | Structure (v2 /10) | Gain (tone / structure) |
|---|---|---|---|
| base × none | 0 | 0 | — |
| base × full S | **10** | **10** | **+10 / +10** |
| base × structure only | 0 | 9 | +0 / +9 |
| base × tone only | 10 | 5 | +10 / +5 |
| style LoRA × none | 1 | 10 | — |
| style LoRA × full S | 2 | 10 | **+1 / +0** |
| style LoRA × structure only | 2 | 10 | +1 / +0 |
| style LoRA × tone only | 1 | 10 | +0 / +0 |

(Tone v1c = questions whose answer contains a marker word, with a correction that strips 整-compounds like "调整" and anything inside 「」; structure v2 = questions answered in ≤100 characters with no line break and no markdown. Both are hints; the human read is the record.)

Three findings:

**1. The prediction holds: tone and structure gains collapse.** Same list, base +10/+10, LoRA +1/+0. And those 1–2 points are fake too — in the LoRA's 40 answers every marker hit is a substring like 废掉 ("waste away"), 废铁 ("scrap iron") or 整垮 ("run into the ground"); **the 7 catchphrases are used as catchphrases exactly 0 times**: "Work's got you down — don't force it. Give yourself ten minutes of deep breathing first… sleep when you're tired, fight again tomorrow" (no list); "I'll take your excuse apart for you: how much you eat, how long you train — all excuses. Harden the base, that's the skill" (full list). But the list isn't inert: with the full list or the tone rules, the LoRA's answers visibly change in content — "open with one jab" is followed almost question by question, gym vocabulary like 底子 ("base"), 训练量 ("training volume") and 肌肉 ("muscle") goes from 0 occurrences to 2–3, and the persona name "Coach Wang" surfaces once. **On the vocabulary layer (the 7 catchphrases) weights decide; on the behavior layer (the jab, the gym analogies) text still pulls — the rubric only measured the former.**

**2. The two halves of the list each govern one half on the base.** Structure rules only ("short spoken sentences, no markdown") → structure 9/10, tone 0; tone rules only (persona, open with a jab, gym analogies, catchphrases) → tone 10/10, structure only 5 — without the "no markdown" rule it writes markdown lists *with* the catchphrases ("1. **Scrap your muscles**, stop thinking about 'weight loss'…"). **"Instructions teach behavior" needs splitting: behavior is layered — structure is one layer, tone another, each with its own rules.** On the LoRA, the structure rules are a clean 0 (it already had that), and the tone rules' gain is down to the bit of "jab" the rubrics can't see.

**3. The rule list and the LoRA are two lossy summaries of the same SFT set.** Both come from the same 80 style SFT rows: the list is my hand-distilled 5 rules — it kept the catchphrases and lost the distribution; the LoRA is 60 steps of gradient fitting — it learned structure and register, not the catchphrases (they're in the SFT; it has 0/40). On conflict the LoRA wins at the catchphrase layer — but "the LoRA *is* the SFT set" is false: it didn't reproduce the SFT either.

## 6. How to check your own setup

Anyone accumulating prompts will likely hit the same thing. All this part can offer is three items that grew out of these experiments, each reusing an existing eval:

1. **Run the 2×2 plus a neutral control**: {no harness, harness} × {old executor, new executor}, and give the new executor one irrelevant system message. What you're reading is the sign of *with minus without*, and how many points the container itself costs
2. **Paste the harness's components one at a time**: knowledge, rules block, examples — each is a separate line in this part's ledger; pasted together you only see "down 9". Inside the rules block (conclusion-first / format / refusal) this part didn't split — that's a next step
3. **Behavior already trained into the weights: delete the matching rule or retest it**: the catchphrase rule is a zero-gain item on the LoRA, the format instruction is negative on the policy side — an instruction with "no effect" on the old executor needs retesting on the new one; it may have gone from "no effect" to "negative"

## 7. Honest limits

1. **Single greedy run, n=20 / n=10**: the eval is deterministic (Part 12's follow-up: identical output on re-runs); the noise is question sampling. −9 is about 2.7 standard errors paired (the first draft's 5.6 used the wrong formula); each accounting step alone is 1–2 standard errors — directional; +10 vs +1 is far outside noise, but +1 / +0 as small gains don't count — read them as "≈0"
2. **The style rubric is my own patch**: v1c strips common 整-compounds and 「」 quotations; its compound list doesn't include 废掉 / 废铁 / 整垮, so false positives remain on the LoRA side (verified by hand: 0 real uses); "the jab and gym vocabulary were pulled" is a qualitative human read, no rubric
3. **Neither LoRA saw a system message in training**: the neutral control **was run only on the policy LoRA**, where the container isn't the main cause (at most 2 points, noise level); the style LoRA got no control. "Would a LoRA trained *with* system turns be hurt the same way" is also untested — production fine-tuning data often has system turns, so don't carry this over directly
4. **The rules block wasn't split, one phrasing only**: P3's three sentences (conclusion first / format meta-template plus one example / say not found) were pasted together, so the −5 can't be assigned to any one of them; dropping the meta-template and keeping only the example sentence or the demonstrations is untested (the demonstration layer was tried: format 2→7). The refusal rule's over-refusal was seen only on fix2, not on Part 1's original (18/20)
5. **One harness, one domain, 0.6B, and the style LoRA has only 60 steps**: Part 12's P4/S, company-policy QA; whether bigger models, longer harnesses or multi-turn settings "go negative" rather than merely "expire" is unknown; the style LoRA's fit to the SFT style is itself incomplete (catchphrases 0/40) — "weights win" is premised on the part it did learn
6. **Two explanations are post hoc and untested**: "the harness patches the base's weaknesses" and "the meta-template clashes with the trained format" both fit every number, but "would a format instruction rewritten for fix2 be harmless" wasn't measured; the 6/6 split of the 12 misses is mine, with one or two that could go either way
7. **MedicalRSI / RRSI numbers come from second-hand write-ups**; the papers weren't read, motivation only. Every verdict here comes from `output/eval_rules_expire.txt` and `output/eval_rules_expire_ctrl.txt`
8. **The prediction was half right**: the collapsing gain was predicted when I read those write-ups; the negative sign on the policy side wasn't — it showed up in the run, and the control was added after seeing −9

## Wrapping up

Part 12 closed with "instructions govern behavior, not hits." This part splits that into two: **what an instruction governs is the layer the executor hasn't learned yet; once that layer is learned, the instruction expires first — that's the style side; on the policy side it's worse, it goes outright negative.** One untested explanation is that the trained "quote first" clashes with the rules' "conclusion first, quote per the meta-template" — but format also yielded with the handbook alone and no rules at all, so it isn't only a clash.

So when the next model version arrives, the thing to do isn't to thicken the harness first — it's at least to take the old one apart and retest it component by component. **There is no executor-independent prompt: a rule list holds for whoever it was written for; a harness's shelf life is the shelf life of its executor's weaknesses.**

**Reproducibility.** Scripts: `scripts/eval_rules_expire.py` (12 configs: style 2×4, policy 2×2), `eval_rules_expire_ctrl.py` (fix2 × 3 system-message controls), `plot_expire.py` (two figures). Per-question reports `output/eval_rules_expire.txt` and `output/eval_rules_expire_ctrl.txt` (every answer); figures `output/fig_expire.png` and `output/fig_expire_style.png`. The last 5 of the 10 style probes are the ones added in Part 12's follow-up. Every number can be grepped — run it yourself and see.

*This is part 13 of "Fine-Tuning on an 800-Yuan GPU".*
