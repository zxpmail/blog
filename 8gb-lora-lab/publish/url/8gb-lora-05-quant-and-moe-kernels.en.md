---
title: "Move Fewer Bytes: Quantization and MoE on an 8GB Card — But the Kernel Has to Deliver"
published: false
description: "fp16 doubles speed for free. q4 should give 6.4x and gives 3.1x, because the dequant kernel only reaches 48% of bandwidth. Six iterations later: 211 GB/s."
tags: python, cuda, machinelearning, performance
series: "Fine-Tuning on an 800-Yuan GPU"
---

# Move Fewer Bytes: Quantization and MoE on an 8GB Card — But the Kernel Has to Deliver

The previous post pushed "move it faster" to the ceiling (a tuned kernel at 432 GB/s). This post works the other end: move less of it.

Same card, same math problem, weights squeezed from fp32 down to 4bit — how many of the saved bytes actually get cashed in as speed?

## TL;DR

- Same GEMV, four storage formats: fp32 → fp16 → q8 → q4, kernel skeleton unchanged
- fp16 doubles almost perfectly (equivalent 26 tok/s, ×2.0); q8 gets ×2.9; **q4 only gets ×3.1 (theory says it should be ×6.4)**
- MoE top-2/8: only 25% of the weights read per token → **4.5x measured**
- The whole post in one sentence: **quantization saves bytes; cashing them in as speed is the dequantization kernel's job** — the same 4-bit data gives 42 tok/s on a rough kernel, 67 on a tuned engine, 87 at the physical ceiling

---

## 1. How the experiment is set up

Continuing on the NVRTC pipeline from the previous post, I hand-wrote four GEMV kernels (same code skeleton; only the way weights are stored changes):

| Format | Bytes per element | Layout |
|---|---|---|
| fp32 | 4 bytes | raw float (baseline) |
| fp16 | 2 bytes | IEEE half precision |
| q8 | 1 byte | int8 + one fp32 scale per 32 elements |
| q4 | 0.5 byte | nibbles + one scale per 32 elements (q4_0 style) |

Quantization happens on the host side (structurally the same as what llama.cpp does: blockwise scale, clamp, pack), and the kernel dequantizes as it reads. Correctness is cross-checked against a reference dequantized value; all four precisions land at the 1e-3 order (q4 worst at 4.8e-4, on random data).

Conversion basis: assume an 8B model — fp16 is 16GB, q8 about 9GB (including scale overhead), q4 about 5GB.

---

## 2. The ladder

Same 3070 Laptop 8GB, same 8192×8192 matrix (268MB in fp32), same kernel skeleton, compiled on the spot:

| Precision | Storage | Measured bandwidth | 8B-equivalent tok/s | vs fp32 |
|---|---|---|---|---|
| fp32 | 268 MB | 433 GB/s | 13.5 | 1.0× |
| fp16 | 134 MB | 419 GB/s | **26.2** | **2.0×** |
| q8 | 75.5 MB | 357 GB/s | **39.7** | 2.9× |
| q4 | 41.9 MB | 211 GB/s | **42.3** | 3.1× |

**fp16 is nearly perfect**: bytes cut in half, bandwidth of 419 hugging the 433 ceiling, speed exactly doubled. That is the expected outcome — fp16 needs no unpacking, the hardware converts half precision as it loads, so the kernel keeps the same shape as fp32 and simply moves half the bytes. It is the one row in the table that behaves exactly the way the paper math says.

**q8 starts giving a discount**: bytes cut to 1/3.5, speed only 2.9x — kernel bandwidth efficiency of 82%, and what gets deducted is the instruction overhead of dequantization.

**q4 shows its true face**: bytes cut to 1/6.4, speed only 3.1x — because the q4 kernel only reaches **211/433 = 48%** of bandwidth. **Every 0.5 byte you read costs a nibble unpack, a bias subtraction, a float conversion and a multiply-add** — the ALU's unpacking work catches up with the payload, and bandwidth naturally cannot be fed.

That is the single most important lesson in this post: **the compression ratio is written on paper. The payout ratio is written in the cores.**

---

## 3. Six iterations of the q4 kernel: the dividend is in the "unpacking", not the "packing"

Same 4-bit data, same matrix. I iterated the q4 kernel six times:

| Version | Approach | Bandwidth |
|---|---|---|
| v1 | one lane per block, byte-by-byte read, byte-by-byte loop | 40 GB/s |
| v2 | warp splits the blocks, 32 lanes each take one element inside a block | 126 GB/s |
| v3 | 4-byte word loads, 4 lanes per block | 162 GB/s |
| v4a | 16-byte whole block, 1 lane does everything (looks the widest) | 31 GB/s ⚠️ |
| v4b | 2-byte loads, 8 lanes per block | 190 GB/s |
| **v5** | v4b + float4 reads x in one shot | **211 GB/s** |

From v1 to v5, **the same bits ran 5.3x faster**. Two counterintuitive details:

- **v4a has the widest loads and is the slowest** (31 GB/s): one lane carries 32 serial unpack-multiply-add steps, latency saturates, and bandwidth goes flat. Widening the load was not wrong — **what was wrong was letting a single dependency chain carry all the work**
- The winner, v5, is "2-byte loads + 8 lanes splitting the block + vectorized reads of x" — each lane handles only 4 elements, so the chain is short and the parallelism is ample

So "quantization speeds things up" needs a footnote: **it does, but by how much depends on whether you tuned the unpacker anywhere near the balance q8 has.** Our q8 kernel easily reaches 82% of bandwidth; q4 took six versions to get to 48%.

---

## 4. MoE: cut the "reading" itself

The idea behind quantization is "more parameters per byte". The idea behind MoE is completely different: **the parameter count stays the same, but each token reads only a small handful of it.**

The simulation: one matrix split by rows into 8 "experts"; dense reads all of them every time, MoE activates only 2 (top-2/8). Same card, same kernel:

| | Read per pass | Time | Bandwidth |
|---|---|---|---|
| dense (8/8) | 268 MB | 0.62 ms | 433 GB/s |
| **top-2/8** | 67 MB | 0.14 ms | 416 GB/s |

**4.5x** (the theoretical ceiling is 4x; the superlinear remainder is measurement jitter). Bandwidth dips a little, 416 instead of 433 GB/s — my guess is that smaller per-expert reads are less friendly to the memory system than one long streaming pass, but I did not chase that down.

This is the physical origin of architectures like "a 26B model that only activates 3B": **less to read means less time, and it does not have much to do with the amount of compute.** Top-2/8 cuts the per-token read by 75%, leaving 25%. But be precise about what gets cut: it is "bytes read per token", not model size — storage and VRAM footprint are still full price; what you save is the bandwidth bill per step.

---

## 5. Closing the loop: where the 67 tok/s number comes from

Stitch together the numbers scattered across these posts and you get the full inference-speed picture for an 8GB card:

```
our q4 kernel (6 versions of tuning)   211 GB/s → 42 tok/s equivalent
llama.cpp Q4_K, measured               345 GB/s → 67 tok/s real     ← measured in the last post
physical ceiling (pure read)           433 GB/s → 87 tok/s          ← at 5.0 GB/token; part 4 used 5.2 GB and got 83, a size-assumption difference
```

Three steps, which split the quantization business neatly into its two halves:

1. **Pack**: squeeze 8B from 16GB down to 5GB, saving 3.3x the reads — this part you can do on paper
2. **Unpack**: whether the dequantization kernel can turn all those saved bytes into time — **engine teams have spent years fighting over these 20 GB/s**
3. **What is left**: 42 is our hand-rolled level, 67 is a mature engine, 87 is a theoretical value nobody reaches

So the next time you see "quantized model is X times faster" in marketing, ask one question: **which kernel ran it?** The same 4-bit file can differ by 1.6x between a rough kernel and a tuned one (211 → 345 GB/s).

---

## 6. Where this stops being honest

- Idealized single-operator GEMV benchmark, not end-to-end; MoE's 4.5x is "the 4x theoretical value after runtime jitter"
- 8B-equivalent tok/s is a conversion (model size ÷ bandwidth); the fp32 baseline wanders between 365 and 433 GB/s with laptop clock drift, while f16/q8/q4 were stable across three re-runs
- v1's 40 GB/s comes from an earlier round (clocks not warm); three re-runs land at 40~58 — the six-version 5.3x uses 40 as the base, and would be 3.6x at 58. The direction ("the dividend is in unpacking, not packing") does not change; do not treat the multiplier as a constant
- Our q4 is q4_0 style (32-element blocks, fp32 scales); llama.cpp's Q4_K uses 256-element superblocks with more bit-efficient scales — so its 345 is not purely kernel craftsmanship, **layout design** accounts for half of it too

---

Quantization, MoE, kernel tuning, fine-tuning — at this point the whole line on an 8GB modded card has been walked: **teach the model, clean the data, write the kernels to the ceiling, move the fewest bytes.** The next step is either pay up for a bigger card, or actually stuff a 26B MoE into 8GB.

*This is part 5 of "Fine-Tuning on an 800-Yuan GPU".* The raw logs and every script referenced above live in the `8gb-lora-lab/` directory of the series' GitHub repository.
