---
title: "Fitting 26B Into 8GB: A 64GB-RAM Simulation"
published: false
description: "A 26B MoE at ~2-bit is 7.26GB. Put the experts in 64GB of RAM and the capacity wall disappears, replaced by a PCIe wall. Measured: 5.3 to 107 tok/s."
tags: python, cuda, machinelearning, performance
series: "Fine-Tuning on an 800-Yuan GPU"
---

# Fitting 26B Into 8GB: A 64GB-RAM Simulation

The first five posts measured the bandwidth of every storage tier: VRAM at 448 GB/s (spec value; 430~433 measured on pure reads, and the 475 tok/s below is computed from the measured number), RAM at ~50, PCIe measured (revealed in this post), SSD at 5~7 (NVMe spec; this machine has a SATA QLC drive that only does 0.21~0.49 GB/s, see part 3).

This post stitches them into one complete experiment: **can a 26B MoE model actually run on a machine with 8GB of VRAM? And how fast?**

## TL;DR

- 26B squeezed to ~2-bit = 7.26GB (same tier as Atomic's IQ2_M at 8.67GB), split into 64 experts, 8 activated per token (0.91GB)
- The expert library lives entirely in 64GB of RAM; active experts move into the 8GB of VRAM over **PCIe 3.0 x16**
- Three tiers (transfer measured + routing simulated): full offload **5.3~13.0 tok/s**; hot cache at 90% hit rate → **36.2~107 tok/s**; fully-resident-in-VRAM reference **~475**
- The capacity wall really does disappear (RAM solves it). **The new wall is PCIe**
- pinned vs pageable is **about 2.4x** — one line of `pin_memory` is worth more than most kernel optimizations
- Our old PCIe 3.0 platform reached 107 tok/s, only 15% short of the claimed "122 tok/s" — but do not put them side by side yet: 122 also stacks speculative decoding (about 3x) and M5 Max unified memory on top, and it streams from SSD while I move from RAM. Different bottlenecks; they have to be split into two accounts

---

## 1. How do you "simulate" a model you cannot run

A claim went around a while back: the open-source **Atomic Engine** runs a 26B MoE model inside an 8GB budget. The model is Thinking Machines' **Inkling 2 Mini** (26.4B parameters, 128 experts, 8 activated per token, with loop layers pushing the equivalent activation to 5.4B). The engine runs on top of llama.cpp and does SSD expert streaming plus speculative decoding with a <0.5GB draft model. Let me be clear about the accounting first: that 8GB is the **engine's memory budget**, not an 8GB machine — the official recommendation is 16GB+ Apple Silicon. I could not install the engine (that is another post), but **its physics can be simulated completely**:

- Model: 26B parameters at ~2-bit = 7.26GB (≈0.28 B/parameter, IQ2 tier; 4-bit would be 16.5GB, which also does not fit in 8GB of VRAM, but this post simulates 2-bit). Here it is equivalently split into 64 experts with 8 activated per token → **0.91GB read per token** (the real model has 128 experts plus loop layers; this post uses 64 experts as an equivalent simplification)
- Capacity: the whole expert library lives in RAM (**63.9GB** on this machine — 7.26GB fits with plenty to spare)
- Speed: active experts move from RAM **over PCIe into VRAM**, then compute — transfer speed decides everything

Three things get simulated: measured H2D bandwidth, full offload (transfer on every token), and a hot cache (40/64 slot LRU + Zipf routing to simulate real traffic skew). The compute part is proxied as "GEMV time for the active weights at 448 GB/s" (about 2.1ms).

## 2. Measure the wall first: how tall is PCIe

| Transfer method | Measured bandwidth | % of theoretical (15.75 GB/s) |
|---|---|---|
| pageable (ordinary memory) | **5.0 GB/s** | 32% |
| **pinned (page-locked memory)** | **12.3 GB/s** | 78% |

Two details:

1. **Pageable gets one third of theory** — the system has to relay for you in the background like a porter, and the loss is staggering
2. The 7.26GB expert library **pins in one piece** (1.3s to allocate) — "there isn't enough memory to hold it" does not hold on this 64GB machine

## 3. Three tiers of results

| Scenario | Transferred per token | Time per token | Equivalent tok/s |
|---|---|---|---|
| Full offload, pageable | 0.91 GB | 187.5 ms | **5.3** |
| Full offload, pinned | 0.91 GB | 75.0 ms | **13.0** |
| Hot cache LRU 40/64 (90.3% hit), pageable | 88 MB | 25.5 ms | 36.2 |
| **Hot cache + pinned** | 88 MB | 7.2 ms | **107.0** |
| Fully resident in VRAM (reference ceiling, does not actually fit) | — | 2.1 ms | ~475 |

Three findings, each more counterintuitive than the last:

**Finding one: the capacity wall really is gone, replaced by a PCIe wall.** 26B at 2-bit is only 7.26GB — barely a rounding error inside 64GB of RAM, so "it doesn't fit" is simply no longer true. The new boundary is PCIe 3.0 — and this is a 2016 X99-era platform, where pinned only reaches 78% of theory. **The bottleneck changed its name. It did not leave.**

**Finding two: pinned vs pageable, about 2.4x, one line of code.** Same expert library, same bytes copied, and page-locked memory pushes the hot-cache scenario from 36.2 to 107 tok/s. This is the most plain-spoken lesson in "engine engineering": **an unglamorous operation like pinning memory pays better than hand-written kernels.**

**Finding three: hit rate is a throttle, not a horizontal line.** Routing is simulated with Zipf(α=1.2) to mimic a real distribution; LRU 40/64 naturally produces a **90.3% hit rate**, leaving only 88MB to move per token:

```
hit rate 0%   → copy the full 0.91GB → 13.0 tok/s (pinned)
hit rate 90%  → copy 88MB            → 107 tok/s
hit rate 100% → copy nothing         → ~475 tok/s (fully resident ideal)
```

The higher the hit rate, the more each point is worth: the 5 points from 85% to 90% buy roughly 30 tok/s. **All of the offload dividend in "small memory runs a big model" lives in this one multiplication: hit rate × transfer bandwidth** — the other half is speculative decoding, unpacked in the next section.

---

## 4. Why "122 tok/s" is not magic

On this old PCIe 3.0 platform, pinning the expert library plus a 90% hit rate gets to **107 tok/s** — only 15% away from the 122 claimed on an M5 Max. But the two numbers cannot be put side by side: that one streams experts from SSD, I move them from RAM, and the bottlenecks are entirely different. And 122 is not produced by transfer alone; split it open and there are two accounts:

```
tok/s ≈ 1 / ( bytes to move / transfer bandwidth + compute time ) × speculative-decoding gain
```

- **Transfer**: the hit rate comes from routing skew (formed during training), the bandwidth comes from the interconnect (M5 Max unified memory has no PCIe hop; we have 12.3 GB/s on PCIe 3.0), and compute is the last 2ms
- **Speculative decoding**: Atomic Engine attaches a <0.5GB draft model, guesses 3~7 tokens at a time and verifies them together; the claim is that this alone contributes about 3x

This also explains why the numbers drop when the budget is squeezed to 8GB: the same engine at an 8GB budget gets about 68 tok/s at 2-bit, about 42 at 4-bit, about 18 at a 4GB budget — the tighter the budget, the more you are back to paying the transfer bill, and speculative decoding cannot make up for what bandwidth eats. Our 107 is an **optimistic upper bound that only counts transfer**, with no speculative decoding. To put it strictly on the same footing as 122, you would have to multiply 107 by one more layer of speculative gain (or strip the speculative dividend out of 122). **There are two kinds of magic here, not one.**

## 5. One sentence to define what "unbinding" is

Line up the numbers from all six posts as a ladder:

```
VRAM    448 GB/s    fully resident → ~475 tok/s (but 7.26GB+KV does not fit)
PCIe3   12.3 GB/s   hot cache → 107 tok/s
RAM     ~50 GB/s    compute experts directly on CPU → theoretically tens (but E5 compute holds it back)
SSD     5~7 GB/s    full offload to disk → single-digit tok/s (NVMe spec)
```

One more measured cut at the last rung: the SATA QLC drive in this machine does only 0.21~0.49 GB/s on sequential reads (measured in part 3 — stable within a run, 2x apart between runs). At 0.91GB read per token for full MoE offload, that leaves **0.2~0.5 tok/s** — an order of magnitude below the "single digits" estimated from spec. **So "fitting it in RAM" is what deserves to be called unbinding. Offloading to disk is just paying the speed tax until you are bankrupt.**

What "unbinding the VRAM shortage" actually means: **trading the capacity wall for a speed tax.** Fully resident → hot cache pays a 4.4x tax (475→107); fully resident → full offload pays a 36x tax (475→13.0). Whether you can afford it depends on the workload:

- **Chat**: 10+ tok/s is usable (people read at 5~10 characters per second), so anywhere from 13 to 107 is acceptable
- **Batch processing / long documents**: unit cost goes up several-fold to several-dozen-fold — not worth it
- **Long context**: the KV cache is another wall — the longer the context, the fewer experts fit in VRAM

## 6. Where this stops being honest

- This is a **simulation of the bandwidth path** (expert transfer + a compute proxy for the active part's GEMV); it does not include attention, KV management, sampling or CPU scheduling — a real engine takes a further discount. **107 is an optimistic upper bound**; real runs would land around 40~80
- Routing is simulated with Zipf(α=1.2); nobody knows the real distribution, but they are all skewed, and the order of magnitude is right
- "Fully resident ~475" is back-computed from the pure read time of 0.91GB of active weights (two rounds at 472~477, with laptop clock drift); it is not a state you can actually run
- "122 tok/s" includes speculative decoding and the M5 Max unified-memory dividend; this post simulates only the transfer path, with no speculative decoding — the two numbers are not strictly on the same footing
- A 26B that "runs" and a 26B that is "usable" are different things: the moment the hot-cache hit rate drops (new task, cold start, routing drift), speed slides toward the full-offload tier

---

Six posts in, one line has been walked end to end: **teach it (fine-tuning), clean it (data), run it (inference), move it fast (kernels), move less of it (quantization/MoE), and what to do when it does not fit (offload simulation).** The questions this 800-yuan modded 3070 can answer go well beyond these.

*This is part 6 of "Fine-Tuning on an 800-Yuan GPU".* The raw logs and every script referenced above live in the `8gb-lora-lab/` directory of the series' GitHub repository.
