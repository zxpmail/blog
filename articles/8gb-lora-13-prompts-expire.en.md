---
title: "Prompts Expire, Then They Bite: +14 on the Base, -9 on the Fine-Tuned Model"
published: false
description: "The rule list that took the base model from 0/20 to 14/20 (Part 12), pasted unchanged onto the fine-tuned model that scores 17/20 on its own, drops it to 8/20. A neutral control isolates the damage: the handbook in context makes it drop its trained citation format, the format instruction that was useless on the base wrecks the trained format (15 to 2), the refusal rule brings back the over-refusal the fine-tune had fixed. Same on the style side: +10 on the base, +1 on the style LoRA. Harnesses are written for one executor's deficits — and they expire."
tags: python, machinelearning, llm, promptengineering
series: "Fine-Tuning on an 800-Yuan GPU"
---

# Prompts Expire, Then They Bite: +14 on the Base, -9 on the Fine-Tuned Model

The rule list from Part 12 — pasted into the system prompt, it took the base model from **0/20 to 14/20** on policy questions. This part pastes it, unchanged, onto the fine-tuned model — the one that scores **17/20** on its own. Result: **8/20**. Nine points worse than no rule list at all, six worse than the bare base with the list. Neither of the two things you'd want. Same story on the style side: the same style rules buy the base **+10** and the style-tuned LoRA **+1**. Conclusion first: **a harness written for the base model describes the base model's deficits. Change the executor and the harness first expires — then it bites.** The sharpest line in the accounting: the format instruction that was *useless* on the base is *harmful* on the fine-tuned model (format 15 → 2); the refusal rule brings back the over-refusal Part 1 had trained away; and the one component that still helps, the 3 examples, only partly offsets the damage the others cause.

(Part 12 closed with "instructions govern behavior, not hits." This part adds the second half: **whose behavior? Only the behavior of an executor that hasn't learned it yet.**)

## TL;DR

- **One rule list, two executors, two signs**: P4 on the base **0→14** (+14, reproducing Part 12); on the fine-tuned fix2 (17/20 alone) **17→8 (−9 ≈ 5.6 standard errors — not noise)**
- **The style list expires the same way**: 5 style rules on the base buy tone **+10** and structure **+10**; on the style LoRA the same list buys **+1 / +0** — it keeps its own words and never once uses the 7 catchphrases
- **The accounting rules out "any system message breaks the LoRA"**: fix2 with a neutral one-liner 15 (−2, noise level) → handbook only 10 (answers in its own words, drops citations) → rules + handbook **5** (the format instruction knocks the trained format down to **2/17**; the refusal rule brings back 3 over-refusals) → +3 examples 8 (claws back 3)
- **"Useless" and "harmful" swap places**: the two components that did least on the base (format instruction 0/17, refusal rule worth 3 gift points) are the two most poisonous on the trained executor
- **Weights beat text**: same 80 style SFT rows — hand-distilled into 5 rules vs gradient-fit into a LoRA; when they conflict, the LoRA's voice doesn't change. The rule list is a lossy summary of the SFT set, not the SFT set
- Limits: single greedy run, n=20/10 (deterministic; the error bar is sampling error); neither LoRA saw a system message in training (the neutral control rules this out as the main cause); one phrasing of the format instruction; 0.6B; MedicalRSI numbers from second-hand write-ups, papers not read

---

## 1. Where the question comes from

Part 12 ended with: "instructions govern behavior, not hits." Its protagonist was the **rule list** — an employee handbook plus a few format rules written into the system prompt took the base from 0/20 to 14/20, with 3 worked QA examples as the switch.

Having written that, what's the natural next step? **Keep the list.** The instinct is plain: the model is now fine-tuned (Part 1's policy LoRA with its two wrong answers fixed — fix2, as Part 11 called it), so paste Part 12's rule list on top: one handles retrieval, one handles format, belt and braces. That's how it goes in production — the prompt is written first, the model is fine-tuned afterwards, and almost nobody goes back to delete the prompt.

The RSI (recursive self-improvement of harnesses) literature has a louder version of this question. Some recent write-ups I read of two papers (**second-hand; I didn't read the papers; the numbers are motivation only**): Google's RRSI kept only 4 of 32 harness-improvement candidates, all of them *structural probes* like "read the file back" and "check for missing values"; MedicalRSI ran a harsher ablation — **freeze the round-one harness through to the last round, and the 36.9% → 85.1% gain shrinks to 3.9 points; on a different model it turns negative.** In plain terms: **a harness written for the previous model isn't worth much on the next one.**

That's a 9B, multi-round, thousands-of-evaluations setting. I wanted to know whether it holds at 0.6B — with materials already on disk, 25 minutes of GPU:

**The same harness, pasted onto the executor it was written for vs. onto a trained executor — what's the gain on each?**

## 2. Apparatus: a 2×2 plus a control

Everything is stock from earlier parts; nothing new was trained:

| | Executor | Harness (system message) | Question |
|---|---|---|---|
| **Policy side** | base / fix2 (Part 11's stock: **17/20** alone, format 15/17) | Part 12's P4: format rule + refusal rule + full handbook + 3 examples | Same P4, how many points on each |
| **Style side** | base / style LoRA (trained in Part 11, 60 steps, 158.6 s) | Part 12's S: 5 style rules, also split into "structure only (rule 2)" and "tone only (rules 1/3/4/5)" | Same S, how many points on each |

(Part 1's 18/20 was graded by `test_chat.py`; from Part 10 on this series uses `compose_eval2`'s citation grading, under which fix2 is 17/20 — the number Part 11 used.)

Grading is still `import compose_eval2`; generation parameters are still the same (greedy, 150 tokens, repetition_penalty 1.05) — the same ruler as Parts 10–12. The marker-word rubric v1 was shown in Part 12 to count "调整" ("adjust") as the marker "整"; this part adds a corrected v1c (strips common 整-compounds and 「」 quotations), **but rubrics remain hints only — all 80 style answers were read by hand.**

One fact to disclose up front: **both SFT sets are alpaca-format instruction/input/output with zero system turns** — a system message is something neither LoRA ever saw in training. The control below rules this out as the cause.

Gain means: same executor, with the list minus without.

## 3. Policy side: +14 and −9

![Rule-list expiry experiment, policy side](../8gb-lora-lab/output/fig_expire.png)

| | No list | With P4 | Gain |
|---|---|---|---|
| **Base** | 0/20 | **14/20** (format 13/17) | **+14** |
| **fix2** | 17/20 (format 15/17) | **8/20** (format 7/17) | **−9** |

The base row reproduces Part 12 to the point. The fix2 row is this part's bad news: **the fine-tuned model, pasted with the list written for the base, loses 9 points.** Not noise — at n=20 and p≈0.85 the binomial SE is about 1.6 questions, so −9 is **5.6 SE**; the eval is greedy and deterministic (Part 12's follow-up measured identical output on re-runs), so the error bar comes only from the sampling of these 20 questions.

**I read all 12 misses by hand** (fix2 without the list misses only 3):

- **7 content errors**: "can I install games on the work laptop" and "is weekend overtime paid" answered "not found" — **the over-refusal Part 1 trained away, brought back by the refusal rule** (fix2 alone gets both right); bereavement leave answered "13 days, to be taken within 1 year of the marriage certificate" — marriage-leave text spliced into bereavement leave (Part 8's number-splicing disease); "who signs off on 3 days of leave" answered as sick leave citing Article 7 — **Article 7 is one of the 3 examples** (Part 12's "example colonization", now colonizing a trained model); marriage leave drops to 3 days (the handbook says 13); remote work answered with a different clause; company car answered with an electric vehicle the eval says the handbook doesn't cover
- **5 right in content, broken in format**: maternity leave and annual leave answered correctly but without "(Article N)"; the badge question right in substance but missing the number; probation cited as Article 13 (should be 31); housing fund is the clearest — "the company handbook shows **no** such clause, **therefore** per the Employee Handbook「social insurance and housing fund」(Article 19), the housing fund is paid at 12%" — found it, cited it right, said "not found" first, graded dead

So the −9 is **+4 format breaks and +5 content errors**: the list didn't just fail to help, it stirred up a format that was already trained in.

## 4. The accounting: three components, each doing damage

"Pasting a list loses points" has several explanations. The laziest one: the LoRA never saw a system message in training, so pasting anything hurts. The control takes that apart — fix2 with five different system messages, nothing else changed:

| What fix2 gets | Citation /20 | Format /17 | vs. previous row |
|---|---|---|---|
| Nothing | 17 | 15 | — |
| A neutral one-liner ("You are the company's HR assistant…") | 15 | 14 | −2 (noise level) |
| Handbook only | 10 | 10 | **−5** |
| Rules + handbook (P3, no examples) | **5** | **2** | **−5** |
| Rules + handbook + 3 examples (P4) | 8 | 7 | +3 |

Three entries in the ledger:

**1. It's not out-of-distribution-ness.** A neutral one-liner costs 2 points — inside noise. "Never saw a system message" is ruled out: it's the content that harms, not the container.

**2. With the handbook present, it stops using what it was trained to do.** Handbook only costs 5 points: the content is mostly right ("travel lodging: no more than 500 yuan per night in first-tier cities, 350 elsewhere"), but **the citation format is gone** — the model switches into "read the document, answer in my own words" mode, and the trained "Per the Employee Handbook「…」(Article N)" yields. Part 12 said knowledge enters the context through examples; this adds a clause: **when the knowledge is already in the context, the retrieval format you bought with training yields to it.**

**3. The rules are the most poisonous part — and poisonous exactly where they were most useless.** Add the format and refusal rules and it drops 5 more, format from 10 straight to **2/17**. The answers look like: "「Badge re-scan」must be filed in the OA system before 18:00 the same day…" — title first, no article number. The instruction "the format must be「quoted excerpt」(Article N)" was **useless** on the base in Part 12 (written three ways, 0/17); on the trained model it becomes **harmful**: following the meta-template's literal wording, the model takes the trained format apart. The refusal rule brings back 3 over-refusals (housing fund, games, remote work all "not found"). Then the 3 examples go on and claw back 3 points (format 2 → 7). **The only component that still helps only partly offsets the damage the others cause.**

Put sections 3 and 4 together: **the harness's three components were "useless / 3 gift points / the switch" on the base, and become "harmful / harmful / a band-aid" on the trained executor.** Not one component is still positive on the new executor.

## 5. Style side: weights beat text

The policy side asks about knowledge; the style side asks about behavior — Part 12 said "instructions teach behavior" (5 style rules put the persona on the base, 5/5). What happens when the style-tuned LoRA gets the same 5 rules?

![Rule-list expiry experiment, style side](../8gb-lora-lab/output/fig_expire_style.png)

| Executor × rules | Tone (v1c /10) | Structure (v2 /10) | Gain |
|---|---|---|---|
| base × none | 0 | 0 | — |
| base × full S | **10** | **10** | **+10 / +10** |
| base × structure only | 0 | 9 | +0 / +9 |
| base × tone only | 10 | 5 | +10 / +5 |
| style LoRA × none | 1 | 10 | — |
| style LoRA × full S | 2 | 10 | **+1 / +0** |
| style LoRA × structure only | 2 | 10 | +1 / +0 |
| style LoRA × tone only | 1 | 10 | +0 / +0 |

Three findings:

**1. The prediction holds: the gain collapses.** Same list, base +10/+10, LoRA +1/+0. And those 1–2 points are fake too — in the LoRA's 40 answers every marker hit is a substring like 废掉 ("waste away"), 废铁 ("scrap iron") or 整垮 ("run into the ground"); **the 7 catchphrases are used as catchphrases exactly 0 times**, list or no list. It keeps its own words: "Work's got you down — don't force it. Give yourself ten minutes of deep breathing first… sleep when you're tired, fight again tomorrow" (no list); "I'll take your excuse apart for you: how much you eat, how long you train — all excuses. Harden the base, that's the skill" (full list). The list isn't entirely inert: with the full list or the tone rules the LoRA is noticeably more combative (rule 3, "open with one jab", partly transfers) — but at the vocabulary level of tone, text can't override weights.

**2. The two halves of the list each govern one half on the base.** Structure rules only ("short spoken sentences, no markdown") → structure 9/10, tone 0; tone rules only (persona, open with a jab, gym analogies, catchphrases) → tone 10/10, structure only 5 — without the "no markdown" rule it writes markdown lists *with* the catchphrases ("1. **Scrap your muscles**, stop thinking about 'weight loss'…"). **"Instructions teach behavior" needs splitting: behavior is layered — structure is one layer, tone another, each with its own rules.** And both layers decay to ≈0 on the LoRA — the structure rules to a clean 0 (it already had it), the tone rules to a little combative edge the rubrics can't see.

**3. The rule list and the LoRA disagree about what "the style" is.** Both come from the same 80 style SFT rows: the list is my hand-distilled 5 rules, the LoRA is the distribution gradient-fitting produced. When they conflict — **weights win**. The rule list is a lossy summary of the SFT set; the LoRA *is* the SFT set. A summary is written for someone who doesn't know yet; the one who knows doesn't need it, and can't be overridden by it.

## 6. How to check your own setup

Anyone accumulating prompts will likely hit the same thing. All this part can offer is the cheapest self-check, reusing an existing eval:

1. **Run the 2×2 first**: {no harness, harness} × {old executor, new executor}. Compute both gains — "how much does pasting add on the new executor" isn't enough; you need it **relative to not pasting**, sign included
2. **Add a neutral control**: the new executor with one irrelevant system message. Whatever that costs is the price of the container; the rest is the content's
3. **Paste the harness's components one at a time**: knowledge, format instruction, refusal rule, examples — each is a separate line in this part's ledger; pasted together you only see "down 9"
4. **"Useless" ≠ "harmless"**: don't leave an instruction that did nothing on the old executor — retest when the executor changes; it may have swapped into harmful

## 7. Honest limits

1. **Single greedy run, n=20 / n=10**: the eval is deterministic (Part 12's follow-up: identical output on re-runs); the noise is question sampling — at n=20 the binomial SE is 1.3–2 questions (p 0.9–0.3), larger on the 10-probe style side. −9 is 5.6 SE and +10 vs +1 is far outside noise; but +1 / +0 as small gains don't count — read them as "≈0"
2. **The style rubric is my own patch**: v1c strips common 整-compounds and 「」 quotations; its compound list doesn't include 废掉 / 废铁 / 整垮, so false positives remain on the LoRA side (verified by hand: 0 real uses); "more combative" is a qualitative human read, no rubric
3. **Neither LoRA saw a system message in training**: the neutral control proves this isn't the main cause, but "would a LoRA trained *with* system turns be hurt the same way" is untested — production fine-tuning data often has system turns, so don't carry this over directly
4. **One phrasing of the format instruction**: Part 12's meta-template. Whether a better phrasing (simply showing the trained format as the example) is also harmful on the LoRA is untested; the over-refusal was seen only on fix2, not on Part 1's original (18/20)
5. **One harness, one domain, 0.6B**: Part 12's P4/S, company-policy QA; whether bigger models, longer harnesses or multi-turn settings "bite" rather than merely "expire" is unknown
6. **MedicalRSI / RRSI numbers come from second-hand write-ups**; the papers weren't read, motivation only. Every verdict here comes from `output/eval_rules_expire.txt` and `output/eval_rules_expire_ctrl.txt`
7. **The prediction was half right**: the collapsing gain was predicted when I read those write-ups; the negative sign on the policy side wasn't — it showed up in the run, and the control was added after seeing −9

## Wrapping up

Part 12 closed with "instructions govern behavior, not hits." This part splits that into two: **the behavior an instruction governs is the part the executor hasn't learned yet; once the executor learns it, the instruction expires first — and expiring is the good outcome. More often it starts to bite, because the format training welded in fights the meta-template it wrote down.**

So when the next model version arrives, the right move isn't to thicken the harness — it's to take the old harness apart and retest it component by component. **There is no executor-independent prompt: a rule list holds for whoever it was written for; a harness's shelf life is the shelf life of its executor's weaknesses.**

**Reproducibility.** Scripts: `scripts/eval_rules_expire.py` (12 configs: style 2×4, policy 2×2), `eval_rules_expire_ctrl.py` (fix2 × 3 system-message controls), `plot_expire.py` (two figures). Per-question reports `output/eval_rules_expire.txt` and `output/eval_rules_expire_ctrl.txt` (every answer); figures `output/fig_expire.png` and `output/fig_expire_style.png`. The last 5 of the 10 style probes are the ones added in Part 12's follow-up. Every number can be grepped — run it yourself and see.

*This is part 13 of "Fine-Tuning on an 800-Yuan GPU".*
