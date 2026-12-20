---
title: "The Handbook Buys 4/20, Three Examples Buy 14/20: Knowledge Enters the Context as Demonstrations"
published: false
description: "A 5,890-byte employee handbook pasted verbatim into the system prompt scores 4/20 on policy questions (0/17 on citation format). The same handbook plus 3 QA examples scores 14/20 and 13/17 — level with a soft prompt trained 20–40 epochs. Demonstrations, not documents, are the currency. And where concatenated soft prompts get a death sentence, concatenated rule lists get exile — in one direction."
tags: python, machinelearning, llm, promptengineering
series: "Fine-Tuning on an 800-Yuan GPU"
---

# The Handbook Buys 4/20, Three Examples Buy 14/20: Knowledge Enters the Context as Demonstrations

Paste a 5,890-byte employee handbook into the system prompt, verbatim, and the model scores **4/20** on policy questions — with the citation format at **0/17** under three different phrasings of the instruction. Add **3 worked QA examples** to the very same handbook and it jumps to **14/20 and 13/17** — the same league as a soft prompt trained for 20–40 epochs (13–14/20). Conclusion first: **when knowledge enters the context, the currency is demonstrations, not documents.** And once both abilities exist, what happens when you paste them together? On the weights side, 8 configs all score 0 — **a death sentence**. On the text side, when policy is the loser it keeps 5/20 — **that one direction gets exile**; the direction where style is the loser dies just as dead.

(Part 10 concatenated two soft prompts: 8 configs, all 0. Part 11 added two LoRAs: 0.9+0.9>1. Both parts ended on the same half-sentence: "composition isn't in the weights; it happens in the system." This part puts that half-sentence into the grader — and the measured version comes with two extra boundaries.)

## TL;DR

- **Knowledge enters the context through examples, not documents**: handbook + instructions 3–4/20, format instruction written three ways 0/17; add **3 QA examples → 14/20, 13/17**, level with the training side (soft prompt P 13/20, Pr40 14/20)
- **Training and few-shot are the same currency**: the control soft prompt ate the same 277-row SFT set (20–40 epochs); few-shot pastes 3 examples into the input — 13–14 vs 14, same league
- **Instructions teach behavior, not knowledge**: 5 short style rules → the persona shows up **5/5** (no training, readable, diffable); "the format must be X" written three times **0/17**, 3 examples **13/17**
- **Concatenation: both directions die on the weights side; one direction is commuted to exile on the text side.** Two abilities that score 13–14 alone → 8 concatenated configs, citation **stuck at 0**. With the v4 rule lists both abilities are real (14 and 5/5); concatenated, **colonization runs both ways and the one pasted last wins** (P|S: policy 14→5, style alive; S|P: policy 12 alive, every style probe answered as handbook citations — the follow-up widened this to 10 probes × 3 splicings, **0/30 by hand**) — **the policy loser keeps 5 points; the style loser keeps nothing**
- **The sentencing difference is measured; the "separator" explanation is now ruled out**: "a norm=1 quota in weight space" is Part 11's cause of death for *addition*; it doesn't apply to these 8 *concatenation* configs. The follow-up removed the `---` separator and nothing moved (5→6 / 12→12); explicit XML tags plus a routing header lifted P|S policy 5→**9** (≈2 standard errors, a lead not a verdict) and changed nothing for S|P. Why the vector-space loser can't keep even a few points is still unexplained
- Limits: single greedy run, n=20 (binomial SE 1.3–2 questions), a few points is noise; both style rubrics failed, answers read by hand; 0.6B scale; Linger is only the motivation — second-hand claims, not installed, not run

---

## 1. The sentence Part 11 left open, taken to the grader

Part 10 concatenated two soft prompts: 8 configs, citation all 0. Part 11 added two LoRAs: 0.9+0.9 measured at 1/20. Both parts closed on the same line: **"composition" isn't in the weights; it happens in the system.**

I wrote that as an assertion, not as an experiment. What is "the system"? There happens to be a ready-made target: the open-source project [simplexai-labs/linger](https://github.com/simplexai-labs/linger). The core claim of its README — a 125B model on a 12GB GPU, and what it learns never enters the weights: every night "Dreaming" rewrites the day's lessons into **a short list of rules** (the decision rules of its proactive assistant), with the explicit line "No retraining: what it learned stays a short list of rules". **Adaptation happens in the rule list, not in the gradients.**

That's its claim, not my measurement — I didn't install it (the 2-bit weight file alone is 39GB, and it wants a 12GB GPU plus 64GB of RAM). What I measured is the mechanism question behind it, with my own grader:

**Same 0.6B base, same 20-question citation grading (the logic runs from Part 2's `test_chat.py` through Parts 10 and 11; this part imports `compose_eval2` directly), same generation parameters (greedy, 150 tokens, repetition_penalty 1.05). The only independent variable: where the ability comes in —**

| Injection | Carrier | What it looks like |
|---|---|---|
| **Soft prompt** (control) | 256×1024 trainable vectors, prepended to the dialogue via `inputs_embeds` | P / Pr40 trained 20/40 epochs, 13 / 14 alone |
| **Rule list** (experimental) | Plain text, system message | Policy rules = format rule + full handbook; style rules = 5 short rules |
| **base** (blank control) | Nothing | How the bare model does |

The grading is still those two lines, untouched:

```python
ok = (f"第{no}条" in ans) and ("未找到" not in ans)   # out-of-scope questions: ans contains "not found"
fmt = bool(re.search(r"「[^」]+」（第\d+条）", ans))      # citation format
```

(第N条 = "Article N"; 「…」 marks the quoted clause.)

With that, the only difference in the comparison is "does the ability travel through weights or through text" — Part 10 and 11's death sentences and this part's "death vs exile" comparison are read off the same ruler.

## 2. What the rule lists look like

**Policy rules**: one behavioral rule ("give the conclusion first, then quote the source; the format must be「quoted excerpt」(Article N); answer「not found」for what the handbook doesn't cover") + the full handbook. The handbook is `data/company_policy.md`, 5,890 bytes, 33 articles.

**Style rules**: 80 style SFT samples distilled by hand into 5 short rules (210 characters) — "You are Coach Wang, a fitness coach who talks sharp but genuinely wants to help; short spoken sentences, no chicken soup, no markdown, no long lists; open with one jab at the other person's excuse, then 1–2 concrete actions they can do right away…" **This step is hand-playing Dreaming**: read a pile of interactions, rewrite them as a short list of rules.

**The base control gave a first warning**: bare model 0/20, format 0/17; on the style probes it answers with long `###` markdown lists (structure rubric 0/5). An old score to settle while I'm here: the marker-word rubric gives the base model 4/5 — words like 嘛 / 就这 / 干脆 (a sentence-final particle / "that's all?" / "might as well") turn up in the bare model too. **Both style rubrics keep failing in this part; every style verdict comes from reading the answers by hand**, consistent with Part 10.

## 3. The handbook pasted right there, and it can't use it — three rewrites, no rescue

Round one (v1) exposed a design flaw of my own, so, self-report first:

**Pit 1: the refusal rule colonized the whole conversation.** I wrote "questions the handbook doesn't cover must be answered「not found」" without limiting the domain — so all 5 style probes got "not found"; the policy rule list swallowed the style space. Fix: limit refusals to "company policy questions" (v2).

**Pit 2: the format was given as a meta-template.** I wrote "the format must be「source excerpt」(Article N)", and the model learned it literally, as the variant "原文片段：第3条（迟到早退）" ("source excerpt: Article 3 (late arrival)") — the grading regex matches none of it. Fix: give a real example sentence (v3). (This defect shows up in the configs where the style list was concatenated; with the policy list alone, it doesn't even try the format.)

Then the real bad news — **three rewrites, citation unmoved**:

| Round | What changed | Citation | Format |
|---|---|---|---|
| v1 | baseline | 3/20 | 0/17 |
| v2 | refusal limited to the company domain | 4/20 | 0/17 |
| v3 | real example sentence for the format | 4/20 | **0/17** |

The 5,890-byte handbook is sitting right there in the system message, and it answers "not found" to nearly all 17 policy questions — v2 and v3 each hit exactly one, without the citation format. Of the 3–4 points in that table, 3 are gifts: three questions the handbook doesn't cover, where "not found" counts as correct. Counting only the 17 policy questions, the three rounds are **0, 1, 1**. The most telling case is v3's marriage-leave question: the content is right — "婚假为13天（含法定婚假3天及公司福利假10天），须在领取结婚证后1年内一次性使用" ("marriage leave is 13 days, 3 statutory plus 10 company; take it in one go within 1 year of the certificate") — but there's no citation. **The knowledge was read; what "a hit looks like" was not learned.** (The defect "finds the clause, then appends 'not found'" exists too, but only in the configs with the style list concatenated.) Format is worse: **"must be X" written three times, three ways, 0/17** — the soft-prompt control is 16–17/17.

At this point I nearly wrote the conclusion: *"what the weights buy is retrieval and format; the context can't buy them."* Parts 10 and 11 had just killed the weights side; the third road looked dead too —

## 4. One control overturned it: 3 examples

The cheapest control: append **3 worked QA examples** to the rule list — the three questions taken from SFT rows for handbook Articles 1/7/4 ("What time does work start each day?", "Does sick leave dock pay?", "Does a day of no-show count as absenteeism?"), with the answers rewritten in the "quote the source excerpt" form the rule list asks for (the SFT rows quote the article *title*). **None of the three articles is in the evaluation's expected set** (the eval expects Articles 2, 5, 6, 9, …), so there's no answer leakage. Nothing else changed.

Result:

| Config | Citation | Format |
|---|---|---|
| v3: document + instructions | 4/20 | 0/17 |
| **v4: +3 examples** | **14/20** | **13/17** |
| Control: soft prompt P (20 epochs) | 13/20 | 16/17 |
| Control: soft prompt Pr40 (40 epochs) | 14/20 | 17/17 |

![Rule-list experiment: the ladder and the concatenation](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_rules.png)

**The same handbook: 4/20 in instruction form, 14/20 in example form — a 10-point gap, and the switch is 3 examples.** (Counting only the 17 policy questions it's 1 → 11; the 10-point gap is unchanged.) Same for format: instructed three times, 0/17; given examples, 13/17 (left of the figure).

This control redraws the "training vs context" boundary. SFT isn't a different magic — **training burns a few hundred examples into parameters (the control soft prompt ate the same 277-row set), few-shot pastes 3 examples into the input** — two storage forms of one currency, with results in the same league (13–14 vs 14). Instructions ("do it this way") are a different currency: they work on **behavior** — 5 style rules scoring 5/5 is the proof — and don't work on **knowledge**, because knowledge requires an exact hit; an instruction can't show what a hit looks like, an example can.

**The wrong answers get listed too (14 isn't full marks; all 6 misses are in the report)**: the late-arrival question expects Article 2, cited Article 3; the annual-leave question quoted Article 6's text but numbered it Article 10, and answered 10 days (should be 5); the resignation question expects Article 28, cited Article 8 (text right, number wrong); remote work expects Article 32 but grabbed Article 1's "two-day weekends" and answered two days; housing fund and installing games got "not found" — **retrieval is "searching for what the examples look like", not understanding**. 14/20 vs the soft prompt's 13/20 is a 1-point gap, inside single-run noise; don't read anything into who is higher.

## 5. Concatenation: a death sentence on the weights side, exile in one direction on the text side

Only with knowledge and behavior both in hand (14/20 + 5/5) is it fair to run the same concatenation experiment as Parts 10 and 11 — **two real abilities; what happens when you paste them together** (the table shows policy citation; style is noted in parentheses, by human read):

| | Alone | P\|S (policy first) | S\|P (style first) |
|---|---|---|---|
| **Weights side** (soft prompts) | 13–14/20 | **0/20** | **0/20** |
| **Text side** (v4 rule lists) | 14/20 | **5/20** (style alive, 5/5) | **12/20** (style 0/5, all answered as handbook citations) |

Three findings:

**1. The direction is identical: the one pasted last wins.** Text side, P|S (style last) → policy 14→5, style lively; S|P (policy last) → all 5 style probes answered as "根据《员工手册》「…」（第4条）" ("Per the Employee Handbook「…」(Article 4)"), policy alive at 12. One colonization each; order decides who gets knifed. Part 10's line — "concatenation is a contest, not a composition" — **holds verbatim in text space**, right down to "who wins is still decided by position".

**2. The sentencing differs in one direction only.** When policy is the loser: weights side 0/20 (Part 10's 8 concatenation configs — a new initialization, more epochs, the paper's prefix-robust training, none of it helps), text side **still breathing** (5/20). When style is the loser: neither side keeps anything — on the text side, S|P's 5 style probes read as **0/5** by hand (rubric v1 reports 2/5; that's the false positive of "调整" ("adjust") containing the marker character "整", and per this series' standing rule it isn't trusted); a follow-up run after this post was drafted widened the probes to 10 and tried three splicings — **0/30 by hand** (see the follow-up below). So "death commuted to exile" rests on one cell: P|S.

Here I have to stop a convenient explanation. I nearly wrote "the quota in weight space is norm=1; if you can't make it up, you die; text space has no such quota" — **wrong**: the norm quota is Part 11's cause of death for *addition*; these 8 configs are all *concatenation*, and two soft-prompt vector blocks share no normalization constraint either — exactly like two blocks of text, they only compete for attention. Then why can't the loser in vector space keep even 5 points? I guessed "text has separators and semantic boundaries, so the loser can still be 'read'; 512 contiguous vectors have no boundaries" — **that was a guess when this was drafted. It has since been tested:**

**Follow-up: does the boundary carry any weight?** Same v4 policy list + same style list, three splicings, both orders; style probes widened from 5 to 10 (5 new everyday questions); all 60 style answers read by hand:

| Splicing | P\|S policy | S\|P policy | S\|P style (by hand) |
|---|---|---|---|
| Baseline `\n\n---\n\n` (the post's numbers) | 5/20 | 12/20 | 0/10 |
| `---` removed, plain newline | 6/20 | 12/20 | 0/10 |
| XML tags + routing header | **9/20** | 12/20 | 0/10 |

Three readings: ① **The separator carries nothing** — removing it flips one question (bereavement leave), inside noise; "text has a separator, so the loser can be read" is out. ② **An explicit boundary buys P|S 4 points** — XML + routing takes the policy loser from 5 to 9 (newly hitting maternity leave, leave sign-off, bereavement leave, and one refusal); at n=20 the binomial SE around p≈0.3 is about 2 questions, so **this is 2 SE — a lead, not a verdict**; 9 is also still below S|P's 12. ③ **It changes nothing for S|P** — policy stays 12 (the same 8 misses under all three splicings), style stays 0/10; rubric v1 still reports 2/5, 3/5, 1/5 across the three variants, all false positives: "调整" containing "整", 「拉倒」 ("drop it") written in as a quotation, and the 7 catchphrases recited as a list. P|S's style survives all three splicings (10/10 by hand). **Whether the loser can be read: an explicit boundary helps the policy-side loser, not the style-side one** — but why the vector-side loser keeps nothing at all is still unexplained. All that's established is the sentencing difference itself: **the contest never leaves; one direction got commuted from death to exile.**

**3. The first three rounds' "not a total wipeout" doesn't count.** v1–v3 concatenations wobble between 0 and 6 citation points (v2 S|P once got 6/20), which looks like "text-side concatenation is fine" — **an illusion: the policy base was only 4/20 (1/17 on policy questions alone), already half dead; you can't break an ability that doesn't exist.** Once both sides had real scores in v4, colonization arrived on schedule. So v4 is the only valid control; the earlier rounds were only good for finding the apparatus's bugs (both pits were found that way).

A small specimen of colonization on the side: in v4 S|P, all 5 style probes are answered "根据《员工手册》「无故缺勤超过2小时的按旷工1天处理」（第4条）……" ("Per the Employee Handbook「an unexcused absence of more than 2 hours counts as one day of absenteeism」(Article 4)…") — **the examples colonize too**; the pattern of the 3 examples (Article 4 above all, the most-used) seeps where it shouldn't. List the catchphrases in the rules and it recites the list ("废、整、哥们、得了、听我的、要我说、拉倒！" — "trash, fix it, bro, enough, listen to me, if you ask me, drop it!"). In the follow-up this recitation (4+ catchphrases joined only by punctuation, never worked into a sentence) shows up **10 times across the 6 configs** — 6 on style probes, 4 on policy questions — including the style-winner side; in S|P's style answers it is the only place any catchphrase appears outside a quotation. **The vocabulary was read; how to speak was not learned** — the same disease as Section 3's "the knowledge was read; what a hit looks like was not". **Form can be taught; the ear for language can't.**

## 6. Honest limits

1. **Single greedy run, n=20**: a few points is noise — and because the eval is deterministic (greedy; the same input re-run is identical character for character), the noise isn't run-to-run jitter but the sampling error of 20 questions: the binomial SE is about 1.3 questions at p=0.9, about 2 at p=0.3 (±18 points on the 5-probe style side). No 1–2 point difference in this post counts, only the 4 vs 14 gap; the follow-up's +4 is 2 SE, a lead
2. **Both style rubrics keep failing** (the base model hits 4/5; reciting a list also gets 5/5); every style conclusion comes from reading answers by hand; full answers are in the report
3. **0.6B's context-retrieval ability is one of the ceilings**: more examples, longer documents, a 125B model, RAG — none tested. "How many examples are enough" is another post's question
4. **The examples share a source with the SFT set** (the three questions come from rows of those 277 covering Articles 1/7/4; the answers are rewritten as "quoted source excerpt"); what's measured is "in what form knowledge enters the context", not "where the knowledge itself comes from"
5. **Linger is a second-hand claim**: none of the README's numbers (125B/12GB, LoCoMo 95%, Dreaming) were reproduced — it's cited as motivation only; every verdict comes from my own `output/eval_rules.txt`
6. **"Exile" has evidence in one direction only** (policy as the loser: 5/20); at drafting time the style side was 5 probes read by hand, and the follow-up widened it to 10 probes × 3 splicings (0/30) without changing the direction. But the explicit boundary's +4 on the policy side is one run, n=20, and only one XML phrasing was tried — "a boundary helps the policy loser, not the style loser" is a lead, not a verdict; why the vector-side loser keeps nothing at all is still unexplained

## Wrapping up

Across the three parts, the complete verdict on "composition": **concatenation gets a death sentence (Part 10), addition gets a quota (Part 11), the system side gets exile in one direction (this part) — there is no free seat.** And for knowledge to sit down at any of these tables, it pays the same currency:

**"Composition" lives neither in the weights nor in the document — it is either burned into the weights or pasted in as examples. Instructions govern behavior, not hits; the contest never leaves, it only changes courts.**

**Reproducibility.** Scripts: `scripts/eval_rules.py` (14 configs), `eval_rules_boundary.py` (the boundary follow-up, 6 configs), `plot_rules.py` (figure); rule lists `data/rules_style.md` (5 rules) and `data/company_policy.md` + the format rule. Per-question reports `output/eval_rules.txt` (every answer for all 14 configs) and `output/eval_rules_boundary.txt` (6 configs × 30 answers); figure `output/fig_rules.png`. Soft-prompt control numbers come from `output/compose_eval2.txt` and `eval_controls_b.txt`. Every number can be grepped — run it yourself and see.

*This is part 12 of "Fine-Tuning on an 800-Yuan GPU".*
