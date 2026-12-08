---
title: "I Built a Training Ground for MoE: Routing Collapse, the Balance Tax, and Feedback"
published: false
description: "A toy MoE lab in minutes on a CPU: collapse is real (2.7 of 8 experts starve), the balance tax is near zero at toy scale, and identical experts never specialize on their own."
tags: python, machinelearning, pytorch, cuda
series: "Fine-Tuning on an 800-Yuan GPU"
---

# I Built a Training Ground for MoE: Routing Collapse, the Balance Tax, and Feedback

> The first six parts of this series were all about *running* models: bandwidth, kernels, quantization, offloading. This part switches to *training*.
>
> You don't need a thousand-GPU cluster. A toy experiment that runs for a few minutes on a CPU can turn the three hardest things to explain about MoE training — collapse, the balance tax, and feedback (experts and the router shape each other during training: routing decides who gets gradients, and the quality of the experts feeds back into routing) — into curves.

## TL;DR

- The playground: 4-domain synthetic classification + 8 experts with top-2 routing, minutes on a CPU, reproducible script
- **Collapse is real**: without a balance loss, an average of **2.7 of 8 experts "starve"** (token share < 1%)
- **The "tax" of balance is essentially zero at toy scale**: adding an aux loss takes dead experts from 2.7 → 0.3, and accuracy actually goes *up* by 0.1 percentage points
- **Four training routes** (equal 1200 steps, not equal parameter counts — dense ≈ 1.2K params, MoE ≈ 10K): dense **0.977** / joint from scratch **0.981** / **upcycle + joint 0.982** / frozen experts, router-only **0.926**
- **Copies don't specialize on their own**: 8 identical experts + frozen uniform routing, and after 600 steps the inter-expert distance is still **0.0000** (8 identical sets of parameters)
- One accidental finding: with top-1 routing, the router gets no gradient from cross-entropy, so the balance loss may be "visible but untouchable"

## 1. The playground: an MoE you can reproduce in an afternoon

The design is deliberately minimal:

- **Data**: 4 "domains" (different Gaussian clusters), each with a randomly initialized two-layer teacher network; the task is binary classification
- **Model**: 8 experts (each a small 16→32→2 MLP; in E2 the experts are widened to 16→64→2 so each can hold a full copy of the dense FFN), top-2 routing per token, router is a 16→8 linear layer
- **Training**: Adam, batch 256, 1000 steps on CPU takes about 8 seconds

The experiments:

- **E1**: no balance loss vs. with (top-2, 3 seeds)
- **E2**: four routes on the same 1200-step total budget — dense baseline / joint training from scratch / **upcycling (copy the trained dense FFN wholesale into the 8 experts, then train jointly)** / freeze the experts and train only the router
- **E3**: 8 identical copied experts, trainable router vs. frozen uniform router, to see whether they specialize

The code and raw outputs are in the repo (see the end of the post). Every number below can be traced back.

## 2. E1: collapse is real, the balance tax is near zero

Final token shares after training with top-2 routing and no balance constraint, 3 seeds:

```
No balance:  [0.15, 0.00, 0.09, 0.11, 0.08, 0.25, 0.17, 0.14]   dead experts 2.7   entropy 0.465
With aux:    [0.09, 0.07, 0.21, 0.07, 0.14, 0.14, 0.19, 0.09]   dead experts 0.3   entropy 0.591
```

(The three columns are not on the same footing — don't compute one from another. The share vector is the **mean** over 3 seeds; "dead experts: N" is counted per seed and then averaged — different seeds kill different experts, which is why the mean vector only shows one 0.00; "entropy" is the per-seed normalized routing entropy, then averaged. Entropy is concave, so the entropy of the mean vector is 0.90 — far higher than the per-seed mean of 0.465.)

**Under bare training, an average of 2.7 experts never receive a single token.** That's expert collapse caught in the act: once routing favors a few experts, the rest receive no gradient, never improve, and the loop feeds itself. And it isn't a one-off — all three seeds show 2–3 dead experts.

![Final token shares without vs. with balance loss (mean of 3 seeds)](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/tmp/moe_lab/fig1_collapse.png)

Adding a balance loss (Switch Transformer-style aux, coefficient 0.01) takes dead experts from 2.7 → 0.3 and routing entropy from 0.465 → 0.591 (1.0 = perfectly uniform).

![Routing entropy: slides down without balance, holds with it](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/tmp/moe_lab/fig3_entropy.png)

**The expected "balance tax" never showed up**: accuracy went 0.975 → 0.976, within noise, even slightly better. At least at toy scale, balance is free — on real models aux usually costs a little quality, but here it's unmeasurable. **The benefit of balance (not wasting expert capacity) outweighs its cost.**

## 3. E2: four routes, different answers at the finish line and along the curve

Same 1200-step total budget (numbers are means over 3 seeds):

| Route | Recipe | Final accuracy |
|---|---|---|
| Dense baseline | single 16→64→2 network, 1200 steps | 0.977 |
| Joint from scratch | 8 randomly initialized experts, 1200 steps | 0.981 |
| **Upcycle + joint** | dense 600 steps → **copy wholesale into 8 experts** → 600 more joint steps | **0.982** |
| Frozen experts, router only | dense 600 steps → split hidden layer into 8 frozen groups → train only the router for 600 steps | **0.926** (own ceiling 0.956) |

![Test accuracy of the four routes (seed 0, fork at step 600)](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/tmp/moe_lab/fig2_routes.png)

**Three things you can read off this:**

1. **Upcycling wins by a hair, and the margin is thin**: 0.982 vs. 0.981 from scratch — at toy scale, "feedback" doesn't deliver an explosive advantage. The upcycling gain reported in papers on real LLMs (beats continued dense training at equal compute) shows up here as: **a tie at the finish line, but a much higher starting point.**

2. **The ceiling of frozen experts is clearly visible**: starting from the same dense model, "split into frozen groups, train only the router" gets 0.926 — 5 points below the dense baseline, and it's already close to its own theoretical ceiling (use all 8 groups = 0.956). **When experts don't train, the router can only pick from what's already there; it can't pick out new capability.**

3. **Routing becomes "confident" on its own (and more concentrated)**: final routing entropy — 0.523 joint from scratch, 0.399 upcycle, 0.167 frozen router. The frozen route's shares `[0, 0, 0.25, 0, 0.49, 0.02, 0, 0.24]` use barely 3 groups: **when experts can't move, routing can only converge to the best of a bad lot.**

## 4. E3: copies don't specialize on their own

Copy the dense FFN **wholesale** into 8 experts (8 identical sets of parameters), train jointly for 600 steps:

- **Trainable router**: max relative L2 distance between experts rises to **0.33** — the experts really did specialize; accuracy 0.979
- **Frozen uniform router** (router locked, all experts averaged with equal weight): inter-expert distance **0.0000**, still 8 identical sets of parameters after 600 steps; accuracy 0.977

![Expert specialization: trainable-router distance rises to 0.33, frozen uniform stays at 0](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/tmp/moe_lab/fig4_symmetry.png)

**Copies won't specialize by themselves — specialization needs two things: an "asymmetric seed" from routing, and gradients snowballing on that asymmetry.** Without a trainable router (or if routing happens to be perfectly uniform), 8 experts are 8 identical sets of parameters doing one job, and you paid for MoE capacity for nothing.

This also explains why "slice a dense model into 8 pieces and call them experts" doesn't work: the sliced copies never got differentiated training, and none of them is a "complete function"; the copied copies are all identical — **the former lack capability, the latter lack division of labor.**

## 5. An accidental finding: the balance loss may be "visible but untouchable"

While experimenting I tried top-1 routing once and found something odd: with or without the balance loss, the training trajectory was **identical to the last digit**. Digging in revealed a detail worth writing down:

- We use "re-normalized gating" (the selected expert's weight is normalized to 1) — **under top-1, cross-entropy gives the router no gradient at all** (the weight is constantly 1, and "who got selected" isn't differentiable)
- So the router's only training signal comes from the balance loss, and a coefficient of 0.01 didn't flip a single routing decision within 800 steps

**Lesson: judge a balance loss by "did the actual routing distribution change", not by "did the loss curve go down".** Top-k selection is discrete; when the coefficient isn't large enough, the probabilities move, the decisions don't, the data flow to experts doesn't change — tuition paid for nothing.

## 6. Mapping these back to real models

| Toy experiment | Real-world counterpart |
|---|---|
| Collapse, and aux is free | Switch Transformer: training stabilizes after adding aux (small cost) |
| Upcycle starts high, doesn't lose at the end | ST-MoE's sparse upcycling paper: beats continued dense training at equal compute |
| Frozen-router ceiling 0.926 | MoEfication-style "post-hoc conversion": cheap, but a worse quality–speed frontier |
| Identical experts don't specialize | Why "cloned experts" must be paired with a trainable router and perturbation |
| The balance loss's discrete blind spot | DeepSeek and others switched to a "routing bias" for auxiliary-loss-free balance, bypassing this dynamic |

## 7. Honest limits

- Toy scale: 4 domains, 8 experts, on the order of 5K to 10K parameters (E1 experts 16→32→2 ≈ 5K, E2 experts 16→64→2 ≈ 10K); the task saturates at 0.97–0.98, so **the marginal benefit of capacity is hidden by the ceiling** — on real LLMs the upcycling advantage should be amplified
- Upcycling's narrow win (0.982 vs. 0.981) is within 3-seed noise; **I'm not claiming it wins significantly**. The genuinely verifiable differences are "the two-stage frozen scheme drops 5 points" and "copies don't specialize"
- "Zero balance tax" is a toy conclusion: when the task is simple, balance is nearly free; how to choose the coefficient against task difficulty needs real-scale data

---

Six parts on "running", this one on "training". With that the series has come full circle: **teach it, clean the data, get it running, push the kernels to the ceiling, move the fewest bytes, what to do when it doesn't fit — and finally, how it got trained into what it is.**

Experiment script and raw data: `scripts/moe_toy_lab.py`, `tmp/moe_lab/results.json`, and the four figures above. Seeds, coefficients, and the task are all in the code; run it once and you'll know whether the numbers check out.

---

*This is part 7 of "Fine-Tuning on an 800-Yuan GPU".* All scripts, raw outputs, and figures for the series live in the `8gb-lora-lab/` directory of the series' GitHub repo.
