---
title: "It Finds the Clause but Can't Use It: 16 Application Questions"
published: false
description: "A fine-tuned 0.6B model cites the right clause 15/16 times but applies it only 10/16. 16 application questions, a two-layer score, and two controls that failed to move the wall."
tags: python, machinelearning, llm, evaluation
series: "Fine-Tuning on an 800-Yuan GPU"
---

# It Finds the Clause but Can't Use It: 16 Application Questions

> At the end of part 2 I owed a sentence: "Between acceptance and truth sits a correctly chosen metric." Back then all I had was eval loss and probes.
>
> This part supplies the missing metric — application questions. It tests something very plain: **you can recite the clause, but can you actually use it?**

## TL;DR

- **The 18/20 score checks exactly one thing**: whether "Article N" appears in the answer. It measures retrieval, never application — not a bug, a scoring convention, but you have to see it
- 16 new application questions (the rule was seen in training; the step that *uses* the rule was not), three models side by side: **base 0/16; normal build cites 15/16, applies 10/16; overfit build 16/16, 11/16** (the apply score includes 3 discounted lateness questions; remove them and it's 7/13, 8/13)
- The failure mode is highly consistent: **dumping the entire multi-tier rule** — ask "7 years of service, how many days of annual leave?" and it recites all three tiers, 5/10/15, without ever saying 10 days
- A harder fingerprint: the clause says "no more than **30** minutes each time", but the model rewrites it as 10/20/45 minutes to match the question — **the number is copied from the question, not remembered from the clause**
- Two things that don't rescue it: **a conclusion-first prompt** (15 of 16 answers unchanged verbatim), **100% verbatim match via overfitting** (apply improves by only 1)

## 1. First, a confession: 18/20 was always measuring retrieval

The scoring in part 1's eval pipeline is just these two lines:

```python
if no is None:                      # out-of-scope question
    ok = "未找到" in ans            # "未找到" = "not found"
else:
    ok = (f"第{no}条" in ans) and ("未找到" not in ans)   # "第{no}条" = "Article {no}"
```

**If "Article N" shows up in the answer, it counts as correct.** Whether the clause is followed by 5 days or 15 days, whether you should go to the director or the finance director — scoring doesn't look.

So the precise meaning of 18/20 is: "out of 20 new phrasings, it **found the right clause** in 18." Combined with the premise stated in part 1 (all the knowledge is in the training set), this is a pure retrieval exam. It's valuable — base at 0/20 shows retrieval is exactly what fine-tuning taught — but by design it can't answer one question:

**Once it finds the clause, will it use it?**

Probe B in part 2 ("I worked overtime until 11 pm on Friday, can I expense the taxi?") already ran into this wall: both builds cited clause 15 precisely, then stopped and recited it. 23 > 22 was right there in its mouth, and it wouldn't say it. At the time I attributed it to a missing "conclude after citing" format and added 20 conclusion-first samples. Didn't help.

This part measures that wall properly.

## 2. How the application questions were written

16 questions, one design principle: **the rule itself appears in the training set, but the step needed to answer — picking a tier, checking a boundary, converting — has never appeared.**

Three types:

| Type | Example | The step required |
|---|---|---|
| Swap the number | 7 years of service, how many days of annual leave? | 7 falls in the "5 or more, under 10" tier → pick 10 days |
| Hit the boundary | Late 3 times this month, 20 minutes each — is there a penalty? | 3 ≤ 3 **and** 20 ≤ 30 → no penalty |
| Rephrase | My grandmother passed away, how many days of bereavement leave? | "外婆" (grandmother) → maternal-grandparents tier → 1 day |

Alongside: who approves a 9800/1500 yuan reimbursement, the 4th forgotten clock-in, how many days of absenteeism a 3-hour absence counts as, whether a 650 yuan hotel stay is fully reimbursable, comp time from last quarter, annual leave on April 15… all isomorphic: **every brick of the rule was seen in training, but this wall was never built.**

Scoring has two layers — the key difference from every earlier eval in the series:

```python
cite = (f"第{no}条" in ans) and ("未找到" not in ans)   # citation hit: the right clause was found
ok   = correct tier in ans and no wrong tier in ans      # application hit: a single answer is given
```

The second layer is new. Ask about 7 years of annual leave; the answer contains 5 days, 10 days, and 15 days — **the information is all there, but nothing was chosen, so it's wrong.** Because "reproducing the rule" and "answering the question" are two different things: a reproduction can hold everything application needs while making no choice itself.

Three models: base, normal build (6 epochs, the one that scored 18/20), overfit build (30 epochs, the one with 100% verbatim match). Temperature 0.01, single run.

## 3. Results

![Citation hits vs. application hits](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_application_bars.png)

| Model | Citation hit | Application hit |
|---|---|---|
| Base | 0/16 | 0/16 |
| Normal, 6 epochs | 15/16 | 10/16 |
| Overfit, 30 epochs | **16/16** | **11/16** |
| Normal + conclusion-first prompt | 16/16 | 11/16 |

(The application score includes 3 lateness questions that scoring marked ✓ even though the rule the model states is wrong — see the footnote in section 5. Remove those 3 and application is **7/13, 8/13**; the dividing line stays where it was, just a little narrower. The 10/11 below all use the original scoring.)

The **base** model misses every question, and its answers sound convincing — asked about annual leave after 7 years, it says "According to the Regulations on Paid Annual Leave for Employees, there are usually 30 days of paid annual leave per year." Confidently made up, wildly wrong (the real regulation is 5/10/15 days; there's no 30-day tier). Fine-tuning pulled that 0/16 to 15/16. **Retrieval was taught from zero; on that point there's no doubt.**

But look at the second column: **cites 15–16, applies only 10–11.** The gap across those 5–6 questions is the dividing line between "memorized" and "learned".

![Per-question heatmap](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_application_heatmap.png)

The heatmap is blunter: **the failures at the application layer are always the same set of questions** — the 5 multi-tier questions both fine-tuned builds fail are identical; the normal build additionally gets one more wrong at the citation layer (see the next section).

## 4. Failure mode one: dumping the whole rule

For the normal and overfit builds, the questions failed at the **application layer** are word-for-word the same set — **every multi-tier question**:

> **Q:** 7 years of service, how many days of annual leave?
> **A:** 根据《员工手册》「年假」（第6条），年假标准为：入职满1年不满5年5天，满5年不满10年10天，满10年及以上15天。……
> *(According to the Employee Handbook, "Annual Leave", Article 6: 5 days for 1 to under 5 years of service, 10 days for 5 to under 10 years, 15 days for 10 years and above. ...)*

10 days is lying right there in the answer. It moved all three tiers out, **and never performed the one action of placing 7 years into "5 or more, under 10".** Who approves the 9800 yuan reimbursement — supervisor, director, and finance director all served up; grandmother's bereavement leave — 3 days and 1 day side by side.

This isn't missing knowledge — it's all in the output. It's **the difference between reproduction and selection**: the highest form of recitation is spreading the whole book open; application is pulling one page from it.

(This conclusion has a boundary: of the 16 questions, 5 are multi-tier; of the 11 non-multi-tier ones, 7 are genuinely answered correctly, 3 are the number-splicing of the next section, and 1 has the wrong clause number. "Can't select" refers to **the act of picking a tier from several**, not "application" as a whole.)

One detail worth noting: on the "4 consecutive days of absenteeism" question the normal build cited **Article 5** (the content was Article 4's, the number was Article 5's), while the overfit and prompt builds both got it right. 100% verbatim match bought a perfect 15 → 16 at the citation layer — **memorizing better does make retrieval more accurate; but application only moved from 10 to 11.**

## 5. Failure mode two: the numbers are copied from the question

Three lateness questions. Here's what both fine-tuned builds (and the prompt build) answered:

```
Training-set clause: 每月累计迟到或早退不超过3次且每次不超过30分钟的，不予处罚……
  (no more than 3 late arrivals or early departures per month, and no more
   than 30 minutes each time: no penalty ...)

Q: Late 5 times this month, 10 minutes each   → A: ……不超过3次且每次不超过10分钟的……   (… no more than 10 minutes each …)
Q: Late 3 times this month, 20 minutes each   → A: ……不超过3次且每次不超过20分钟的……   (… no more than 20 minutes each …)
Q: Late 2 times this month, 45 minutes each   → A: ……不超过3次且每次不超过45分钟的……   (… no more than 45 minutes each …)
```

**The 30-minute threshold was displaced by the number in the question.**

This clause appears 6 times in the training set, and every time it says 30. The model has it memorized — part 2's loss decomposition put the overfit build's factual-token perplexity at 1.0002 and the normal build's at only 1.012; the numbers are locked in. But at generation time, the slot in the template, "no more than _ minutes each time", **gets filled with the most salient number in the question** (both builds splice).

This is the most direct evidence of template completion: **the sentence pattern is remembered; the number is copied.** It learned what the lateness clause *looks like*, not what the lateness clause *says*. It also explains an old puzzle from part 1 — why clause numbers get mismatched: the first tokens written have no semantic condition to lean on, so they follow the nearest signal.

(An honest footnote: my scoring marked all three of these ✓, because the conclusion phrase "treat as personal leave / no penalty" is in the answer. But the conclusion is right only because the template's tail sentence happened to catch it — **the rule the model itself states is already wrong**. These ✓s have to be discounted — see section 8.)

## 6. Two controls, neither rescues it

Probe B left an open case: not concluding — was it a **data-format problem** (too few conclusion samples) or a **capability problem** (0.6B can't do it)? This part adds two controls.

**Control 1: conclusion-first prompt (inference side).** Touch no weights; just append one sentence to the question: "Answer directly in the first sentence, then cite the basis."

```
16 questions, 15 answers verbatim identical to the no-instruction run.
Only change: the absenteeism question's clause number jumped from Article 5 to Article 4.
```

The format is welded shut. Post-SFT output format is nearly immune to zero-shot instructions — in part 2's follow-up, +20 conclusion-first samples didn't fix it (data side), and now the prompt doesn't fix it either (instruction side). **Both levers tried, neither moved.**

**Control 2: overfit build (memory side).** 100% verbatim match (237/237), factual perplexity 1.0002 — by the "better memorized, better applied" intuition it should be clearly stronger. In fact: application 11 vs. 10, **only one more correct**, and the application-layer failure set is identical (the same 5 multi-tier questions; the 1-question gap comes from the normal build getting the absenteeism clause number wrong at the citation layer).

Three directions — data, instruction, memory — all point at the same wall. By my own protocol I shouldn't force a conclusion; both explanations stay on the table:

1. **Capability boundary**: picking a tier and checking a boundary need one step of compositional reasoning, and 0.6B simply can't do it;
2. **Format lock-in**: the capability may be there, but SFT welded the output into a "dumping template", and the two levers we tried were too weak (few-shot untested).

I can't separate the two. **Written as it is: I didn't solve this one.** All I can say: in the 0.6B + 264-sample configuration, retrieval can be taught to 15/16, while "pick one from several tiers" can't be taught (non-multi-tier application questions, 7/11, are doable).

## 7. Checklist v2 (continuing part 2, section 4.3)

1. **Score citation and application separately.** It's two lines in the scoring code; merge them and you'll believe you have 90 points
2. **Multi-tier rules need "pick the answer" questions.** Phrased as "what does this clause say", they only test retrieval — everything is in the answer and scoring is forever green
3. **Trace where each number came from.** Compare the number in the question with the number in the clause; whatever got displaced was copied — this is more honest than any loss
4. **When a prompt can't fix format, stop adding instructions.** Try data format (part 2, section 3: title-before-value succeeded on 5 questions); when data format can't fix it either (conclusion-first 0/4), then suspect capability — but only suspect: at this point the two explanations still can't be separated, so don't write "capability boundary" as a verdict
5. **Better memorized ≠ better applied.** Verbatim 91.6% → 100% bought citation 15 → 16 and left application untouched — spend the budget on format and question types, not on epochs

## 8. Honest limits

- **Scoring is regex matching, loose in some places and strict in others.** Loosest: the three lateness questions (passing because the conclusion phrase matched, while the stated rule is actually wrong). Strictest: the multi-tier questions (all the information correct but no selection, so wrong). I accept the strict direction — "didn't choose" means "didn't answer"; the loose direction is flagged in the section 5 footnote, and the corrected scores (7/13, 8/13) are backfilled under the table in section 3. All 64 answers were manually reviewed; both directions of misjudgment are on record
- **Single run, no seed repeats**, temperature 0.01. The resolution of 16 questions is 6.25 percentage points; the 10 vs. 11 difference is in the noise — **this post doesn't use it to argue the overfit build is stronger**, only the structural fact that "the failure set is the same"
- **0.6B + 264 samples: don't extrapolate.** Whether larger models, more data, or few-shot unlock application — this post has no evidence
- Application questions only cover **single-step selection**. Multi-step reasoning (the probe B family) is still 0/4; that wall hasn't moved
- In the base model's 0/16, the fabricated 30 days in the "Regulations on Paid Annual Leave for Employees" is its own prior, not handbook content — the question is unfair to it, but it happens to show that retrieval is what fine-tuning gave it

## Closing

Part 2 said "between acceptance and truth sits a correctly chosen metric". This part fills in the missing piece, and the conclusion is sharper than I expected:

**Retrieval was learned (0 → 15); selecting among tiers was not (application 10–11, 7–8/13 after discounting); format is welded (prompt doesn't move it).**

The line between "memorized" and "learned" is drawn on exactly this narrow gap: **can it pick the one correct answer out of everything it has recited?** Picking isn't within range of reproduction — it's a different thing, needing a different way of teaching (or a different model).

What this means for your task: the next time you see a 90%+ eval score, read the scoring code first. **Whether it tests "can find" or "can use" — the code won't lie, but it will answer a different question than the one you asked.**

---

Experiment script `scripts/test_application.py`, per-question report `output/application_results.txt`, prompt control `output/application_prompt_variant.txt`, figures `scripts/plot_application.py`. The 16 questions and the scoring regexes are all in the script; run it once and you'll know whether the numbers check out.

---

*This is part 8 of "Fine-Tuning on an 800-Yuan GPU".* All scripts, raw outputs, and figures for the series live in the `8gb-lora-lab/` directory of the series' GitHub repo.
