---
title: "How Big a Model Fits on 8GB? Three Models, One Question, and the Arithmetic"
published: false
description: "One 8GB RTX 3070 Laptop, three Ollama models, one identical question, nvidia-smi every second. The answer is a division: tok/s ≈ effective bandwidth ÷ model size."
tags: python, machinelearning, cuda, performance
series: "Fine-Tuning on an 800-Yuan GPU"
---

# How Big a Model Fits on 8GB? Three Models, One Question, and the Arithmetic

Part 1 was about teaching the model; this one is about running it.

The trigger was a popular claim I scrolled past: **Atomic Engine says it runs a 26B MoE model within an 8GB budget** (the model is Thinking Machines' Inkling 2 Mini — 26.4B parameters, 128 experts, 8 active per token). Note: that 8GB is **the engine's own memory budget**, not an 8GB machine — the official recommendation is 16GB+ Apple Silicon. What I have is a discrete GPU with 8GB of VRAM. Same question, asked a different way. The comments were a war: some said it works, some said pure marketing.

I didn't guess. **I measured.**

## TL;DR

- Method: Ollama 0.40.18 + Q4 models, one identical question, `--verbose` for speed, nvidia-smi sampled every second for VRAM
- **Qwen3-0.5B**: 522 MB → peak 1.9 GB → **264 tok/s**
- **Gemma3-4B**: 3.3 GB → peak 4.7 GB → **104 tok/s**
- **Qwen3-8B**: 5.2 GB → peak 6.6 GB → **67 tok/s** ← this is the ceiling for an 8GB card
- Every model's first run pays a "warm-up tax" — trust none of the first-run numbers
- Behind the speed is one division: **tok/s ≈ effective bandwidth ÷ model size**. Once that clicks, you can work out for yourself whether "offload to SSD" is a real plan

---

## 1. How I measured (three commands; copy them)

```bash
ollama pull qwen3:8b
# Terminal 1: warm run for speed (--verbose prints the eval rate)
ollama run qwen3:8b "用四百字介绍量子计算的基本原理和应用前景" --verbose
# Terminal 2: sample VRAM every second
nvidia-smi --query-gpu=memory.used --format=csv,noheader -l 1
```

(The prompt: "Explain the basic principles and application prospects of quantum computing in about 400 words.")

Three models, **the same question**, one warm run each before taking numbers. Stating the limits upfront: one question, one sampling run — this is **an order-of-magnitude ledger, not a rigorous benchmark**. But an order-of-magnitude ledger is enough to answer "how big fits in 8GB."

---

## 2. Results

| Model | Size on disk | Peak inference VRAM | Generation speed | Prefill speed |
|---|---|---|---|---|
| Qwen3-0.5B (same family as the 0.6B I fine-tuned) | 522 MB | 1.9 GB (+1.0) | **264 tok/s** | 89 tok/s |
| Gemma3-4B | 3.3 GB | 4.7 GB (+3.8) | **104 tok/s** | 180 tok/s |
| Qwen3-8B | 5.2 GB | 6.6 GB (+5.5) | **67 tok/s** | 105 tok/s |

All three ran **100% on GPU with a 4096 context**; the idle baseline was 0.8~1.1 GB (desktop + driver).

(The 0.5B row is Ollama's `qwen3:0.5b` — same family as the Qwen3-0.6B fine-tuned in parts 1 and 2, but not the same checkpoint, and a size class smaller. It's only there to locate "where does a small model hit its ceiling"; it isn't compared against the 0.6B anywhere.)

Size grew 10×, speed only dropped 4× — why does it fall off so *slowly*? Section 3.

---

## 3. Behind the speed is a division: tok/s ≈ bandwidth ÷ size

One multiplication per model (generation speed × model size = bytes moved out of VRAM per second):

```
Gemma3-4B: 104 tok/s × 3.3 GB ≈ 345 GB/s
Qwen3-8B :  67 tok/s × 5.2 GB ≈ 349 GB/s
```

**Nearly identical.** The spec memory bandwidth of the Laptop 3070 is 448 GB/s — decoding moves 345, so **effective efficiency is about 77%**.

What exactly is missing from that 77%? I wasn't satisfied with reading spec sheets, so I measured **the pure memory-access ceiling** on the card itself (torch + CUDA event timing, a 2GB tensor, a 10-line script):

```python
import torch
a = torch.randn(512 * 1024 * 1024, device="cuda")   # 2GiB
b = torch.empty_like(a)
def bench(fn, reps=10):
    for _ in range(3): fn()
    torch.cuda.synchronize()
    s, e = torch.cuda.Event(True), torch.cuda.Event(True)
    s.record()
    for _ in range(reps): fn()
    e.record(); torch.cuda.synchronize()
    return 2 * 1024**3 / (s.elapsed_time(e) / reps / 1e3) / 1e9   # GB/s
print("copy:", bench(lambda: b.copy_(a)))   # read + write
print("add :", bench(lambda: a.add_(1.0)))  # in-place read + write
print("sum :", bench(lambda: a.sum()))      # pure read
```

| Pure workload | Measured | Share of the spec 448 |
|---|---|---|
| Pure read (`sum`) | **430 GB/s** | 96% |
| Read + write (`copy` / `add_`) | **204 GB/s** | 45% one-way equivalent |

Two conclusions:

1. **The read ceiling is 430** — the remaining 4% is DRAM protocol overhead, and nobody's hand-written kernel gets it back
2. **Mixed read/write gets cut in half**: `copy` and `add_`, two completely different operations, land on the same 204 — not a coincidence. The VRAM bus is **half-duplex**; reads and writes share pins. 204 × 2 ≈ 408 GB/s — the bus is actually full too

So decode's 345 is about 80% of the pure-read ceiling; the gap is KV writes, small kernels, and per-token synchronization — **that's the only territory "writing CUDA kernels" can fight for**: the theoretical limit for 8B is 5.2 ÷ 430 ≈ 82 tok/s, currently 67. All the room hand-written kernels have is pushing 67 up to around 80 — and never to the 86 that 448 would imply.

To go faster, the only other knob in the division is **move less** (quantization, MoE, fusion) — halve the size, double the speed, with no physical ceiling on that.

(Qwen3-0.5B works out to only 138 GB/s — it isn't saturating: a small model is stuck on scheduling overhead, not bandwidth. So its 264 tok/s *looks* fast, but it isn't extracting the card's full capability.)

**Conclusion: autoregressive decoding is a bandwidth game. Every token generated means re-reading the whole model, so —**

```
speed ≈ effective bandwidth ÷ model size
```

Remember this division and you can work a lot of things out on the spot:

- Want 100 tok/s from 8B? 345 ÷ 5.2 ≈ 67 — no amount of tuning gets you there without changing the card
- Even at the full 448 you'd need a smaller model or more bandwidth. **The bottleneck is moving data, not compute**

---

## 4. Every model pays a "warm-up tax" on its first run

| | First run | Warm run |
|---|---|---|
| Load | 20~60 s | 3~6 s |
| First tokens | 0.5~1.3 tok/s | prefill done in 0.1~0.3 s |
| First-question eval | polluted by initialization | normal values |

The first run is slow because CUDA initialization is mixed into the timing, not because the model is slow. **Never treat first-run numbers as performance data** — same logic as the training smoke test in part 1. Warm up, then read the gauge.

---

## 5. The ceiling ledger: 8B fits, 26B doesn't

**8B at Q4 is this card's top-of-range answer**: 5.2GB weights + KV + runtime = 6.6GB, 67 tok/s, 4K context, perfectly usable. 1.4GB of headroom left — at roughly 150 KB/token of KV for 8B, that's only enough for another 9K of context; at 32K it blows up. Long context needs KV quantization or a smaller model, and "it's probably fine" won't carry you there.

**26B doesn't fit even compressed to 7.26GB** (≈2.2 bits per parameter, IQ2 territory): 7.26 + KV (a few tenths of a GB) + CUDA runtime (0.5~1GB) > 8GB. If it doesn't fit, what then? **Offload** — to system RAM, then to SSD. And that's exactly where section 3's division bites:

| Storage tier | Bandwidth | Theoretical speed for 8B (345 or ÷ size) |
|---|---|---|
| VRAM | 448 GB/s (345 effective in decode, see section 3) | 67 tok/s (measured ✓) |
| System RAM (CPU path, see note below) | ~50 GB/s | ~10 tok/s |
| NVMe SSD | ~5-7 GB/s | **~1 tok/s** |

**Each tier down costs an order of magnitude.** A dense model reads all of its weights for every token, so offloading to SSD is basically unusable — even at NVMe's full 5GB/s, 5.2GB takes 1 second to move, ≈1 tok/s. That's a typewriter, not an LLM.

Specs are specs; measurements are measurements. I measured both transport paths on this machine (`kernels/dense_stream_probe.py`, two log runs in `tmp/dense_stream.log` / `tmp/dense_stream_r2.log`):

| Transport path | Measured bandwidth | Equivalent speed moving 5.2GB per token |
|---|---|---|
| RAM→VRAM, pageable | 5.0 GB/s | 0.96~0.97 tok/s |
| RAM→VRAM, pinned | 12.4 GB/s | 2.38 tok/s |
| Local SATA SSD→RAM (4MB blocks, system cache bypassed) | 0.21~0.49 GB/s | 0.05~0.09 tok/s |

First, these two tables aren't the same thing: the "~50 GB/s RAM" row above is the **CPU reading RAM and computing directly** path. To compute on the GPU, the weights first have to move into VRAM, through the narrower pipe that is PCIe — measured at pageable 5.0 and pinned 12.4 GB/s, an order of magnitude below the ~10 tok/s implied by 50 GB/s. Three findings:

**① The RAM→VRAM tier fits the division perfectly** — 5.2 ÷ 5.0 ≈ 1.0, and pageable measured 0.96~0.97. Pinning the memory gives a 2.4× boost, to 2.38.

**② This machine's system disk is a SATA SSD, not NVMe**: sequential reads bypassing the system cache, two full runs — one run's three reads all landed at 10.7~10.9 s (≈0.49 GB/s); the other at 21.1/21.6/25.2 s (0.21~0.25 GB/s). Readings close within a run, 2× apart between runs — that's the drive's overall state (QLC cache / garbage collection) switching, not measurement noise. At that rate 5.2GB takes 11~25 s to read: 0.05~0.09 tok/s.

**③ So "full offload to disk is a typewriter" is, if anything, an understatement** — this SATA drive measured an order of magnitude below the "1 tok/s NVMe spec" estimate.

So how does "26B in 8GB" survive? The key is **MoE**: only a handful of experts activate per token; most weights sit still and only touch the disk on page swaps. Hit in RAM and you get normal speed; miss frequently and you fall into the SSD-bandwidth pit — **that's exactly what the cold water in the comments was about: the 122 tok/s figure was on a fully specced M5 Max with a <0.5GB speculative-decoding draft model; the same engine on a 48GB M4 Max with the budget squeezed to 8GB gets about 68 tok/s at 2-bit, about 42 at 4-bit, and only about 18 at a 4GB budget.** Big RAM, fast SSD, speculative decoding — all three, non-negotiable. It didn't eliminate the bottleneck; it swapped a VRAM bottleneck for a RAM/disk bottleneck. Same division, different divisor.

One more point that's easy to conflate: the 8GB in that claim is **a configurable engine memory budget** (weights, session, and compute buffers share one cap), not 8GB of system memory; mine is 8GB of VRAM. Different dimensions, but section 3's division applies to both — **storage bandwidth decides speed; storage capacity decides whether it fits at all.**

---

## 6. A contrast I computed for free: training is fussier than inference

Against the training ledger from parts 1 and 2:

| | Model size | Peak VRAM |
|---|---|---|
| Training (0.6B + LoRA r=32) | 0.6B | **4.6 GB** |
| Inference (8B Q4) | 8B | **6.6 GB** |

**13× the parameters, only 1.4× the VRAM** (stating the basis: training was a bf16 base + fp32 LoRA state; inference is Q4. Under the same bf16 ruler, 8B inference would need 16GB and the ratio changes — "training is fussier than inference" is a direction, not a precise ratio). Training is expensive because of gradients, optimizer state, and logits (part 1, section 3.4 did that arithmetic); inference has only weights and KV. On the same card, training 0.6B takes careful budgeting while 8B inference is roomy — **don't carry training's VRAM anxiety over to inference, or the reverse.**

---

## Closing

The complete answer for this modded 8GB card:

- **Inference at the top of the range: 8B Q4, 67 tok/s.** Bigger means offloading, and offloading means losing speed by the division above
- **Want to run 26B**: MoE + offload engineering already has an answer (Atomic Engine), but 8GB of VRAM alone isn't enough — you also need lots of RAM and a fast disk. That ledger is part 6
- **Don't trust the first run; measure warm.** Compute the division first, then decide whether a run is even necessary

---

*This is part 3 of "Fine-Tuning on an 800-Yuan GPU".* The benchmark scripts, the bandwidth micro-test, the transport probe, and every raw log referenced above live in the `8gb-lora-lab/` directory of the series' GitHub repository.

Parts 1 and 2 — "29 Seconds to a Fine-Tune" and "I Trained My Model on Purpose Until It Broke" (the one where train loss hit 0.00016 and the eval score went up) — plus this one: **teach it, clean the data, run it. Round one of the loop is closed.**
