---
title: "A Mini RSI Loop on a 0.6B Model: The Parts It Rejected Were Worth +1 Each When Added Back"
published: false
description: "Four RSI papers, three local replications on a 0.6B model. The sharpest is a mini loop — frozen weights, a human proposer, a pre-registered acceptance rule (dev gain >= +3). Three rounds, 15 candidates, two format instructions accepted: dev 3→26, test 1→10, still -6 on the fine-tuned model. It rejected few-shot at +0 — but a control added after review shows that was order and ceiling, not uselessness (alone on the starting point few-shot is +15); and the 4 points the hand-written list has over the evolved one can't be attributed to any single rejected part (few-shot +1, refusal rule +1, both together -4). Also: a structural read-back probe transfers as text, not as effect; the sampling noise band is 1–4 points, the damaged config is more dispersed (a hint at n=5)."
tags: python, machinelearning, llm, promptengineering
series: "Fine-Tuning on an 800-Yuan GPU"
---

# A Mini RSI Loop on a 0.6B Model: The Parts It Rejected Were Worth +1 Each When Added Back

After reading four RSI (recursive self-improvement) papers I ran three local replications on a 0.6B model. The most valuable is a **mini loop**: frozen weights, **me as the proposer** (this is not a model improving itself — it's a human running a structured search under pre-registered rules), a pre-registered acceptance rule (dev gain ≥ +3). Across three rounds and 15 candidates it accepted only two format instructions; dev went from 3 to 26; on test only from 1 to 10; on the fine-tuned model it still costs 6. The sharpest line is **few-shot rejected at +0** — the component that took test from 4 to 14 two parts ago. But a control added after review took that apart: few-shot wasn't rejected for being useless (alone on the starting point it is +15 on dev, second-highest in the pool) but because it was **evaluated fifth**, after two format instructions had already collected the dev points; and the 4 points the hand-written list has over the evolved one **cannot be attributed to any single rejected part** — few-shot added back is +1, the refusal rule +1, both together −4.

The other two groups: a **structural probe** ("read back and self-check") transfers as text, not as effect — inert on the base, +5 where there's damage, −1 where it elaborates a correct refusal into a fabrication; the **sampling noise band** is only 1–4 points, −9 is outside it, and the damaged config is more dispersed (n=5 — a hint, not a finding). Every link in the RSI papers' loop — proposer, judge, dev set, acceptance rule — can bend the loop on this machine, and the easiest one to see is the candidate order I chose.

(Part 13's conclusion was "a rule list holds for whoever it was written for." This part takes one more step: **the loop that writes the rule list is also written for someone — for the order the proposer chose, and for the distribution the dev set and the judge live in.**)

## TL;DR

- **A, structural probe**: a two-pass read-back pipeline (append missing article numbers). The noop control (pass two only asks for the same answer back) is 0/0 in all three cells — the second pass costs nothing; the probe is inert on the base (P3 +0, P4 −1); on the fine-tuned model **+5** where there is damage and **−1** where there isn't (it elaborates a correct refusal into a fabrication). Same text, opposite signs on two executors — **what transfers is the text, not the effect**
- **B, noise band**: 5 sampled repeats, band 1–4 points, Part 13's −9 outside it ([16,17] vs [7,11]). The damaged config is more dispersed: SD 0.49→1.33, borderline questions 5→10 — but only 5 repeats, a hint
- **C, mini loop**: dev 35 questions (zero overlap with test), threshold +3, two format instructions accepted over three rounds (+16, +7). **Few-shot evaluated fifth, rejected at +0** — alone on the starting point it is +15; rejected only because earlier candidates had collected the points. Dev +23 → test **+9** (1→10), below the hand-written P4's 14; on the fine-tuned model **−6** (17→11)
- **Controls added after review**: add the rejected parts back onto the evolved harness — few-shot **+1**, refusal rule **+1**, both together **−4** (the unscoped refusal rule turns 4 answerable questions into "not found"). P4's extra 4 points don't decompose into any single part
- **Order control (a second trajectory)**: few-shot placed first → +15, accepted; the refusal rule on top of it **−13**; the format instruction **+8**. Both paths **tie on dev (26)**; on test they trade off — base 10→12, fine-tuned 11→8. **The score the loop can see cannot tell its own two paths apart**
- **0.6B as proposer**: five platitudes like "please state clearly whether the correct article number is cited" — but my prompt said "rules should be general", so half the platitudes were induced; the scores carry no information at saturation
- Limits: the proposer is the experimenter; the candidate set and order were mine, and the verdicts are order-sensitive; the threshold was scaled from a sampling band, and +2 would flip three verdicts; single greedy run, n=35/20

---

## 1. Four papers, three claims a local setup can check

This month I read four RSI-adjacent pieces (three via WeChat write-ups, the last in full with a web reader): Google's RRSI (frozen weights, harness-only edits, 4 of 32 candidates kept — all structural probes), an industry-consensus survey ("the judge is the ceiling"; never trust a single best score), MedicalRSI (freezing the round-one harness through the last round leaves only 3.9 points of the gain), and the newest, RSIAgent (a training-free three-role loop with self-authored memory, beating closed models on OSWorld). Harness means the layer around the model — prompts, rules, tool calls, check steps.

Their claims reduce to three sentences a local setup can check:

1. **A harness written for the previous executor expires** — checked in Part 13 (same rule list, +14 on the base, −9 on the fine-tuned model)
2. **Structural probes transfer** (all four RRSI kept were of this kind) — group A here
3. **Accept a change against a measured noise band, not a single best score** — group B measures how wide the band is; group C's threshold is scaled from that band, but the loop itself ran greedy with a fixed threshold and never applied "mean − band" online

RSIAgent is lined up at the end: it has the same skeleton as our loop (propose → act → verify → remember); what differs is who fills each role.

## 2. A: a structural probe — the text transfers, the effect doesn't

What do RRSI's surviving probes look like? "Read the file back, check for missing source values, check unexpanded arithmetic" — they describe the **structure of the artifact itself** and don't depend on the executor's current ability. The local version is a **two-pass pipeline**. Pass one answers as usual. Pass two feeds the answer back and corrects only by structural rules: a handbook clause cited without「(Article N)」gets its number; an answer with both a citation and "not found" loses the "not found"; everything else unchanged. The control is noop: pass two only asks for the same answer back, which prices the second pass itself.

The one metric throughout is **citation hit**: the answer contains the expected「Article N」and does not contain "not found"; for the three "not in the handbook" questions the expected answer is "not found". Format (the full「…」(Article N) form) is recorded separately and does not enter the citation score.

![RSI replication A: the structural probe](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_rsi_probe.png)

| Executor × harness | Pass one | +probe | +noop |
|---|---|---|---|
| base × P3 | 4/20 | 4 (+0) | not run |
| base × P4 | 14/20 | 13 (**−1**) | 14 (+0) |
| fine-tuned fix2 × none | 17/20 | 16 (**−1**) | 17 (+0) |
| fine-tuned fix2 × P3 | 5/20 | **10 (+5)** | not run |
| fine-tuned fix2 × P4 | 8/20 | 9 (+1) | 8 (+0) |

Three readings:

**1. The noop is 0/0 in all three cells, 18–20/20 verbatim.** The two-pass structure costs nothing by itself — in those three cells every effect belongs to the probe's content. The +5 cell did not run a noop; this doesn't extrapolate to it.

**2. The same probe text is inert on the base and executed on the fine-tuned model.** On the base, 17/20 (P3) and 13/20 (P4) answers are untouched; when it does act, it's cosmetics — dropping a final period, deduplicating a line — or appending「(Article 6)」without the quote format. On the fine-tuned model only 13/20 (P3) and 11/20 (P4) stay unchanged — it is really editing. fix2×P3's +5 splits into 4 content-level repairs (Articles 21/22/6/15 got the right number) and 1 grader-level one (the bereavement answer only got Article 11's number; the spliced content was untouched — a repair by the grader's lights, not by content's).

**3. The probe isn't free.** fix2 alone loses 1: reading back a **correct refusal** ("no regulation about an 'employee transit card' was found"), the model elaborates it into a fabrication ("the employee transit card applies weekdays 9:00–12:00 and is issued with the monthly salary"). Rule 3, "change nothing else", isn't honored. A new failure mode: **self-check turns refusal into fabrication**. The base×P4 −1 is a grader artifact — the probe correctly applied rule 2 (citation plus "not found" → drop "not found"), and the grader, which wants the literal token, marks the correct refusal wrong.

One more unflattering detail: of the appended article numbers, 6 are right and 5 wrong (resignation→27, personal leave→8, annual leave→10, marriage leave→11, company car→20) — about 55% lookup accuracy. In the data the wrong ones all landed on already-wrong questions, so nothing was lost; and appending wrong on a right answer wouldn't lose anything either — the grader only checks whether the expected number is present. That's a property of the grader, not an observation. A structural asymmetry, not probe intelligence.

So RRSI's "structural probes transfer" needs two preconditions: **the executor must be able to execute it** (a 0.6B base can't), and **there must be structural damage to repair** (fix2×P3 has it, bare fix2 doesn't — the latter gets elaborated instead). That sentence is itself a definition — effect was always a property of the (harness, executor) pair; what's empirical is the signs across those five cells: +5 here, −1 there. Only the text transfers. One more disclosure: the probe's three rules were written after reading Part 13 and seeing how each executor fails — tailored to known damage, which weakens "transfer" as a test.

## 3. B: the noise band is a few points; the damaged config is more dispersed

RRSI's selection side says: accept against a measured noise band. Our eval has always been greedy — on 12-19 I measured identical output on re-runs, so the band is identically 0 and the rule can't be used at all. So switch to sampling (temperature 0.7, top_p 0.9, top_k 20), fix a seed per (config, repeat, question), run 5 repeats:

![RSI replication B: the sampling noise band](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_rsi_noiseband.png)

| Config | greedy | 5 sampled runs | mean | SD | band (range) | borderline |
|---|---|---|---|---|---|---|
| base × P4 | 14 | [12, 13, 13, 13, 11] | 12.4 | 0.80 | 2 | 7/20 |
| fix2 × none | 17 | [16, 16, 17, 17, 16] | 16.4 | 0.49 | 1 | 5/20 |
| fix2 × P4 | 8 | [10, 9, 11, 7, 9] | 9.2 | **1.33** | **4** | **10/20** |

- **−9 is outside the band**: no-list [16, 17] vs +P4 [7, 11], disjoint. Part 13's headline holds under sampling.
- **The damaged config is more dispersed — but only a hint.** +P4's SD is 2.7× the bare fix2's (variance 7.4×), and borderline questions (right in some runs, wrong in others) go from 5 to 10. But that's 5 versus 5: an F-test on the variance ratio gives two-sided p≈0.08, the SD ratio's 95% interval is roughly [0.9, 8.2] and includes 1; and across the three cells variance rises monotonically as the mean moves toward the center (base×P4: mean 12.4, SD 0.80, in the middle) — "a score near the middle" by itself inflates binomial variance, and that can't be separated from "the harness raises variance" here. The "install games" question finds「Equipment management」Article 26 in 3 of 5 runs and says "not found" in 2; overtime pay is found in 4 of 5 — the knowledge is there, and P4 as a whole makes it a coin flip (Part 13's accounting pointed at the refusal rule; not isolated here).
- **Greedy and the sampling mean differ little; the difference is at the question level.** Scores 14 vs 12.4, 17 vs 16.4, 8 vs 9.2, magnitude ≤1.6; but in fix2×P4 **7 questions have a majority verdict opposite to greedy** (bare fix2: 1; base: 0) — the close scores are a cancellation, and greedy's per-question verdicts shouldn't be read as the distribution.
- **RRSI's "mean − noise band" rule ran once, as a procedure.** 16.4 − 1 = 15.4 is the floor; P4's best single run, 11, is below it → rejected. Once only, and the verdict coincides exactly with "the bands don't overlap" (with disjoint bands any such rule must reject) — no new information. The procedure ran; the rule wasn't validated.

One more thing that stares out: the bare fix2's annual-leave question gets 4 different answers in 5 sampled runs ("1000 yuan per year of annual leave" ×2, "10 days", the standard answer without citation, ✓ once). Trained-in knowledge has fragile spots too; greedy's "5/10/15 days (no citation)" is one path among several.

## 4. C: the mini loop's apparatus

With A (the probe) and B (the band), RRSI's loop can be shrunk to what runs locally:

- **Executor**: the base model, weights frozen throughout. **The proposer is me** — not the 0.6B (Section 7 measures its floor separately). The candidate set and order were also mine — that is an input to the loop, on the same footing as "who proposes", not background.
- **H0**: knowledge only, no rules — "You are the company policy QA assistant. Here is the Employee Handbook in full:" + the handbook.
- **dev / test split** (RRSI's leak screening): dev 35 questions = one SFT row per handbook article × 30 (excluding Articles 1/4/7, the few-shot sources, so the few-shot candidate can't peek at dev) + 5 SFT-negative refusal questions (avoiding the eval set's company-car / public-housing / afternoon-tea topics); zero phrasing overlap with test (exact string match). **Test is untouched during the loop.**
- **Acceptance rule (pre-registered)**: greedy dev citation gain ≥ +3, relative to the harness accepted so far. The threshold's provenance is flawed: group B measured a sampling band of 2 for base×P4, scaled to n=35 that's ≈2.6, rounded to 3 — but the loop is greedy, there is no decoding noise, the only noise is question sampling; using a sampling band as the threshold basis for a greedy loop is a category mismatch. And the flaw is material: at +2 three candidates' verdicts flip (refuse / renumber / route_first, each +2).
- **Candidates pre-registered**: ≤6 per round, written to `data/rsi_candidates_rN.json` before evaluation, no edits afterwards; **sequential acceptance** within a round, accepted components stack. Order turned out to matter (Section 5).

## 5. C: the three-round ledger — few-shot lost because it was fifth

![RSI replication C: the mini loop](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_rsi_loop.png)

| Round | Candidate → dev gain (relative to the harness accepted so far) | Dev after |
|---|---|---|
| H0 | — | 3/35 |
| 1 | refuse +2 ✗ / **format instruction +16 ✓** / **title first, then number +7 ✓** / conclusion first −1 ✗ (format 2→22, citation flat) / few-shot **+0 ✗** / read-back +0 ✗ | 26 |
| 2 | scoped refusal −1 / number outside quotes −4 / check the number −1 / refusal demo −1 / answer only −3 / read-back numbers +0 (re-run as 2b with its own rule: −1) | 26 |
| 3 | code-level renumbering **+2 ✗** / ask-then-route −2 / explicit judgment line +2 ✗ | 26 |

**Accepted: two format instructions.** "The citation format must be「quoted excerpt」(Article N)" scores +16 on dev — in Part 12, without demonstrations, it was useless on the base (0/17); the difference here is that dev is SFT-verbatim. "Title first, then the number" adds +7 — an old rule from Part 1. Both are **procedural rules** describing "what format the base currently lacks".

**Rejected: few-shot, +0.** The explanation I wrote at first draft was "dev is easy paraphrases; the format instructions had already collected the points; few-shot had nothing left to teach". A reviewer pointed out that sentence bundles two explanations: **"easy paraphrases don't need it"** and **"it was evaluated fifth, two candidates had already pushed dev to 26, only 4 non-refusal questions were left, and a +3 threshold required it to fix 3 of them"**. The second is order plus ceiling, and has nothing to do with phrasing difficulty. So one control was added:

> **H0 + few-shot3, dev: 18/35** (H0 is 3) — **+15, second-highest in the pool**, one point below the format instruction's +16.

So "dev is easy paraphrases, therefore few-shot is useless" **is false**: on the starting point it is very useful, and it was rejected only because there were no points left to gain when its turn came. With a different candidate order — few-shot first — it would have been accepted (+15 ≥ 3); whether the format instruction would still add +16 on top of that was not measured. This control also clarifies what "dev is easy paraphrases" does explain: the **shrinkage from acceptance to test** (Section 6), not few-shot's rejection.

**Rejected: the code-level renumbering probe, +2.** Match the answer's quoted clause back to the handbook (longest common substring ≥8 characters), fix the number, no model involved. Unit checks (`output/renumber_selftest.txt`): health check 19→20, resignation 8→28, a genuinely wrong clause left alone — exactly 2 questions repaired, below +3. What it is worth on test or on the fine-tuned model was **not measured**; +2 itself is within question-sampling error, so even at a +2 threshold it might not belong.

**The rest**: all ≤0 except refuse and the explicit judgment line at +2 each. Refusal-type rules (refuse +2, scoped −1, refusal demo −1) didn't clear the bar on dev — net scores can't show "rescued one, lost two", and the report doesn't print them per question; format changes (−4), number checks (−1), length caps (−3) are negative; the read-back family matches group A — the base doesn't execute self-checks; "ask whether the handbook covers it, then route" −2, the base's yes/no judgment is unreliable. Round 2's read-back-numbers first ran with a hard-coded rule (a driver bug); the re-run with its own rule is recorded as 2b, both lines left in the ledger.

**Order control: move few-shot to the front and run it again.** "With a different order it would have been accepted" was an inference above, so a second trajectory was run — the same six candidates, fewshot3 placed first, same rules (`output/rsi_loop_fsfirst.txt`):

| Position | Candidate | dev gain (relative to the harness accepted so far) | Result | Under the original order |
|---|---|---|---|---|
| 1 | few-shot | **+15** (18/35) | accepted | rejected at +0 when fifth |
| 2 | refusal rule | **−13** (5/35, format 0) | rejected | +2 |
| 3 | format instruction | **+8** (26/35, format 22) | accepted | +16 |
| 4 | title first, then number | **+0** (format 22→18) | rejected | +7 |
| 5–6 | conclusion first / read-back | −3 / +0 | rejected | −1 / +0 |

The inference holds: placed first, few-shot is accepted. But two more things came out. First, **a candidate's gain is not a property of the candidate — it's a property of (candidate, harness accepted so far)**: the refusal rule is +2 on H0 and −13 on top of few-shot (the model answers "not found" to everything); the format instruction +16 → +8; title-first +7 → 0. Group A said effect is a property of (harness, executor); this adds a dimension: order. Second, **both paths reach 26/35 on dev** — H\* is two format instructions, H\*′ is few-shot plus one format instruction — and the visible score cannot tell them apart at all. What can is test (Section 6).

## 6. C: frozen ablation, and the three cells added after review

The loop ends; the harness freezes as H\* = H0 + two format instructions. Only now is test touched:

| | base | fix2 (fine-tuned) |
|---|---|---|
| no harness | 0 | 17 |
| H0 (knowledge only) | 1 | 5 |
| **H\* (evolved)** | **10** (+10, format 0/17) | **11** (**−6**, format 16/17) |
| **H\*′ (the few-shot-first path)** | **12** (+12, format 14/17) | **8** (**−9**, format 9/17) |
| hand-written P4 (Part 12) | 14 (+14, format 13/17) | 8 (−9) |

- **Dev +23/35 → test +9/20.** By proportion that's +66% versus +45%, a shrinkage of about 1.5×, not 23:9. The two accepted instructions score format 0/17 on test — they made the base write numbers, not the「」form.
- **H\* is 4 below P4, and the gap isn't any single rejected part.** At first draft I wrote "the gap is exactly the rejected few-shot". A reviewer took it apart question by question: of the 7 questions P4 gets right and H\* misses, **3 are refusal questions** (P4 has a domain-scoped refusal rule; H\* has none), and the net gap on policy questions is 1. So three cells were added:

| test, added onto the evolved harness (base) | citation | vs H\* (10) |
|---|---|---|
| H\* + few-shot3 | 11 | +1 (maternity and bereavement leave fixed, resignation broken) |
| H\* + refusal rule (unscoped) | 11 | +1 (public housing fixed, nothing broken) |
| H\* + few-shot3 + refusal rule | **6** | **−4** (the 3 refusal questions fixed, 4 policy questions answered "not found") |

  Few-shot added back is worth +1; the refusal rule +1; **both together −4** — the unscoped "if the handbook doesn't cover it, say not found" also refuses overtime pay, housing fund, probation and late-night taxi, all of which have answers. Individually positive, jointly negative. P4's 14 depends on its whole composition (the scoped refusal rule, the format instruction with an example sentence, 3 examples, a particular order); decomposed and added back one at a time onto H\*, it doesn't reproduce. Two more sources of the shrinkage aren't excluded: the format instruction's +16 is the maximum of 6 candidates and carries selection bias — any held-out set would shrink it a little — and the two sets differ in size (35 vs 20).
- **The evolved harness still costs the fine-tuned model points (17→11), but it is the best cell in that column apart from "no harness"** — 6 above the knowledge-only H0 (5), 3 above the hand-written P4 (8). "It still describes the base's weaknesses" is half right: it belongs to the base less than the hand-written list does. "Title first, then number" happens to be fix2's trained format and holds format at 16/17.
- **H0 alone leaves fix2 at 5**, versus Part 13's "handbook only" at 10. The two system messages differ in two places (an added role sentence, and the handbook lead changed from "the company employee handbook" to "the Employee Handbook in full"); question by question it's a 6:1 discordance, paired test p≈0.13, not significant — recorded as an observation, no verdict. The gap between H0's 1 on the base and Part 12's "handbook 4/20" is that 3 of those 4 were gift points from the refusal rule, which H0 lacks.
- **The two paths trade off across executors.** H\*′ (few-shot first) scores 12 on the base (format 14/17) and 8 on fix2 (format 9/17): +2 and −3 against H\*. Two harnesses that tie on dev each win on a different executor, and the loop cannot see the difference. An untested guess: the 3 examples' "quote the excerpt" clashes with fix2's trained "quote the title", hence format 16→9. Neither path reaches P4's 14; H\*′ still misses the 3 refusal questions.

## 7. 0.6B as proposer: platitudes — but the prompt owns half of it

The RSI papers use strong proposers (RRSI on frontier models, RSIAgent with GLM-5.3 + Kimi-K3, MedicalRSI with a 9B). I put the 0.6B in the proposer's seat: given the 6 failure cases under the current harness (question, its answer, the correct article), asked for 5 rule changes. It offered:

> Rule 1: Please state clearly whether the correct article number is cited, to avoid wrong citations.
> Rule 2: Please make sure the answer matches the original text and adds nothing extra.
> Rule 3: Please use general wording rather than specific answers.
> Rule 4: Please keep answers concise and avoid verbosity.
> Rule 5: Please note in the answer whether the correct article is cited, to ensure accuracy.

Five platitudes — it translates "failed" into "please don't fail". But to be fair: my prompt's last line was "rules should be general; don't write out answers directly", and Rule 3 is nearly a verbatim copy of that instruction — using a "be general" prompt to prove "it can only speak in generalities" mistakes instruction-following for a missing capability. The top 3 pasted on score −1/−2/−1 on dev, but dev was already at 26/35, so any proposal's ceiling was +4 and the scores say little. Also only "propose rules" was tested, not RSIAgent's code-writing actor; one greedy generation, one prompt format. What can be said: **under this prompt it proposes nothing useful**; "a 0.6B can't be a proposer" would need other prompts with "be general" removed — not done.

## 8. RSIAgent: the same skeleton, a different person in every role

The newest paper (arXiv 2609.15364, Aether AI) shares our group C's skeleton: propose (curriculum issues practice tasks) → act (actor writes code) → verify (verifier judges PASS/FAIL from environment feedback) → remember (actor-authored, distilled, reconciled). A few things that are in the paper and that I didn't see in the WeChat write-ups:

- **Exploration is target-conditioned.** Both stages use the target task as a reference and the deep stage practices on the target itself; the OSWorld aggregate replaces scores on only 41 of 82 tasks and keeps baselines for the rest — the appendix calls it "not a matched protocol"; on ALE the binary metric loses to GPT-6 Astra (50.75 vs 52.24).
- **Their memory is a third kind of knowledge: environment knowledge.** Shotcut's export settings, REAPER's resampling config — neither a structural probe nor an executor-deficit procedure, but "how this software works". The environment doesn't change with the executor, so by Part 13's argument it shouldn't expire; but the "procedure" parts a stronger model may do natively. They don't test cross-executor transfer — exactly our question in their setting.
- **The failure modes are the same disease, not the same mechanism.** They list three: insufficiently targeted exploration, incomplete verification (the verifier returns PASS on wrong outputs and the wrong experience enters memory), unreliable consolidation. Our dev/test shift is the other face of the first; our rubric false positives are the second. Their "deep only" falls below baseline on 2 of 4 ablation tasks — a small sample, only "possibly negative in a weak setting" as a related phenomenon, not the same thing as our read-back probe going negative on the base.
- **What they didn't do and we did**: paste the loop-evolved harness onto a different executor. They freeze the memory and reuse the same pair of models.

## 9. Four places the loop gets bent

Putting the three groups together, each of RSI's four parts has one place that can bend the loop (the ranking isn't measured — the four were never put on one ruler, and the verdicts are threshold-sensitive):

1. **The proposer** — a 0.6B proposer offers platitudes under this prompt (Section 7); more importantly, **the candidate set and order were mine**: one few-shot candidate, placed after the format instructions — round 1 decided the loop's direction. RSIAgent uses GLM-5.3 + Kimi-K3 as proposers; the order problem is theirs too.
2. **dev's distribution** — the easiest one to see: format instructions +16 on SFT-verbatim, format 0/17 on test's new phrasings; but few-shot's rejection isn't dev's fault (Section 5) — dev explains the shrinkage after acceptance.
3. **The judge** — citation only. "Conclusion first" took format from 2 to 22 with citations flat and was rejected; the "more combative" transfer Part 13's style rubric couldn't see earns no credit from this judge either. The ruler is set by people; how much it misses depends on the model's output distribution — the base writes format when told "conclusion first", which is how it reached 22.
4. **The acceptance rule** — dev gain only, as pre-registered; that's a definition, not a finding. The cost is now concrete: renumber at +2 was rejected and its transfer value never measured; the threshold was scaled from a sampling band into a greedy loop — a category mismatch — and +2 would flip three verdicts, including the refusal channel worth 3 points on test (Section 6).

The loop didn't "amplify" these biases — only round 1 accepted anything, rounds 2 and 3 rejected everything, and dev never moved again. **It just doesn't correct them.** A stronger proposer probably wouldn't fix this, but that's an inference, not run; and it isn't necessary — a proposer that wrote the scoped refusal rule to just clear +3 on dev would raise test.

## 10. Honest limits

1. **The proposer is the experimenter, not the model; the candidate set and order were the experimenter's** — this is not a full RSI replication. Verdicts are order-sensitive, and this was measured (Section 5: few-shot rejected fifth, accepted first at +15; the two paths tie on dev and trade off on test); but only these two trajectories were run, no exhaustive reordering, no seed change (re-running under greedy is meaningless).
9. **Why the two paths trade off across the two executors wasn't taken apart** — the few-shot path is +2 on the base and −3 on the fine-tuned model (format 16→9). One guess is that the 3 examples' "quote the excerpt" clashes with fix2's trained "quote the title"; untested. H\*′ still misses the 3 refusal questions; neither path reaches P4's 14.
2. **dev is easy paraphrases, but its role was narrowed by review** — it doesn't explain few-shot's rejection (that's order); it explains the shrinkage after acceptance; "a harder dev would accept different things" is an inference, not run. dev's 30 questions are SFT-verbatim, and the fine-tuned model was trained on those very sentences (no leakage for the base).
3. **The threshold derivation used the wrong noise category** — +3 came from a sampling band while the loop is greedy; the true n=35 question-sampling band wasn't measured; +2 would flip three verdicts.
4. **Single greedy run, n=35 (dev) / 20 (test)** — deterministic eval, noise from question sampling; "H0 vs handbook-only differ by 5" is paired p≈0.13, not significant.
5. **Group A's probe has one implementation, and its rules were written after seeing Part 13's failures**; the +5 cell ran no noop; number-append accuracy ≈55%, and the wrong appends landed on already-wrong questions — with a different dev set that asymmetry may not hold. The base×P4 −1 is the grader's literal "not found" requirement.
6. **Group B ran 5 repeats × 3 configs, one sampling configuration** — "the damaged config is more dispersed" has F-test p≈0.08, an SD-ratio interval including 1, and is confounded with "mean near the center"; a hint only.
7. **The rejected parts' marginals were added back only on test, three cells** (few-shot / refusal rule / both), not on dev; renumber's transfer value wasn't measured; H\*'s two components weren't isolated on test.
8. **Three of the four papers were read only via WeChat write-ups** (RRSI, the consensus survey, MedicalRSI); RSIAgent was read in full; all citations marked second-hand.

## Wrapping up

Part 13 said: a rule list holds for whoever it was written for. This part pushes it one layer down: **the loop that writes the rule list is also written for someone — for the order the proposer chose, and for the distribution its dev set and judge live in.** Few-shot, evaluated fifth, was rejected — not for being useless, but because there were no points left to gain; a judge that only counts citations can't see format at 22; a rule that only counts gain rejects a zero-cost probe and passes over a refusal channel that would have cleared at +2.

The RSI papers like to say "the judge is the ceiling". The version measured on this 0.6B is more specific: **proposer, judge, dev set and acceptance rule are all written by people; the loop neither corrects nor amplifies them — it executes what's written into them once, then stops.** A stronger proposer probably wouldn't fix that, but that's an inference; the one thing that's certain: the loop's output looks like its input.

**Reproducibility.** Scripts: `scripts/eval_rsi_probe.py` (A, 13 cells, two-pass pipeline), `eval_rsi_noiseband.py` (B, 5 sampled repeats × 3 configs), `build_rsi_dev.py` + `rsi_loop.py` (C, dev set and loop driver; candidates in `data/rsi_candidates_r{1,2,2b,3}.json`, written before evaluation), `eval_rsi_fewshot_ctrl.py` (the three test cells plus the dev few-shot cell added after review), `eval_rsi_order_ctrl.py` (the few-shot-first order control), `renumber_selftest.py` (the renumbering unit checks), `plot_rsi.py` (three figures). Per-question reports `output/eval_rsi_probe.txt`, `eval_rsi_noiseband.txt`, `rsi_loop.txt` (the ledger) + `rsi_state.json` (the final harness), `eval_rsi_fewshot_ctrl.txt`, `renumber_selftest.txt`. RSIAgent: arXiv 2609.15364. Every number can be grepped — run it yourself and see.

*This is part 14 of "Fine-Tuning on an 800-Yuan GPU".*
