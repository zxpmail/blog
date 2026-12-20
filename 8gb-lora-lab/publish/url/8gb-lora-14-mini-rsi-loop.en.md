---
title: "A Mini RSI Loop on a 0.6B Model: It Rejected the One Component That Mattered"
published: false
description: "Four RSI papers, three local replications on a 0.6B model. The sharpest: a mini loop with frozen weights, a human proposer and a pre-registered acceptance rule (dev gain >= +3). Across 15 candidates it accepted two format instructions and rejected few-shot — the switch that took the test set from 4 to 14 two parts ago — because dev is SFT-verbatim (easy paraphrases) and format instructions alone score +16 there. Dev 3→26, test 1→10; the evolved harness still costs the fine-tuned model 6 points. Also: a structural read-back probe transfers as text, not as effect; the sampling noise band is 1–4 points but the damaged config's variance doubles."
tags: python, machinelearning, llm, promptengineering
series: "Fine-Tuning on an 800-Yuan GPU"
---

# A Mini RSI Loop on a 0.6B Model: It Rejected the One Component That Mattered

After reading four RSI (recursive self-improvement of harnesses) papers, I ran three local replications on a 0.6B model. The most valuable is a **mini loop**: frozen weights, me as the proposer, a pre-registered acceptance rule (dev gain ≥ +3). Across three rounds and 15 candidates it accepted two format instructions and **rejected few-shot — the switch that took the test set from 4 to 14 two parts ago** — because dev is SFT-verbatim (easy paraphrases), where format instructions alone score +16. Dev went from 3 to 26; test only from 1 to 10; the evolved harness still costs the fine-tuned model 6 points. The other two: a **structural probe** ("read back and self-check") transfers as text, not as effect — inert on the base, +5 where there's damage to repair, −1 where it elaborates a correct refusal into a fabrication; the **sampling noise band** is only 1–4 points, but the damaged config's variance and borderline-question count double. Every link in the RSI papers' loop — proposer, judge, dev set, acceptance rule — can bend the loop, and the one that bent it most here is dev.

(Part 13's conclusion was "a rule list holds for whoever it was written for." This part takes one more step: **the loop that writes the rule list is also written for someone — for the distribution the dev set and the judge live in.**)

## TL;DR

- **A, structural probe**: a two-pass read-back pipeline. The noop control is 0/0 in all three cells (the second pass costs nothing); the probe is inert on the base (P3 +0, P4 −1); fix2×P3 **+5** (title-style citations broken by the format instruction get their article numbers back); fix2 alone **−1** (a correct "not found" about an employee transit card is elaborated into fabricated card rules). **What transfers is the text, not the effect**
- **B, sampling noise band**: 5 sampled repeats, band 1–4 points; Part 13's −9 is outside it ([16,17] vs [7,11] don't overlap). New finding: **a harness doesn't just lower the mean, it raises the variance** — the damaged config's SD is 1.33 with 10/20 borderline questions, double the bare fix2; over-refusal becomes a coin flip. RRSI's "mean − noise band" rule works: floor 15.4, P4's best single run 11 → rejected
- **C, mini loop**: dev 35 questions = 30 SFT-verbatim + 5 negatives (zero overlap with test), threshold +3, 15 candidates over three rounds, two format instructions accepted. **Few-shot is rejected at +0 on dev**; a code-level renumbering probe (zero cost, transfers by construction, fixes exactly 2) is rejected by the threshold. Dev +23 → test **+9** (1→10), worse than the hand-written P4's 14; on the fine-tuned model still **−6** (17→11)
- **0.6B as proposer**: given 6 failure cases it proposes 5 rules, all platitudes like "please state clearly whether the correct article number is cited"; the top 3 score −1/−2/−1
- **RSIAgent side by side**: its memory is a third kind of knowledge (environment knowledge); its exploration is target-conditioned; its failure mode "incomplete verification → wrong experience enters memory" is the same disease as our rubric false positives; cross-executor transfer untested
- Limits: the proposer is the experimenter, not the model; "dev is easy paraphrases" is itself part of the finding; single greedy run, n=35/20/10; one implementation of the code-level probe

---

## 1. Four papers, three claims a local setup can check

Over the past month I read four RSI-adjacent pieces (three via WeChat write-ups, the last one in full): Google's RRSI (frozen weights, harness-only edits, 4 of 32 candidates kept — all structural probes), an industry-consensus survey ("the judge is the ceiling"; never trust a single best score), MedicalRSI (freezing the round-one harness through the last round leaves only 3.9 points of the gain), and the newest, RSIAgent (a training-free three-role loop with self-authored memory, beating closed models on OSWorld).

Their claims reduce to three sentences a local setup can check:

1. **A harness written for the previous executor expires** — checked in Part 13 (same rule list, +14 on the base, −9 on the fine-tuned model)
2. **Structural probes transfer** (all four RRSI kept were of this kind) — group A here
3. **Accept a change against a measured noise band, not a single best score** — group B; then put both into an actual loop — group C

RSIAgent is lined up at the end: it has the same skeleton as our loop (propose → act → verify → remember); what differs is who fills each role.

## 2. A: a structural probe — the text transfers, the effect doesn't

What do RRSI's surviving probes look like? "Read the file back, check for missing source values, check unexpanded arithmetic" — they describe the **structure of the artifact itself** and don't depend on the executor's current ability. The local version is a **two-pass pipeline**. Pass one answers as usual. Pass two feeds the answer back and corrects only by structural rules: a handbook clause cited without「(Article N)」gets its number; an answer with both a citation and "not found" loses the "not found"; everything else unchanged. The control is noop: pass two only asks for the same answer back, which prices the second pass itself.

![RSI replication A: the structural probe](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_rsi_probe.png)

| Executor × harness | Pass one | +probe | +noop |
|---|---|---|---|
| base × P3 | 4/20 | 4 (+0) | — |
| base × P4 | 14/20 | 13 (**−1**) | 14 (+0) |
| fix2 × none | 17/20 | 16 (**−1**) | 17 (+0) |
| fix2 × P3 | 5/20 | **10 (+5)** | — |
| fix2 × P4 | 8/20 | 9 (+1) | 8 (+0) |

Three readings:

**1. The noop is 0/0 in all three cells, 18–20/20 verbatim.** The two-pass structure costs nothing by itself — every effect below belongs to the probe's content.

**2. The same probe text is inert on the base and executed on the fine-tuned model.** On the base, 17/20 (P3) and 13/20 (P4) answers are untouched; when it does act, it's cosmetics — dropping a final period, deduplicating a line — or appending「(Article 6)」without the quote format. On fix2 only 13/20 (P3) and 11/20 (P4) stay unchanged — it is really editing. fix2×P3's +5 is real: the title-style citations the format instruction broke ("travel lodging standard: no more than 500 yuan per night in first-tier cities…") get their correct numbers back (Articles 21/22/6/11/15), half the damage repaired. One of fix2×P4's points is a **re-lookup**: the spliced bereavement answer ("13 days, within 1 year of the marriage certificate") is rewritten to Article 11's actual content.

**3. The probe isn't free.** fix2 alone loses 1: reading back a **correct refusal** ("no regulation about an 'employee transit card' was found in the handbook"), the model elaborates it into a fabrication ("the employee transit card applies weekdays 9:00–12:00 and is issued with the monthly salary"). Rule 3, "change nothing else", isn't honored. A new failure mode: **self-check turns refusal into fabrication**. The base×P4 −1 is a grader artifact — the probe correctly applied rule 2 (citation plus "not found" → drop "not found"), and the grader, which wants the literal token, marks the correct refusal wrong.

One more unflattering detail: of the appended article numbers, 6 are right and 5 wrong (resignation→27, personal leave→8, annual leave→10, marriage leave→11, company car→20) — about 55% lookup accuracy. The wrong ones land on already-wrong questions, so nothing is lost; a right answer with a wrong number appended stays right (the expected number is still there, no "not found"). That's a structural asymmetry, not probe intelligence.

So RRSI's "structural probes transfer" needs two preconditions: **the executor must be able to execute it** (a 0.6B base can't), and **there must be structural damage to repair** (fix2×P3 has it, bare fix2 doesn't — the latter gets elaborated instead). What transfers is the text, not the effect.

## 3. B: the noise band is a few points, but the harness raises variance

RRSI's selection side says: accept against a measured noise band. Our eval has always been greedy — on 12-19 I measured identical output on re-runs, so the band is identically 0 and the rule can't be used at all. So switch to sampling (temperature 0.7, top_p 0.9, top_k 20), fix a seed per (config, repeat, question), run 5 repeats:

![RSI replication B: the sampling noise band](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_rsi_noiseband.png)

| Config | greedy | 5 sampled runs | mean | SD | band | borderline |
|---|---|---|---|---|---|---|
| base × P4 | 14 | [12, 13, 13, 13, 11] | 12.4 | 0.80 | 2 | 7/20 |
| fix2 × none | 17 | [16, 16, 17, 17, 16] | 16.4 | 0.49 | 1 | 5/20 |
| fix2 × P4 | 8 | [10, 9, 11, 7, 9] | 9.2 | **1.33** | **4** | **10/20** |

- **−9 is outside the band**: no-list [16, 17] vs +P4 [7, 11], disjoint. Part 13's headline holds under sampling.
- **New finding: a harness doesn't just lower the mean, it raises the variance.** The damaged config's SD is 2.7× the bare fix2's; borderline questions (right in some runs, wrong in others) go from 5 to 10. Over-refusal becomes a coin flip — the "install games" question finds「Equipment management」Article 26 in 3 of 5 runs and says "not found" in 2; overtime pay is found in 4 of 5. The knowledge is there; the refusal rule makes it random. The greedy 8 is unrepresentative of that distribution: **7 questions have a majority verdict opposite to greedy** (bare fix2: 1; base: 0).
- **RRSI's rule works**: "mean − noise band": 16.4 − 1 = 15.4 is the floor; P4's best single run, 11, is below it → rejected. Best-of-5 can't rescue it.
- Greedy isn't an unbiased estimate of the sampling mean: base 14 vs 12.4, fix2 17 vs 16.4 (optimistic), fix2+P4 8 vs 9.2 (pessimistic). Magnitude ≤1.6; no verdict changes.

One more thing that stares out: the bare fix2's annual-leave question gets 4 different answers in 5 sampled runs ("1000 yuan per year of annual leave" ×2, "10 days", the standard answer without citation, ✓ once). Trained-in knowledge has fragile spots too; greedy's "5/10/15 days (no citation)" is one path among several.

## 4. C: the mini loop's apparatus

With A (the probe) and B (the band), RRSI's loop can be shrunk to what runs locally:

- **Executor**: the base model, weights frozen throughout. **The proposer is me** — not the 0.6B (Section 7 measures its floor separately). This must be disclosed in writing: it isn't "a model improving itself", it's "a human running a structured search under pre-registered rules".
- **H0**: knowledge only, no rules — "You are the company policy QA assistant. Here is the Employee Handbook in full:" + the handbook.
- **dev / test split** (RRSI's leak screening): dev 35 questions = one SFT row per handbook article × 30 (excluding Articles 1/4/7, the few-shot sources, so the few-shot candidate can't peek at dev) + 5 SFT-negative refusal questions (avoiding the eval set's company-car / public-housing / afternoon-tea topics); zero phrasing overlap with test (the original 20-question eval). **Test is untouched during the loop.**
- **Acceptance rule (pre-registered)**: greedy dev citation gain ≥ +3. Where the threshold comes from: group B measured a sampling band of 2 at n=20; scaled to n=35 that's ≈2.6, rounded to 3.
- **Candidates pre-registered**: ≤6 per round, written to `data/rsi_candidates_rN.json` before evaluation, no edits afterwards; sequential acceptance within a round, accepted components stack.

## 5. C: the three-round ledger — it rejected the switch

![RSI replication C: the mini loop](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_rsi_loop.png)

| Round | Candidate → dev gain | Dev after |
|---|---|---|
| H0 | — | 3/35 |
| 1 | refuse +2 ✗ / **fmt_meta +16 ✓** / **title_first +7 ✓** / conclusion_first −1 ✗ (format 2→22 but citation flat) / fewshot3 **+0 ✗** / readback +0 ✗ | 26 |
| 2 | refuse_scoped −1 / quote_then_number −4 / check_number −1 / fewshot_refusal −1 / answer_only −3 / readback_numbers +0 (re-run as 2b with its own rule: −1) | 26 |
| 3 | renumber (code-level) **+2 ✗** / precheck (code-level) −2 / route_first +2 ✗ | 26 |

The two accepted, then the rejected.

**Accepted: two format instructions.** "The citation format must be「quoted excerpt」(Article N)" scores +16 on dev — the same instruction that was useless on test in Part 13 (0/17). "Title first, then the number" adds +7 — an old rule from Part 1 (title-first format stabilizes citations). Both are **procedural rules** describing "what format the base currently lacks".

**Rejected: few-shot, +0.** The most pointed line in this part. In Part 13 few-shot was the switch that took test from 4 to 14; here, format instructions have already collected all the dev points, and few-shot has nothing left to teach. **Dev is SFT-verbatim (easy paraphrases); test is new phrasings (hard paraphrases) — format instructions suffice on easy ones and buy nothing on hard ones; few-shot teaches "search for what the example looks like", which only matters on hard ones.** The loop can't see that layer; it sees +0 < +3.

**Rejected: the code-level renumbering probe, +2.** The cleanest RRSI-style structural probe — match the answer's quoted clause back to the handbook (longest common substring ≥8 characters), fix the number, no model involved, zero cost, transfers by construction. Unit checks: health check 19→20, resignation 8→28, reimbursement 23 untouched (a genuinely wrong clause — correctly not "fixed"). On dev it repairs exactly 2 questions, below the +3 threshold, rejected. **The acceptance rule optimizes dev gain, not transferability.**

**Everything else ≤0.** Refusal-type rules (refuse_scoped, fewshot_refusal) can't rescue a single refusal question on dev — with the handbook and a "cite" instruction in hand, the model won't say "not found". Format changes (quote_then_number −4), number checks (check_number −1), length caps (answer_only −3) are negative; the readback family matches group A — the base doesn't execute self-checks; precheck (ask "does the handbook cover this" first, then route) −2 — the base's yes/no judgment is unreliable.

## 6. C: frozen ablation — dev +23, test +9, −6 on the fine-tuned model

The loop ends; the harness freezes as H\* = H0 + two format instructions. Only now is test touched:

| | base | fix2 (fine-tuned) |
|---|---|---|
| no harness | 0 | 17 |
| H0 (knowledge only) | 1 | 5 |
| **H\* (evolved)** | **10** (format 0/17) | **11** (format 16/17) |
| hand-written P4 (Part 12) | 14 (format 13/17) | 8 |

- **Dev +23 → test +9.** H\* takes the base from 1 to 10 on test — below the hand-written P4's 14, and the gap is exactly the rejected few-shot. Format 0/17: the two format instructions made the base write numbers but not the「」format.
- **The evolved harness still bites the trained executor**: fix2 17→11 (−6). Less than the hand-written P4's −9 — "title first, then number" happens to be fix2's trained format and holds format at 16/17; the citation score still falls. Part 13's conclusion reproduces on an *evolved* harness: it still describes the base's weaknesses.
- **H0 alone leaves fix2 at 5** — 5 below Part 13's "handbook only" (10); the only difference is one role sentence ("You are the company policy QA assistant"). Single run, ≈2.3 standard errors; recorded as an observation, not a verdict.
- **The dev → test shrinkage isn't accidental**: every accepted step on dev targeted easy paraphrases. RRSI's leak screening blocks answer leakage, not distribution shift.

## 7. 0.6B as proposer: platitudes only

The RSI papers use strong proposers (RRSI on frontier models, RSIAgent with GLM-5.3 + Kimi-K3, MedicalRSI with a 9B). I put the 0.6B in the proposer's seat: given the 6 failure cases under the current harness (question, its answer, the correct article), asked for 5 rule changes. It offered:

> Rule 1: Please state clearly whether the correct article number is cited, to avoid wrong citations.
> Rule 2: Please make sure the answer matches the original text and adds nothing extra.
> Rule 3: Please use general wording rather than specific answers.
> Rule 4: Please keep answers concise and avoid verbosity.
> Rule 5: Please note in the answer whether the correct article is cited, to ensure accuracy.

The top 3 pasted on: dev −1 / −2 / −1. All platitudes — it translates "failed" into "please don't fail". **This is the actor / curriculum capability floor that RSIAgent and MedicalRSI rely on; a 0.6B doesn't have it.**

## 8. RSIAgent: the same skeleton, a different person in every role

The newest paper (arXiv 2609.15364, Aether AI) shares our group C's skeleton: propose (curriculum issues practice tasks) → act (actor writes code) → verify (verifier judges PASS/FAIL from environment feedback) → remember (actor-authored, distilled, reconciled). Points worth lining up:

- **Their memory is a third kind of knowledge: environment knowledge.** Shotcut's export settings, REAPER's resampling config — neither a structural probe nor an executor-deficit procedure, but "how this software works". The environment doesn't change with the executor, so by Part 13's argument it shouldn't expire; but the "procedure" parts a stronger model may do natively. They don't test cross-executor transfer — exactly our question in their setting.
- **Exploration is target-conditioned.** Both stages use the target task as a reference and the deep stage practices on the target itself; the OSWorld aggregate replaces scores on only 41 of 82 tasks and keeps baselines for the rest — the appendix calls it "not a matched protocol"; on ALE the binary metric actually loses to GPT-6 Astra. The WeChat summary mentioned none of these.
- **The failure modes are isomorphic to ours.** They list three: insufficiently targeted exploration, incomplete verification (the verifier returns PASS on wrong outputs and the wrong experience enters memory), unreliable consolidation. Our dev/test shift is the other face of the first — practice never challenged the hard paraphrases; our rubric false positives are the second; their deep-only falling below baseline is the same thing as our readback/precheck going negative on a weak executor.
- **What they didn't do and we did**: paste the loop-evolved harness onto a different executor. They freeze the memory and reuse the same pair of models.

## 9. Four places the loop gets bent

Putting the three groups together, each of RSI's four parts has one place that bends the loop:

1. **The proposer's capability floor** — a 0.6B proposer offers platitudes (Section 7). RSIAgent uses GLM-5.3 + Kimi-K3.
2. **dev's distribution** — format instructions +16 and few-shot +0 on easy paraphrases; the loop precisely rejects the part that matters on hard ones (Sections 5–6). The biggest bend in this part.
3. **The judge** — ours is single-metric (citation hit). conclusion_first took format from 2 to 22 with citations flat and was rejected; the "more combative" transfer the rubric can't see earns no credit either. RSIAgent's "incomplete verification" is the same disease.
4. **The acceptance rule** — "gain ≥ band" optimizes dev gain, not transferability: a zero-cost code-level probe at +2 is rejected; two format instructions useless on test at +16/+7 are accepted.

Only the first is the model's problem. The other three are **people's problems** — how dev is chosen, what the judge measures, which way the rule leans. The RSI literature calls this layer "the harness"; what this part measured is: **the harness's biases get amplified, precisely, by the loop.**

## 10. Honest limits

1. **The proposer is the experimenter, not the model** — this is not a full RSI replication but a structured search with a human proposer and a pre-registered rule. Section 7 measures the 0.6B proposer's floor; a strong model in the proposer's seat was not run.
2. **dev being easy paraphrases is itself part of the finding** — but "rebuild dev with hard paraphrases and the loop will accept few-shot" is an inference, not run. Rebuilding dev needs new data.
3. **Single greedy run, n=35 (dev) / 20 (test)** — deterministic eval, noise from question sampling; the +3 threshold is scaled from an n=20 sampling band, and the true n=35 band wasn't measured.
4. **The probe in group A has one implementation** (two-pass read-back, three structural rules); number-append accuracy ≈55%, and the wrong appends land on already-wrong questions so nothing is lost — with a different dev set that asymmetry may not hold. The base×P4 −1 is the grader's literal "not found" requirement.
5. **Group B ran 5 repeats × 3 configs** — a coarse band estimate; one sampling configuration (Qwen's recommended settings).
6. **One code-level probe** (renumbering); "ask whether the handbook covers it, then route" is another, −2.
7. **Three of the four papers were read only via WeChat write-ups** (RRSI, the consensus survey, MedicalRSI); RSIAgent was read in full with a web reader; all citations marked second-hand.
8. **H0 on fix2 is 5 vs Part 13's "handbook only" 10** — one role sentence apart, single run, not taken apart.

## Wrapping up

Part 13 said: a rule list holds for whoever it was written for. This part pushes it one layer down: **the loop that writes the rule list is also written for someone — for the distribution its dev set and judge live in.** If dev is easy paraphrases, it precisely rejects what hard paraphrases need; if the judge only counts citations, it can't see format at 22 or the "more combative" transfer; if the rule only counts gain, it rejects a zero-cost transferable probe.

The RSI papers like to say "the judge is the ceiling". The version measured on this 0.6B is more specific: **the judge, the dev set and the acceptance rule are all written by people; the loop just amplifies — precisely, round after round — whatever bias is written into them.** A stronger proposer doesn't fix that; it only converges on the same bias faster.

**Reproducibility.** Scripts: `scripts/eval_rsi_probe.py` (A, 12 cells, two-pass pipeline), `eval_rsi_noiseband.py` (B, 5 sampled repeats × 3 configs), `build_rsi_dev.py` + `rsi_loop.py` (C, dev set and loop driver; candidates in `data/rsi_candidates_r{1,2,2b,3}.json`, written before evaluation), `plot_rsi.py` (three figures). Per-question reports `output/eval_rsi_probe.txt`, `eval_rsi_noiseband.txt`, `rsi_loop.txt` (the ledger) + `rsi_state.json` (the final harness). RSIAgent: arXiv 2609.15364. Every number can be grepped — run it yourself and see.

*This is part 14 of "Fine-Tuning on an 800-Yuan GPU".*
