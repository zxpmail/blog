# -*- coding: utf-8 -*-
"""少搬实验：同一 GEMV，四种存储精度（fp32/fp16/q8/q4）+ MoE 稀疏激活。
在磨改卡上验证"字节减半 → 速度翻倍"与"只读激活专家"两条少搬路线。
NVRTC 现场编译（无需 nvcc）。运行: ./venv/Scripts/python.exe kernels/quant_moe_nvrtc.py
"""
import ctypes
import torch
from cuda.bindings import nvrtc
from cuda.bindings import driver as cu

INCLUDE = "E:/work/test4/cuda-assembled/include"

BASE_F32 = r"""
extern "C" __global__ void gemv_f32(const float* __restrict__ A, const float* __restrict__ x,
                                    float* __restrict__ y, int nrows, int N) {
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31;
    int nwarps=(gridDim.x*blockDim.x)>>5;
    for (int r=wid; r<nrows; r+=nwarps) {
        const float* row=A+(size_t)r*N; float sum=0.f;
        for (int k=lane*4;k<N;k+=128){ float4 av=*(const float4*)(row+k);
            sum+=av.x*x[k]+av.y*x[k+1]+av.z*x[k+2]+av.w*x[k+3]; }
        for(int o=16;o;o>>=1) sum+=__shfl_down_sync(0xffffffffu,sum,o);
        if(!lane) y[r]=sum;
    }
}
"""

BASE_F16 = r"""
#include <cuda_fp16.h>
extern "C" __global__ void gemv_f16(const __half* __restrict__ A, const float* __restrict__ x,
                                    float* __restrict__ y, int nrows, int N) {
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31;
    int nwarps=(gridDim.x*blockDim.x)>>5;
    for (int r=wid; r<nrows; r+=nwarps) {
        const __half* row=A+(size_t)r*N; float sum=0.f;
        for (int k=lane*8;k<N;k+=256){
            float4 raw = *(const float4*)(row+k);          // 16B = 8 halves，一次加载
            const __half2* h=(const __half2*)&raw;
            sum += __half2float(h[0].x)*x[k]  +__half2float(h[0].y)*x[k+1]
                  +__half2float(h[1].x)*x[k+2]+__half2float(h[1].y)*x[k+3]
                  +__half2float(h[2].x)*x[k+4]+__half2float(h[2].y)*x[k+5]
                  +__half2float(h[3].x)*x[k+6]+__half2float(h[3].y)*x[k+7];
        }
        for(int o=16;o;o>>=1) sum+=__shfl_down_sync(0xffffffffu,sum,o);
        if(!lane) y[r]=sum;
    }
}
"""

BASE_Q8 = r"""
extern "C" __global__ void gemv_q8(const signed char* __restrict__ A, const float* __restrict__ S,
                                   const float* __restrict__ x, float* __restrict__ y, int nrows, int N) {
    const int B=32, NB=N/B;
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31;
    int nwarps=(gridDim.x*blockDim.x)>>5;
    int g = lane & 7;                                        // 8 lane/block，各管 4 个元素
    for (int r=wid; r<nrows; r+=nwarps) {
        const signed char* row=A+(size_t)r*N;
        const float* srow=S+(size_t)r*NB;
        float acc=0.f;
        for(int b=0;b<NB;b+=4){
            int blk=b+(lane>>3);                             // 每 warp 每轮 4 个 block
            if(blk>=NB) break;
            int v = *(const int*)(row + (size_t)blk*B + g*4);   // 4 个 int8，一次加载
            float4 xv = *(const float4*)(x + blk*B + g*4);       // x 一次读 16B
            float s=srow[blk];
            acc += s * ((float)(signed char)(v&0xFF)*xv.x + (float)(signed char)((v>>8)&0xFF)*xv.y
                      + (float)(signed char)((v>>16)&0xFF)*xv.z + (float)(signed char)((v>>24)&0xFF)*xv.w);
        }
        for(int o=16;o;o>>=1) acc+=__shfl_down_sync(0xffffffffu,acc,o);
        if(!lane) y[r]=acc;
    }
}
"""

BASE_Q4 = r"""
extern "C" __global__ void gemv_q4(const unsigned char* __restrict__ A, const float* __restrict__ S,
                                   const float* __restrict__ x, float* __restrict__ y, int nrows, int N) {
    const int B=32, NB=N/B;
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31, nwarps=(gridDim.x*blockDim.x)>>5;
    int g = lane & 7;                                        // 8 lane/block，各管 4 个半字节
    for (int r=wid; r<nrows; r+=nwarps) {
        const unsigned char* row=A+(size_t)r*(NB*16);
        const float* srow=S+(size_t)r*NB;
        float acc=0.f;
        for(int b=0;b<NB;b+=4){
            int blk=b+(lane>>3);                             // 每 warp 每轮 4 个 block
            if(blk>=NB) break;
            unsigned short v = *(const unsigned short*)(row + (size_t)blk*16 + g*2);  // 4 个半字节
            float4 xv = *(const float4*)(x + blk*B + g*4);   // x 一次读 16B
            float s=srow[blk];
            acc += s * ((float)((int)(v&0xF)-8)*xv.x + (float)((int)((v>>4)&0xF)-8)*xv.y
                      + (float)((int)((v>>8)&0xF)-8)*xv.z + (float)((int)((v>>12)&0xF)-8)*xv.w);
        }
        for(int o=16;o;o>>=1) acc+=__shfl_down_sync(0xffffffffu,acc,o);
        if(!lane) y[r]=acc;
    }
}
"""


def compile_ptx(src: str, name: str) -> bytes:
    err, prog = nvrtc.nvrtcCreateProgram(src.encode(), f"{name}.cu".encode(), 0, [], [])
    opts = [b"--gpu-architecture=compute_86", b"-default-device",
            f"--include-path={INCLUDE}".encode()]
    err, = nvrtc.nvrtcCompileProgram(prog, len(opts), opts)
    if err != nvrtc.nvrtcResult.NVRTC_SUCCESS:
        _, n = nvrtc.nvrtcGetProgramLogSize(prog)
        lb = bytearray(n); nvrtc.nvrtcGetProgramLog(prog, lb)
        raise RuntimeError(f"nvrtc {name}: {bytes(lb).decode(errors='ignore')}")
    _, size = nvrtc.nvrtcGetPTXSize(prog)
    buf = bytearray(size); nvrtc.nvrtcGetPTX(prog, buf)
    nvrtc.nvrtcDestroyProgram(prog)
    return bytes(buf)


def load(ptx, name):
    err, mod = cu.cuModuleLoadData(ptx)
    err, fn = cu.cuModuleGetFunction(mod, name)
    assert err == cu.CUresult.CUDA_SUCCESS, (name, err)
    return fn


def launch(fn, grid, block, vals, types):
    err, = cu.cuLaunchKernel(fn, grid, 1, 1, block, 1, 1, 0, 0, (tuple(vals), tuple(types)), 0)
    assert err == cu.CUresult.CUDA_SUCCESS, err


def bench(fn, grid, block, vals, types, reps, nbytes):
    for _ in range(10):
        launch(fn, grid, block, vals, types)
    torch.cuda.synchronize()
    s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    s.record()
    for _ in range(reps):
        launch(fn, grid, block, vals, types)
    e.record(); torch.cuda.synchronize()
    ms = s.elapsed_time(e) / reps
    return ms, nbytes / (ms / 1e3) / 1e9


VP = ctypes.c_void_p
I = ctypes.c_int


def main():
    N = 8192
    nrows = N
    torch.cuda.init()
    torch.manual_seed(7)
    A = torch.randn(nrows, N, device="cuda", dtype=torch.float32)
    x = torch.randn(N, device="cuda", dtype=torch.float32) * 0.1
    y = torch.zeros(nrows, device="cuda", dtype=torch.float32)
    torch.cuda.synchronize()
    MB = nrows * N * 4

    # ---- 量化（host 侧预打包）----
    B, NB = 32, N // 32
    blocks = A.view(nrows, NB, B)
    amax = blocks.abs().amax(dim=2).clamp_min(1e-8)

    sc8 = amax / 127
    q8 = torch.round(blocks / sc8.unsqueeze(2)).clamp(-127, 127).to(torch.int8).reshape(nrows, N).contiguous()
    deq8 = (q8.view(nrows, NB, B).float() * sc8.unsqueeze(2)).reshape(nrows, N)

    d4 = amax / 7
    q4v = torch.round(blocks / d4.unsqueeze(2)).clamp(-8, 7).to(torch.int32) + 8  # 0..15
    deq4 = ((q4v - 8).float() * d4.unsqueeze(2)).reshape(nrows, N)
    lo = q4v[..., 0::2].to(torch.int32)
    hi = (q4v[..., 1::2].to(torch.int32) << 4) & 0xF0
    q4p = (lo | hi).to(torch.uint8).contiguous()  # (nrows, NB, 16)

    A16 = A.half().contiguous()
    refs = {
        "f32": A @ x,
        "f16": A16.float() @ x,
        "q8": deq8 @ x,
        "q4": deq4 @ x,
    }

    fn_f32 = load(compile_ptx(BASE_F32, "f32"), b"gemv_f32")
    fn_f16 = load(compile_ptx(BASE_F16, "f16"), b"gemv_f16")
    fn_q8 = load(compile_ptx(BASE_Q8, "q8"), b"gemv_q8")
    fn_q4 = load(compile_ptx(BASE_Q4, "q4"), b"gemv_q4")

    grid, block = 288, 256
    common = ((int(y.data_ptr()),),)
    rows_types = (I, I)

    specs = [
        ("f32", fn_f32, (int(A.data_ptr()), int(x.data_ptr()), int(y.data_ptr()), nrows, N),
         (VP, VP, VP, I, I), MB, 5, refs["f32"]),
        ("f16", fn_f16, (int(A16.data_ptr()), int(x.data_ptr()), int(y.data_ptr()), nrows, N),
         (VP, VP, VP, I, I), MB // 2, 8, refs["f16"]),
        ("q8", fn_q8, (int(q8.data_ptr()), int(sc8.float().contiguous().data_ptr()),
                       int(x.data_ptr()), int(y.data_ptr()), nrows, N),
         (VP, VP, VP, VP, I, I), nrows * N + nrows * NB * 4, 10, refs["q8"]),
        ("q4", fn_q4, (int(q4p.data_ptr()), int(d4.float().contiguous().data_ptr()),
                       int(x.data_ptr()), int(y.data_ptr()), nrows, N),
         (VP, VP, VP, VP, I, I), nrows * NB * 16 + nrows * NB * 4, 20, refs["q4"]),
    ]

    print(f"A = {nrows}x{N} (fp32 {MB/1e6:.0f} MB), sm_86, NVRTC 现场编译\n")
    print(f"{'精度':<5} {'存储MB':>8} {'耗时ms':>8} {'带宽GB/s':>9} {'8B等效tok/s':>10} {'误差':>9}")
    results = {}
    for name, fn, vals, types, nbytes, reps, ref in specs:
        y.zero_()
        launch(fn, grid, block, vals, types)
        torch.cuda.synchronize()
        rel = ((y - ref).abs() / ref.abs().clamp_min(1e-3)).max().item()
        ms, gbs = bench(fn, grid, block, vals, types, reps, nbytes)
        # 8B 模型在该精度下的体量（含 scale 开销）
        model_gb = {"f32": 32.0, "f16": 16.0, "q8": 9.0, "q4": 5.0}[name]
        tps = gbs / model_gb
        results[name] = (nbytes, ms, gbs, tps)
        print(f"{name:<5} {nbytes/1e6:8.1f} {ms:8.2f} {gbs:9.1f} {tps:10.1f} {rel:9.2e}")

    f32_ms = results["f32"][1]
    print(f"\n相对 fp32 加速: " + "  ".join(f"{n} {f32_ms/results[n][1]:.2f}x" for n in ["f16", "q8", "q4"]))

    # ---- MoE 稀疏激活：同参数总量，top-2/8 ----
    E = 8
    rows_per = nrows // E
    experts = [A[e * rows_per:(e + 1) * rows_per].contiguous() for e in range(E)]
    route = [0, 5]
    y2 = torch.zeros(rows_per, device="cuda", dtype=torch.float32)

    dense_vals = (int(A.data_ptr()), int(x.data_ptr()), int(y.data_ptr()), nrows, N)
    dense_types = (VP, VP, VP, I, I)
    _, gbs_d = bench(fn_f32, grid, block, dense_vals, dense_types, 5, MB)

    def moe_once():
        for e in route:
            vals = (int(experts[e].data_ptr()), int(x.data_ptr()), int(y2.data_ptr()), rows_per, N)
            launch(fn_f32, grid, block, vals, dense_types)

    for _ in range(3):
        moe_once()
    torch.cuda.synchronize()
    s, e_ = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    s.record()
    for _ in range(10):
        moe_once()
    e_.record(); torch.cuda.synchronize()
    ms_moe = s.elapsed_time(e_) / 10
    bytes_moe = 2 * rows_per * N * 4
    gbs_moe = bytes_moe / (ms_moe / 1e3) / 1e9

    ms_dense = results["f32"][1]
    print(f"\nMoE 稀疏激活（8 专家 top-2，只读 25% 权重）:")
    print(f"  dense : {ms_dense:6.2f} ms  {MB/1e6:5.0f} MB/次  ({gbs_d:.0f} GB/s)")
    print(f"  top-2 : {ms_moe:6.2f} ms  {bytes_moe/1e6:5.0f} MB/次  ({gbs_moe:.0f} GB/s)")
    print(f"  时间比 {ms_dense/ms_moe:.2f}x  → 同参数量下每 token 少搬 4 倍，速度潜力 ×{ms_dense/ms_moe:.1f}")
    print("\n结论：量化把字节砍 2~6 倍、MoE 把读取砍 4 倍——两者都在动除法的分子（体积），没有物理顶。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
