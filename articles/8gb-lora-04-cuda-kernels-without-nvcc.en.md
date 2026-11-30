---
title: "CUDA Kernels Without nvcc: From 37 to 83 tok/s"
published: false
description: "CUDA Toolkit refused to install 7 times on this machine — so I compiled GEMV kernels through the NVRTC DLL hiding in a pip package. 192 vs 432 GB/s, same hardware."
tags: python, tutorial, cuda, performance
series: "Fine-Tuning on an 800-Yuan GPU"
---

# CUDA Kernels Without nvcc: From 37 to 83 tok/s

In the previous post I ran the arithmetic: the pure-read ceiling on an 8GB card is 430 GB/s, the production inference engine I use gets 345 of those, and a hand-written kernel can push at most another 20%.

This post turns that 20% into an experiment. The same matrix-vector multiply, written two ways, measured at **37 tok/s** and **83 tok/s**.

## TL;DR

- Installing CUDA Toolkit failed **7 times** (error code `0xE0E80000`, unrelated to the modded driver)
- But CUDA's compiler (NVRTC) was already sitting inside a pip package — failing to install the Toolkit does not mean you cannot write kernels
- Two hand-written kernels: **naive 192 GB/s (equivalent to 37 tok/s) vs tuned 432 GB/s (equivalent to 83 tok/s)**
- **2.25x, from changing only how the kernel is written — no hardware swap, no framework change**
- As a bonus, the division from the last post checks out: tuned lands exactly on the 430 GB/s ceiling

---

## 1. The failure first: CUDA Toolkit will not install on this machine

If you want to hand-write a CUDA kernel, the reflex is to install CUDA Toolkit (it ships nvcc). I downloaded the official **3.19GB** installer, SHA256 verified, and then:

```
EXIT = 0xE0E80000
```

I tried seven different angles: `-s -toolkit`, adding `-y` (the flag winget uses), running the secondary installer directly, supplying a config file, default path, custom path... every one of them died on the same code. Digging through the installer log, it dies here:

```
[System] Logging init OK
[NVI2.NVInstaller] No deferred cleanup instance found running.
(and then nothing)
```

**It never read the config file. It never even looked at the GPU.** Which also lets the "modded driver" off the hook: `nvidia-smi` reported 621.24 before and after every attempt, and the installer dies during engine init, long before it would reach driver detection.

Not willing to let it go, I tried three side doors:

| Route | Result |
|---|---|
| conda-forge `cuda-nvcc` and friends | 26KB empty shell package (LICENSE only); the official channel has the same size — the channel simply does not ship Windows nvcc |
| NVIDIA redist component .zip | The official CDN 301-redirects by region to a .cn mirror, and .cn only mirrors the installer path; redist is all 404 |
| Pull source from GitHub | Direct connection gets cut (Empty reply); the codeload tarball downloads fine, but building it still needs nvcc |

At that point I was ready to pronounce the machine dead: **there is no nvcc to be had on Windows.** I almost gave up.

---

## 2. The detour: the compiler was already on your machine

The turning point: while auditing the pip package list I found that **`nvidia-cuda-nvrtc-cu12` had been sitting in the environment the whole time** — that is NVIDIA's official **runtime compiler (NVRTC)**.

How it relates to nvcc: nvcc is the head chef, running the whole pipeline of preprocessing, compiling and linking. **NVRTC is the frontend that compiles a CUDA source string straight into PTX.** It is what the JIT backend of llama.cpp uses, and what many triton paths use. And it is just a DLL — no installer, no admin rights.

So the chain becomes:

```
CUDA source string → NVRTC compiles to PTX → CUDA driver loads it → launch kernel → torch owns the memory
```

Together with `cuda-python` (NVIDIA's official Python bindings), the whole thing stays in Python. I hit three API traps, all version differences:

```python
from cuda.bindings import nvrtc
from cuda.bindings import driver as cu

# Trap 1: compile options need an explicit count
nvrtc.nvrtcCompileProgram(prog, 1, [b"--gpu-architecture=compute_86"])

# Trap 2: fetching the PTX requires a bytearray as the output buffer (bytes or int both fail)
buf = bytearray(size)
nvrtc.nvrtcGetPTX(prog, buf)

# Trap 3: launch args are (tuple of values, tuple of ctypes types), not flattened params
cu.cuLaunchKernel(fn, grid,1,1, block,1,1, 0, 0,
    ((a_ptr, x_ptr, y_ptr, N),
     (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int)), 0)
```

Plus one ordering gotcha: **torch has to allocate a block of VRAM first** (it creates and binds the CUDA context), and only then can the driver API launch into that same context.

Thirty lines of code later, "can't install the toolchain" turned into "it was already installed."

---

## 3. The experiment: one problem, two ways of writing it

The problem: **GEMV (matrix × vector)** — the only act in town for LLM decoding at batch=1. Every token an 8B model generates means multiplying a 5.2GB weight matrix against an activation vector.

**Version one (naive, straight off page one of the textbook)**: one thread per row.

```cuda
__global__ void gemv_naive(const float* A, const float* x, float* y, int N) {
    int r = blockIdx.x * blockDim.x + threadIdx.x;   // one thread per row
    if (r >= N) return;
    float sum = 0;
    for (int k = 0; k < N; ++k)
        sum += A[r * N + k] * x[k];                  // here is the disease
    y[r] = sum;
}
```

Two diseases. Inside a warp, **32 threads simultaneously read the same column of 32 different rows** — addresses N×4 bytes apart, so the loads cannot coalesce. (Coalescing is the memory system's bulk discount: when the 32 threads of a warp touch consecutive addresses, their loads merge into one wide transaction. A stride of N×4 bytes means 32 separate transactions for 32 threads — full price, every time.) And N rows only get N threads; 8192 threads cannot feed 4608 cores.

**Version two (tuned)**: one warp per row, three fixes.

```cuda
__global__ void gemv_tuned(const float* A, const float* x, float* y, int N) {
    int wid = (blockIdx.x*blockDim.x + threadIdx.x) >> 5;   // fix ①: a warp shares one row
    int lane = threadIdx.x & 31;
    for (int r = wid; r < N; r += nwarps) {                 // fix ③: grid-stride keeps the SMs fed
        const float* row = A + (size_t)r * N;
        float sum = 0;
        for (int k = lane * 4; k < N; k += 128) {
            float4 av = *(const float4*)(row + k);          // fix ②: float4 + coalesced access
            sum += av.x*x[k] + av.y*x[k+1] + av.z*x[k+2] + av.w*x[k+3];
        }
        for (int off = 16; off; off >>= 1)
            sum += __shfl_down_sync(0xffffffffu, sum, off); // intra-warp reduction
        if (lane == 0) y[r] = sum;
    }
}
```

The stride of 128 in the inner loop is not a magic number: 32 lanes × 4 floats per `float4` = 128 floats per warp-step, so each lane touches 4 consecutive elements and the warp covers the row exactly once per iteration.

Same 3070 Laptop 8GB, same 8192×8192 matrix (268MB, far bigger than the 4MB of L2), compiled on the spot with NVRTC:

| Implementation | Time | Bandwidth | Equivalent 8B decode throughput |
|---|---|---|---|
| **naive** | 1.4 ms | **192.0 GB/s** | **36.9 tok/s** |
| **tuned** | 0.6 ms | **432.3 GB/s** | **83.1 tok/s** |
| Pure-read ceiling (torch sum, measured) | — | 430 GB/s | (83.9 cap) |

(Equivalent tok/s assumes 8B Q4 ≈ 5.2 GB/token. Part 5 uses 5.0 GB and gets 87 from the same bandwidth — that is a difference in the size assumption, not in measurement.)

**2.25x.** Correctness cross-checks passed, and tuned lands exactly on the 430 GB/s ceiling measured in the last post — there is not another byte to squeeze out.

---

## 4. Three points make a line: 37 → 67 → 83

Put the three sets of numbers next to each other, and the "prediction" from the last post turns into hard evidence:

```
naive hand-written    192 GB/s → 36.9 tok/s   ← the floor if you can't write kernels
production engine     345 GB/s → 67 tok/s     ← llama.cpp, properly tuned
tuned hand-written    432 GB/s → 83.1 tok/s   ← the GEMV-only ceiling
physical limit (430)  ≈ 83.9 tok/s            ← nobody gets past this
```

The production engine's 345 GB/s and 67 tok/s sit **exactly between naive and the ceiling, toward the top**. That is not a coincidence. It is far smarter than my first naive version (coalesced access and expert scheduling were already in there), but it genuinely does not saturate (end-to-end, scheduling, KV and sampling are still competing for the same time). **All the room that "optimize the kernel for throughput" can buy you is 345 → 430, about +25%.**

That number puts every "my kernel makes the model 3x faster" legend in its place: **the spread at the kernel level can be huge (naive to tuned is 2.25x), but inside a mature engine you are already standing at 80%, and the only thing left to grab is the remaining 20%.**

Want to go faster still? Go back to the other knob from the last post — **move fewer bytes**: quantization (halve the size, double the speed) and MoE (read only a handful of experts per token). Moving faster has a physical roof. Moving less does not.

---

## 5. Where this stops being honest

- This is an **idealized single-operator GEMV benchmark**, not end-to-end. A real engine also has scheduling, KV cache, sampling and CPU synchronization — tuned's 83.1 is "the ceiling if every step were nothing but this operator"
- The data is an all-zero matrix. That does not affect bandwidth (a GPU does not read less memory because of what is in it), but the correctness check is loose on that data; random data gives the same result
- "naive" is a control group I wrote rough on purpose; no trained engineer would write it this way. Its value is in pricing what a design error costs

---

One last thing for anyone on the same road: **this machine cannot even install CUDA Toolkit, and it still wrote a kernel all the way to the ceiling.** What cannot be installed is not capability — it is an installer. The 30MB `nvrtc64` DLL inside a pip package is one of CUDA's actual hearts, and a lot of the mental gate that says "you must install the full toolchain first" has nothing to do with reality.

*This is part 4 of "Fine-Tuning on an 800-Yuan GPU".* The raw logs and every script referenced above live in the `8gb-lora-lab/` directory of the series' GitHub repository.
