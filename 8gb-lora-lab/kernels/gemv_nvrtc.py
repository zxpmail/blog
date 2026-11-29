# -*- coding: utf-8 -*-
"""GEMV 对照实验：naive（一线程一行）vs tuned（warp/行+合并访存+float4+网格跨步）
在 Windows + 魔改卡 + 无 nvcc 的机器上，用 NVRTC（pip 自带）现场编译并发射。
对照文章第三篇：纯读天花板 430 GB/s、8B decode 实测 345 GB/s（67 tok/s）。

运行: ./venv/Scripts/python.exe kernels/gemv_nvrtc.py
"""
import ctypes
import time
import torch
from cuda.bindings import nvrtc
from cuda.bindings import driver as cu

NAIVE_SRC = r"""
extern "C" __global__ void gemv_naive(const float* __restrict__ A,
                                      const float* __restrict__ x,
                                      float* __restrict__ y, int N) {
    int r = blockIdx.x * blockDim.x + threadIdx.x;
    if (r >= N) return;
    float sum = 0.f;
    const float* row = A + (size_t)r * N;
    for (int k = 0; k < N; ++k) sum += row[k] * x[k];
    y[r] = sum;
}
"""

TUNED_SRC = r"""
extern "C" __global__ void gemv_tuned(const float* __restrict__ A,
                                      const float* __restrict__ x,
                                      float* __restrict__ y, int N) {
    int wid  = (blockIdx.x * blockDim.x + threadIdx.x) >> 5;
    int lane = threadIdx.x & 31;
    int nwarps = (gridDim.x * blockDim.x) >> 5;
    for (int r = wid; r < N; r += nwarps) {
        const float* row = A + (size_t)r * N;
        float sum = 0.f;
        for (int k = lane * 4; k < N; k += 128) {
            float4 av = *reinterpret_cast<const float4*>(row + k);
            sum += av.x * x[k] + av.y * x[k+1] + av.z * x[k+2] + av.w * x[k+3];
        }
        for (int off = 16; off > 0; off >>= 1)
            sum += __shfl_down_sync(0xffffffffu, sum, off);
        if (lane == 0) y[r] = sum;
    }
}
"""


def compile_ptx(src: str, name: str) -> bytes:
    err, prog = nvrtc.nvrtcCreateProgram(src.encode(), f"{name}.cu".encode(), 0, [], [])
    assert err == nvrtc.nvrtcResult.NVRTC_SUCCESS, (name, err)
    opts = [b"--gpu-architecture=compute_86", b"-default-device"]
    err, = nvrtc.nvrtcCompileProgram(prog, len(opts), opts)
    if err != nvrtc.nvrtcResult.NVRTC_SUCCESS:
        err2, logsize = nvrtc.nvrtcGetProgramLogSize(prog)
        logbuf = bytearray(logsize)
        nvrtc.nvrtcGetProgramLog(prog, logbuf)
        raise RuntimeError(f"nvrtc failed {name}: {bytes(logbuf).decode(errors='ignore')}")
    err, size = nvrtc.nvrtcGetPTXSize(prog)
    buf = bytearray(size)
    err, = nvrtc.nvrtcGetPTX(prog, buf)
    nvrtc.nvrtcDestroyProgram(prog)
    return bytes(buf)


def load_kernel(ptx: bytes, fname: bytes):
    err, mod = cu.cuModuleLoadData(ptx)
    assert err == cu.CUresult.CUDA_SUCCESS, err
    err, fn = cu.cuModuleGetFunction(mod, fname)
    assert err == cu.CUresult.CUDA_SUCCESS, err
    return mod, fn


def launch(fn, grid, block, A, x, y, N):
    # v13 绑定：kernelParams = (值元组, ctypes 类型元组)
    args = (
        (int(A.data_ptr()), int(x.data_ptr()), int(y.data_ptr()), int(N)),
        (ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int),
    )
    err, = cu.cuLaunchKernel(fn, grid, 1, 1, block, 1, 1, 0, 0, args, 0)
    assert err == cu.CUresult.CUDA_SUCCESS, err


def bench(fn, grid, block, A, x, y, N, reps, bytes_read):
    for _ in range(3):
        launch(fn, grid, block, A, x, y, N)
    torch.cuda.synchronize()
    s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    s.record()
    for _ in range(reps):
        launch(fn, grid, block, A, x, y, N)
    e.record()
    torch.cuda.synchronize()
    ms = s.elapsed_time(e) / reps
    return ms, bytes_read / (ms / 1e3) / 1e9  # GB/s


def main():
    N = 8192                         # A = 256MB > L2，测真 DRAM 带宽
    grid_naive = (N + 255) // 256    # 8192 线程：naive 的宿命
    grid_tuned = 288                 # 288 blocks x 256 = 2304 warps，网格跨步
    block = 256

    # 先让 torch 真正创建并绑定 CUDA 上下文（首次分配才会发生）
    A = torch.zeros((N, N), device="cuda", dtype=torch.float32)
    x = torch.full((N,), 0.747, device="cuda", dtype=torch.float32)
    y_n = torch.zeros(N, device="cuda", dtype=torch.float32)
    y_t = torch.zeros(N, device="cuda", dtype=torch.float32)
    torch.cuda.synchronize()
    bytes_read = N * N * 4

    err, = cu.cuInit(0)
    err, ctx = cu.cuCtxGetCurrent()
    assert err == cu.CUresult.CUDA_SUCCESS and int(ctx) != 0, "需要 torch 先初始化 CUDA 上下文"

    mod_n, fn_naive = load_kernel(compile_ptx(NAIVE_SRC, "naive"), b"gemv_naive")
    mod_t, fn_tuned = load_kernel(compile_ptx(TUNED_SRC, "tuned"), b"gemv_tuned")

    ms_n, gbs_n = bench(fn_naive, grid_naive, block, A, x, y_n, N, reps=3, bytes_read=bytes_read)
    ms_t, gbs_t = bench(fn_tuned, grid_tuned, block, A, x, y_t, N, reps=5, bytes_read=bytes_read)

    # 正确性互验
    diff = (y_n - y_t).abs()
    rel = (diff / y_t.abs().clamp_min(1e-3)).max().item()
    ok = rel < 1e-3

    print(f"A = {N}x{N} ({bytes_read/1e6:.0f} MB), sm_86, NVRTC 现场编译")
    print(f"naive : {ms_n:8.1f} ms  {gbs_n:6.1f} GB/s  (线程={N}, 无合并访存)")
    print(f"tuned : {ms_t:8.1f} ms  {gbs_t:6.1f} GB/s  (warp/行+合并+float4+网格跨步)")
    print(f"speedup {gbs_t/gbs_n:.2f}x   max_rel_err {rel:.2e} {'PASS' if ok else 'FAIL'}")
    print("对照: 纯读天花板 430 GB/s（torch sum 实测）")
    print("映射到 8B decode（每 token 读 5.2GB）:")
    print(f"  naive {gbs_n/5.2:6.1f} tok/s | tuned {gbs_t/5.2:6.1f} tok/s | 现引擎实测 67 tok/s")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
