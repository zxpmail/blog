---
title: "Concatenation Is a Contest, Not a Composition: 14/20 Alone, 0 Together"
published: false
description: "Two soft prompts that each work alone score 0 in all 8 concatenations. Same-domain padding, vector prefixes, a mirror run — the contest can be arranged, not cancelled."
tags: python, machinelearning, pytorch, peft
series: "Fine-Tuning on an 800-Yuan GPU"
---

# Concatenation Is a Contest, Not a Composition: 14/20 Alone, 0 Together

The idea for this post came out of a discussion of two papers. [BaseRSI](https://arxiv.org/abs/2611.24578) "writes back" the abilities of an external harness into the weights; [CSPD](https://arxiv.org/abs/2611.27376) goes the other direction — it distills each RL expert into a soft prompt of 256 vectors, and at inference time you concatenate them. At the time I offered two takes: **format travels by prompt; facts only hold steady in the weights**, and **two prompts that each work on their own don't compose when you concatenate them — "concatenation is colonization."**

By this series' rule — no experiment, no article — I took the Qwen3-0.6B on my desk and ran both claims. Let me be clear about the relationship to the paper first. CSPD's claim is that **independently trained prompts compose well when you simply concatenate them** (RL experts at 7B–35B distilled into prompts, a 4B student, four domains added one at a time with the average score climbing all the way). It also ships a stabilization technique — prefix-robust training. My prior was "reproduce it on 0.6B with two SFT tasks, then check whether that stabilization is the key ingredient." Result: every concatenation scored 0 on my setup — **the opposite direction from the paper**. The stabilization didn't rescue it, and along the way it overturned another conclusion I had drawn that same morning.

## TL;DR

- **Three-way comparison** (20 fresh policy questions): base **0/20** · LoRA **17/20** (format 15/17) · soft prompt **13/20** (format **16/17**) — format is tied (16 vs 15 — a 1-point gap is noise by criterion 6) and citations trail by 4 questions. Of the soft prompt's 7 wrong answers, 4 are "right title, right content, **wrong article number**"; LoRA's 3 wrong answers have zero article-number errors → **format travels by prompt; facts fall short**
- **Naive concatenation**: P|S **0/20**, S|P **0/20** — "How do I keep getting up early?" gets answered with the Employee Handbook's「早起打卡」(early check-in) clause → **concatenation is colonization**
- **Head-on conflict with CSPD**: the paper reports independently trained prompts compose well when simply concatenated, with prefix-robust training merely steadying them (recovery 87%→99.9%). In my setup everything is 0 — and I ran controls on both of my implementation deltas: switching the padding to the paper's same-domain style, still 0; putting the other prompt's vectors in front during training, the trained prompt survives (≈ its solo score) while the other side dies — still not composition. Remaining setting gaps (scale / distillation vs SFT) in Section 7
- **The paper's stabilization**: prefix-robust training for 20 epochs, Pr alone **4/20**, Pr|Sr **0/20** — didn't rescue concatenation (in the paper it steadies concatenations that already compose; it isn't firefighting). That morning I wrote "it has a cost, dropped 9 points"
- **Two control groups overturned that sentence**: of the 9 points, **initialization accounts for 7** (13→6); the remaining 2 (6→4) are inside noise. Pr40 trained to 40 epochs scores **14/20** alone, matching P — **concatenation still 0/20**
- **8 concatenation configs, citation score 0 in every one** (10 zeros counting the same-domain-prefix control pair; the vector-prefix pair is the one ordered exception — the trained prompt keeps its solo score while the other side dies). Three failure modes (colonization / mixing / collapse); prefix-robust training only changed who won
- After concatenation even the exact format 「Title」(Art. N) doesn't survive (format ≤ 1/17) — **surface sometimes stays, article numbers mostly lost, facts all lost**

---

## 1. Setup: in what sense is 256 vectors a "fine-tune"?

Soft prompts (prompt tuning) freeze the entire model and add a row of learnable vectors in front of the input. Qwen3-0.6B has a hidden size of 1024, and I followed CSPD's size: **256 vectors** — **262,144** trainable parameters, 0.044% of the whole model. Compare LoRA r=32 from Part 1: 20.19M parameters and an 80 MB adapter — 77× larger.

Two prompts, two datasets:

| Prompt | Data | Initialization | Training | val_loss |
|---|---|---|---|---|
| **P** (policy QA) | 277 rows (250 train / 27 val) | peft TEXT: "你是星途科技的制度问答助手，请依据《员工手册》回答。" ("You are Xingtu Tech's policy QA assistant; answer according to the Employee Handbook.") | 20 epochs / 23 min | **0.0795** |
| **S** ("snarky coach" style) | 80 rows (72 / 8) | peft TEXT: "你是一个说话很冲、爱吐槽但句句在理的聊天对象。" ("You are a chat partner who talks bluntly, loves to snark, but is right every time.") | 30 epochs / 6 min | 3.3–4.4, non-convergent (style data is high-entropy; normal) |

LLaMA-Factory 0.9.5 has no prefix tuning (`finetuning_type` only offers lora / oft / freeze / full), so I wrote the training loop myself: peft's `PromptTuning` wrapper plus hand-rolled batches. A 60-step smoke test ran the whole chain in 54 seconds.

Evaluation reuses Part 1's 20 fresh policy questions (17 in-policy + 3 out-of-policy refusals), greedy decoding. **Citation score** = the answer contains the correct "Art. N"; **format score** = the answer contains the `「Title」（第N条）` structure, max 17 (the number of in-policy questions).

A note on the initialization column: the naive version uses TEXT init; from Section 4 on it switches to random init — **that distinction is the protagonist of Section 5**.

---

## 2. Claim one: format travels by prompt, facts fall short

| Model | Citation /20 | Format /17 | Error signature |
|---|---|---|---|
| Base | 0 | 0 | — |
| LoRA fix2 (weights route) | **17** | 15 | 3 wrong: annual leave dumps the whole clause without an article number, leave approval over-refuses, public housing answered as housing subsidy — **zero article-number errors**; the mistakes are boundary judgments |
| Soft prompt P (prefix route) | 13 | **16** | 7 wrong: 4 "right title, right content, wrong article number", 1 off-by-one with a fabricated ratio, 2 semantic errors |

Of the soft prompt's 4 article-number errors, 3 reproduce the content verbatim and paste on the wrong number; the other one (card reissue) gets the gist right but distorts the deadline and the procedure. The first three look like this:

```text
爷爷去世有几天假？    → 「丧假」（第14条）直系亲属丧假3天，祖父母、外祖父母1天…   应 11
季度考核拿C会怎么样？ → 「绩效考核」（第27条）每季度一次，S/A/B/C/D五档…         应 29
晚上十点后打车报销？  → 「夜间加班交通」（第2条）22:00后报销，单次上限100元…     应 15

(How many days off for a grandfather's death?
 → "Bereavement Leave" (Art. 14): 3 days for immediate family, 1 day for grandparents…   expected Art. 11)
(What happens if I get a C on the quarterly review?
 → "Performance Review" (Art. 27): once per quarter, five grades S/A/B/C/D…   expected Art. 29)
(Can I expense a taxi after 10 pm?
 → "Night Overtime Transport" (Art. 2): reimbursed after 22:00, 100 yuan cap per trip…   expected Art. 15)
```

The off-by-one one is「五险一金」(social insurance and housing fund, Art. 18, expected 19), where "10% deducted after 1 year of service, 20% after 10 years" is made up; the 2 semantic errors are weekend overtime citing the working-hours clause, and an over-refusal on installing games (close cousins of the two wrong answers in Part 1's 18/20).

So the ledger for claim one: **format 16 vs 15, soft prompt overtakes; citation 13 vs 17, a gap of 4 questions.** Format is "what the answer looks like" — 260K parameters can learn that. Facts are "which article says what" — it learns them half-baked: right title, right content, wrong number pasted on. That's exactly what "remembering the gist" looks like.

One measurement caveat to disclose: LoRA fix2 scored **20/20** on Part 1's llamafactory eval path; this post runs everything through raw transformers + greedy decoding, where it only gets **17/20**. Same model, 3 questions apart — that's sensitivity to the eval path, not a regression. Every comparison in this post stays on the same path; don't compare numbers across articles.

---

## 3. Claim two: naive concatenation is colonization

I concatenated P's and S's 256 vectors end to end into 512, and tested both orders:

| Config | Citation /20 | Format /17 | What it looks like on the spot |
|---|---|---|---|
| P alone | 13 | 16 | — |
| S alone | 0 | 0 | Style learned (human read: '别把办公椅当训练架' — "stop using your office chair as a training rack") |
| **P\|S** | **0** | 0 | Style questions all answered as policy, every clause fabricated |
| **S\|P** | **0** | 0 | Fragments from both sides are present, no facts anywhere |

Under P|S, ask it "怎么坚持早起？" ("How do I keep getting up early?") and it answers:

> 根据《员工手册》「早起打卡」，建议员工每天早上 7:00 前完成当日工作内容并提交给直属主管审批。
>
> *(Per the Employee Handbook's「Early Check-in」clause, employees are advised to complete the day's work before 7:00 each morning and submit it to their direct supervisor for approval.)*

"How about always failing at weight loss?" — "根据《员工手册》「减肥」章节内容……" ("According to the Employee Handbook's「Weight Loss」chapter…"). **The style prompt sits closest to the question and leaves nothing behind; the policy prompt sits 256 vectors away and swallows every question into policy QA anyway.** The clauses are of course fabricated — the handbook has no「早起打卡」.

Reversing the order to S|P doesn't help: '爱吐槽但句句在理：您说的这事儿，按《员工手册》第 10 条，法定节假日回家休息，不是我管的。' ("Snarky but always right: this matter of yours, per Article 10 of the Employee Handbook, going home to rest on public holidays — not my department.") — the style prompt's catchphrase and the policy prompt's "Art. N" appear together, the article number flips around, mostly 18 (7 times), with sporadic 12 and 10; not one is correct.

That's "concatenation is colonization": two prompts that each work on their own don't each mind their own business once concatenated — one swallows the other, and the other's ability vanishes.

**This conflicts head-on with CSPD.** The paper reports that independently trained prompts compose well when concatenated directly — four domains' prompts added one at a time, average score climbing from 50.41 to 67.83, on par with the weight-side multi-teacher distillation scheme MOPD (67.79). The paper also has a stabilization technique — **prefix-robust training**: a prompt will someday be concatenated behind another prompt, so during training you teach it to "still work when something precedes it." But it isn't firefighting: in the paper's Appendix C, recovery is already 87% without it and 99.9% with it, and the average score only gains 2 points. **In the paper, concatenation already works and stabilization is icing; in my setup, concatenation itself is all zeros.** This post can't resolve the conflict — I record it here and list it under open questions in Section 7.

---

## 4. Prefix-robust training didn't rescue concatenation

I reproduced it following the description in CSPD §2.2 (differences in Section 7 — and they're not small):

- **For 50% of training samples**, I padded 128–256 tokens of **raw text from an other-domain question** in front of the soft prompt — no loss on that segment, only so the prompt gets used to "not being at position 0" (the paper pads with the token stream of **same-domain** questions; I switched domains)
- peft's wrapper only inserts virtual tokens at the very front and can't express "the prompt isn't at the start", so I bypassed it and concatenated `[prefix | W | chat]` embeddings by hand to feed the model
- Initialization switched to **xavier random** (std 0.0395) — Section 5 uses this distribution as a control

Training results: **Pr 20 epochs / 35 min / val 0.3112** (naive version 0.0795); Sr 30 epochs / 19 min. 106 seconds per epoch vs 70 for naive — 1.5× slower is expected: longer sequences, a manual embedding path, up-front sampling.

| Config | Citation /20 | Format /17 |
|---|---|---|
| Pr alone | **4** | 17 |
| Pr\|Sr | **0** | 0 |
| Sr\|Pr | **0** | 1 |

![Naive vs. prefix-robust: eight concatenation configs](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_compose.png)

**Not rescued.** And Pr alone dropped from 13 to 4 — the format score is a perfect 17/17, but only 4 citations remain. Count the article numbers on the 15 wrong answers: **Art. 12 ×7, Art. 23 ×4, Art. 21 ×2** — 87% clustered on three numbers, with the title-to-content pairing fabricated —「补卡」(card reissue, Art. 12) "因公外出或忘记缴纳的年度保养费，公司可提供一次性补卡费用" ("for business trips out or forgotten annual maintenance fees, the company offers a one-time card reissue fee"). That's a different disease from naive P's "right content, wrong number" — more like it only remembered the format, not the content.

The failure mode of concatenation changed too. Naive concatenation is colonization; 20-epoch robust concatenation is **collapse** — regressing to base-model noise (Pr40|Sr at 40 epochs goes back to colonization; more in Section 5):

```text
怎么坚持早起？        → "如何坚持早起？"
工作太累怎么放松？    → "关于《员工手册》的更新，我们会在官网第一时间发布。"
入职两年，年假几天？  → "A. 2 years, 15 days."
一周能有几天居家办公？ → "A week or two."
忘带工卡补签在哪弄？  → "… 1. 从头到尾， 2. 从头到尾， … 6. 从头到尾。所以，补签的工卡在 **从头到尾**。"

(How do I keep getting up early?          → "How do I keep getting up early?"   [echoes the question])
(Too tired from work — how do I relax?    → "Regarding Employee Handbook updates, we'll post them on the official site first.")
(Two years in — how many days of annual leave? → "A. 2 years, 15 days.")
(How many days a week can I work from home?   → "A week or two.")
(Forgot my badge — where do I get it re-signed? → "… 1. From start to finish, 2. From start to finish, … 6. From start to finish. So the re-signed badge is at **from start to finish**.")
```

Neither ability survived. At this point my morning conclusion was "the stabilization doesn't rescue concatenation, and it has a cost" — later dismantled by two control groups (next section). Before that, two implementation deltas between me and the paper, each with a control; a third control nails the conclusion down, then a mirror experiment.

---

## 5. Splitting the ledger: 7 of the 9 points are initialization, the other 2 are noise

"Dropped 9 points" had three variables tangled together: initialization (TEXT → random), training budget (is 20 epochs enough), and method (prefix training or not). One control at a time:

| Prompt | Init | Epochs | Single-task /20 | Format /17 | val | Concatenation (both orders) |
|---|---|---|---|---|---|---|
| P | TEXT | 20 | 13 | 16 | 0.080 | 0 / 0 |
| P-xavier | random | 20 | 6 | 17 | 0.222 | 0 / 0 |
| Pr | random + robust | 20 | 4 | 17 | 0.311 | 0 / 0 |
| **Pr40** | random + robust | **40** | **14** | 17 | 0.127 | **0 / 0** |

![Single-task vs. concatenation](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/output/fig_compose_controls.png)

- **13 → 6: initialization accounts for 7 points.** P-xavier only swaps the initialization to random — same position, no prefix padding — and the citation score drops 7. The TEXT init sentence "你是星途科技的制度问答助手" is a real semantic starting point; random vectors have to climb from zero
- **6 → 4: 2 points are within noise** — whether it's the prefix training or under-training can't be separated at this step (Pr needs 40 epochs to match P's 20; the budget gap is itself a product of the prefix training)
- **4 → 14: training budget adds 10 points.** Pr40 at 40 epochs scores **14/20 alone, matching P**, val 0.127; from epoch 33 on, val oscillates between 0.08 and 0.22 while train is already at 0.05–0.14 — more training is just memorizing the training set

Pr40's 6 wrong answers also return to P's signature: article numbers scattered (21×2 / 20 / 29 / 3 / 5), titles all reasonable policy topics, right content, wrong number. Pr's "numbers clustered on 12/23 + fabricated content" signature is **the signature of under-training**, not of robust training.

**"Prefix-robust training has a cost" lived for two and a half hours, then got re-attributed.** The only thing I can pin down is that 7 points come from random init; the remaining 2 are inside noise, and the budget gap (40 vs 20 epochs) is itself a product of prefix training — that part can't be untangled.

**But concatenation is still 0.** 4 prompts × 2 orders = 8 concatenation configs, citation score 0 in all of them. What's more interesting is that the failure mode flipped:

| Config | Policy questions answered as | Style questions answered as | Type |
|---|---|---|---|
| P\|S | clauses (fabricated) | clauses (fabricated) | policy colonizes style |
| S\|P | catchphrase + "Art. 18" | catchphrase + policy fragments | mixing |
| Pr\|Sr | echoes / short English sentences | customer-service boilerplate | collapse |
| Sr\|Pr | "Art. 21" ×4 | policy format | mixing |
| P-xavier\|S | "抱歉，我无法直接访问内容" ("Sorry, I can't directly access the content") | "举个例子说明一下\n</think>" ("Let me give an example\n</think>") | collapse |
| S\|P-xavier | "年假一般在 12 天左右" ("Annual leave is generally around 12 days") | style + wild guesses | mixing |
| **Pr40\|Sr** | **"年假天数，总要付出。两年后，你肯定记不住，发不了，这叫人情操。"** ("Annual leave days — there's always a price. Two years from now you won't remember, you won't get it paid out; that's called human-nature calisthenics.") | style | **style colonizes policy** |
| Sr\|Pr40 | "《员工手册》「假因」条目，王经理确认……" ("Employee Handbook「Leave Reason」entry, confirmed by Manager Wang…") | style | mixing |

Pr40 alone: 14/20. Concatenated with the style prompt, policy questions get answered in the snarky coach's tone and not one citation is right. Naive P|S is policy swallowing style; Pr40|Sr is **style swallowing policy**. But don't credit the change in "who wins" to prefix-robust training alone — from P|S to Pr40|Sr all three variables moved (initialization, prefix padding, epochs), and by the rule I just set in this section, it can't be attributed. What can be said: **all four variants (TEXT/xavier × naive/robust) produce a winner when concatenated; none becomes composition.**

One layer deeper. The concatenated answers aren't a blank: P|S keeps the shell "根据《员工手册》「早起打卡」" ("Per the Employee Handbook's「Early Check-in」"), Sr|Pr40 keeps "根据《员工手册》「工作时间」" ("Per the Employee Handbook's「Working Hours」"). But across the 8 concatenation configs the format score maxes out at 1/17 — **the article number in 「Title」(Art. N) is almost entirely lost**; citation score 0 everywhere — **facts all lost**. What a soft prompt learns splits into three layers by "how close to the facts": **surface** (what the answer looks like), **article numbers** (which article), **facts** (which article says what). After concatenation, surface sometimes stays, article numbers mostly go, facts go entirely. The closer to the facts, the more fragile the layer.

---

## 6. Checklist v4 (continuing Part 9's v3)

1. **Keep single-task scores and composition scores in separate ledgers.** Single-task went 4→14, more than triple; the 8 composition numbers didn't move. Pr-sv, which saw Sr in front during training, merely returns to its solo score (5→5, 4→6 at 40 epochs) while paying a tax on the solo side (14→4 at same budget) — training can arrange who wins, it cannot arrange composition. Looking only at single-task you'd conclude "train it enough and it'll compose" — test the concatenation once and you know it won't
2. **Split the ledger before you write, not after.** "Prefix-robust training has a cost" was a coarse conclusion with three variables tangled — initialization, budget, method — and it fell apart as soon as the controls ran. Same when reproducing a conflict with a paper: use your own controls to rule out each implementation delta first (same-domain padding → still 0), and what's left are the real candidates. Causal claims that skip the ledger don't survive the next experiment
3. **Control groups must match the initialization distribution.** peft's built-in RANDOM init is N(0,1), 25× off from xavier's std 0.04 — use it as the control and you've run a different experiment. A control group changes exactly one variable
4. **A broken rubric is more dangerous than no rubric.** Two rubrics on the style side: a marker-word rubric scored learned style 0/5, a structural rubric scored every config (including the policy prompt) 5/5 — both "have scores", neither counts. Calibrate a rubric on samples with known answers before applying it to unknown ones
5. **Read the answers for failure modes; don't just look at the score.** Same 0/20: colonization, mixing and collapse are three different diseases — same score, different prescriptions. The score tells you that you lost; the answers tell you how
6. **When the same seed doesn't reproduce bit-for-bit, treat a few points as noise.** GPU kernel nondeterminism makes same-seed reruns produce different loss and flips S|P citation 1→0; the 8 zeros are unaffected, but 14 vs 13 can only be called "matching"

---

## 7. Honest limits

- **Single run, no seed repetition.** Same-seed reruns aren't bit-for-bit reproducible (training loss differs across two runs; S|P citation 1→0); **the 8 zeros are unaffected; 14 vs 13 is not an "overtake"**
- **The gaps with CSPD are bigger than "details," and this post's conclusion conflicts head-on with the paper.** The paper (§2.2, Appendix A/C) prefixes the token stream of **same-domain** questions on ~50% of samples with the loss masked; my implementation prefixes **raw text from another domain** (ruled out by control: the same-domain-padded Pr-sd still concatenates to 0/0; trained 20 epochs only) — and Pr never saw "a soft-prompt vector in front" during training but does at concatenation time (ruled out as an explanation of the conflict by control: with Sr's vectors padded in front during training, Pr-sv survives at its solo score in the seen order while the style side dies, and the reverse order still collapses — this explains "who gets eaten," not "why there is no composition"; its solo score drops 14→4 vs same-budget Pr40, single run, no seed repetition). In the paper's ablation, prefix-robust training lifts recovery from 87% to 99.9% — it steadies concatenations that already compose; it does not resurrect a 0. The paper's concatenation already composes (7B–35B RL experts, 4B student, 200 Muon steps); this post is 0.6B, two SFT tasks, a hand-written training loop. **"Concatenation is a contest" is this post's conclusion under this post's setup; the conflict with the paper remains unexplained** — remaining candidates: scale, distillation vs SFT, training loop (this post cannot separate the three)
- **No usable automatic rubric on the style side.** "S / Sr learned the style" is a judgment from reading 5 answers by hand ('早起是坚持，不是你懒惰……坚持就是硬撑着' — "getting up early is about persistence, not laziness… persistence is just gritting it out"), not a score
- **0.6B, 256 vectors, 277 / 80 rows, a single lr, a single prompt length** — no extrapolation to large models, long prompts, or many tasks; CSPD's positive result is under its own setup, this post's negative result under this post's; neither side has cross-setup evidence
- **LoRA's 17/20 is the raw transformers path**, llamafactory path is 20/20; every number in this post is on the same path, don't compare across articles
- **The 8 all-zero citation scores** were judged by "Art. N in the answer"; the concatenated answers include echoes and short English sentences, so 0 is unambiguous
- **Training time:** naive P 23 min, S 6 min, Pr 35 min, Sr 19 min, P-xavier 21 min, Pr40 89 min, on a single 3070 Laptop GPU, ~7.9 GB VRAM (fp32 logits account for most of it)

---

## Wrapping up

For anyone hoping to compose abilities by "concatenating prompts," this post's practical advice is one sentence: **test the concatenation first, then the single task.** Single-task scores have no predictive power for concatenation scores — a 14/20 prompt and a 4/20 prompt both concatenate to 0.

Two soft prompts concatenated aren't 1+1; it's who eats whom. And after eating the other, it can't even keep its own facts. Format, article numbers, facts — three layers, and the closer to the facts, the less a layer survives concatenation. (CSPD reports the opposite under its setup — this conflict remains unresolved; both implementation deltas I could move got controls, and what's left is in the honest limits.) If you really want abilities to "compose," you most likely have to go back to the weights side — and that's a different ledger.

**Reproducibility.** Scripts: `scripts/train_softprompt.py` (naive; `init=xavier` for the control), `scripts/train_softprompt_robust.py` (prefix-robust), `scripts/test_softprompt.py` (three-way comparison), `scripts/compose_eval.py` / `compose_eval2.py` / `eval_prompts.py` (concatenation eval, same grading path), `scripts/plot_compose.py` / `plot_controls.py` (figures). Per-question reports: `output/eval_softprompt.txt`, `compose_eval.txt`, `compose_eval2.txt`, `eval_controls_{a,b}.txt`. Every number can be grepped out of `tmp/train_softprompt_*.log` — run it once and you'll know whether it's right. All of it lives in this series' GitHub directory `8gb-lora-lab/`.

*This is part 10 of "Fine-Tuning on an 800-Yuan GPU".*
