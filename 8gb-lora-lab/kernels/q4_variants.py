# -*- coding: utf-8 -*-
"""q4 内核变体对比：不同加载粒度谁最会搬 4bit 数据。"""
import ctypes, torch
from cuda.bindings import nvrtc
from cuda.bindings import driver as cu

INCLUDE = "E:/work/test4/cuda-assembled/include"

# A: 4 字节/4lane（当前版）
K_A = r"""
extern "C" __global__ void q4a(const unsigned char* __restrict__ A, const float* __restrict__ S,
                               const float* __restrict__ x, float* __restrict__ y, int nrows, int N) {
    const int B=32, NB=N/B;
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31, nwarps=(gridDim.x*blockDim.x)>>5;
    int g=lane&3;
    for (int r=wid;r<nrows;r+=nwarps){
        const unsigned char* row=A+(size_t)r*(NB*16); const float* srow=S+(size_t)r*NB; float acc=0.f;
        for(int b=0;b<NB;b+=8){ int blk=b+(lane>>2); if(blk>=NB) break;
            unsigned int v=*(const unsigned int*)(row+(size_t)blk*16+g*4);
            const float* xb=x+blk*B+g*8; float s=srow[blk],bs=0.f;
            #pragma unroll
            for(int j=0;j<8;j++) bs+=(float)((int)((v>>(4*j))&0xF)-8)*xb[j];
            acc+=s*bs; }
        for(int o=16;o;o>>=1) acc+=__shfl_down_sync(0xffffffffu,acc,o);
        if(!lane) y[r]=acc; }
}
"""
# B: 16 字节整块/1lane（uint4，最宽加载）
K_B = r"""
extern "C" __global__ void q4b(const unsigned char* __restrict__ A, const float* __restrict__ S,
                               const float* __restrict__ x, float* __restrict__ y, int nrows, int N) {
    const int B=32, NB=N/B;
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31, nwarps=(gridDim.x*blockDim.x)>>5;
    for (int r=wid;r<nrows;r+=nwarps){
        const unsigned char* row=A+(size_t)r*(NB*16); const float* srow=S+(size_t)r*NB; float acc=0.f;
        for(int b=0;b<NB;b+=32){ int blk=b+lane; if(blk>=NB) break;
            uint4 v=*(const uint4*)(row+(size_t)blk*16);   // 16B = 32 个半字节
            unsigned int w[4]={v.x,v.y,v.z,v.w};
            const float* xb=x+blk*B; float s=srow[blk],bs=0.f;
            #pragma unroll
            for(int j=0;j<32;j++) bs+=(float)((int)((w[j>>3]>>((j&7)*4))&0xF)-8)*xb[j];
            acc+=s*bs; }
        for(int o=16;o;o>>=1) acc+=__shfl_down_sync(0xffffffffu,acc,o);
        if(!lane) y[r]=acc; }
}
"""
# D: 2B/8lane + float4 读 x
K_D = r"""
extern "C" __global__ void q4d(const unsigned char* __restrict__ A, const float* __restrict__ S,
                               const float* __restrict__ x, float* __restrict__ y, int nrows, int N) {
    const int B=32, NB=N/B;
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31, nwarps=(gridDim.x*blockDim.x)>>5;
    int g=lane&7;
    for (int r=wid;r<nrows;r+=nwarps){
        const unsigned char* row=A+(size_t)r*(NB*16); const float* srow=S+(size_t)r*NB; float acc=0.f;
        for(int b=0;b<NB;b+=4){ int blk=b+(lane>>3); if(blk>=NB) break;
            unsigned short v=*(const unsigned short*)(row+(size_t)blk*16+g*2);
            float4 xv=*(const float4*)(x+blk*B+g*4);
            float s=srow[blk],bs=0.f;
            bs += (float)((int)(v&0xF)-8)*xv.x + (float)((int)((v>>4)&0xF)-8)*xv.y
                + (float)((int)((v>>8)&0xF)-8)*xv.z + (float)((int)((v>>12)&0xF)-8)*xv.w;
            acc+=s*bs; }
        for(int o=16;o;o>>=1) acc+=__shfl_down_sync(0xffffffffu,acc,o);
        if(!lane) y[r]=acc; }
}
"""

# C: 2 字节/8lane
K_C = r"""
extern "C" __global__ void q4c(const unsigned char* __restrict__ A, const float* __restrict__ S,
                               const float* __restrict__ x, float* __restrict__ y, int nrows, int N) {
    const int B=32, NB=N/B;
    int wid=(blockIdx.x*blockDim.x+threadIdx.x)>>5, lane=threadIdx.x&31, nwarps=(gridDim.x*blockDim.x)>>5;
    int g=lane&7;
    for (int r=wid;r<nrows;r+=nwarps){
        const unsigned char* row=A+(size_t)r*(NB*16); const float* srow=S+(size_t)r*NB; float acc=0.f;
        for(int b=0;b<NB;b+=4){ int blk=b+(lane>>3); if(blk>=NB) break;
            unsigned short v=*(const unsigned short*)(row+(size_t)blk*16+g*2);
            const float* xb=x+blk*B+g*4; float s=srow[blk],bs=0.f;
            #pragma unroll
            for(int j=0;j<4;j++) bs+=(float)((int)((v>>(4*j))&0xF)-8)*xb[j];
            acc+=s*bs; }
        for(int o=16;o;o>>=1) acc+=__shfl_down_sync(0xffffffffu,acc,o);
        if(!lane) y[r]=acc; }
}
"""


def compile_ptx(src, name):
    err, prog = nvrtc.nvrtcCreateProgram(src.encode(), f"{name}.cu".encode(), 0, [], [])
    opts = [b"--gpu-architecture=compute_86", b"-default-device", f"--include-path={INCLUDE}".encode()]
    err, = nvrtc.nvrtcCompileProgram(prog, len(opts), opts)
    if err != nvrtc.nvrtcResult.NVRTC_SUCCESS:
        _, n = nvrtc.nvrtcGetProgramLogSize(prog); lb = bytearray(n); nvrtc.nvrtcGetProgramLog(prog, lb)
        raise RuntimeError(bytes(lb).decode(errors="ignore"))
    _, size = nvrtc.nvrtcGetPTXSize(prog); buf = bytearray(size); nvrtc.nvrtcGetPTX(prog, buf)
    nvrtc.nvrtcDestroyProgram(prog); return bytes(buf)


def load(ptx, name):
    err, mod = cu.cuModuleLoadData(ptx); err, fn = cu.cuModuleGetFunction(mod, name)
    assert err == cu.CUresult.CUDA_SUCCESS, (name, err); return fn


def run(fn, grid, block, vals, types, reps, nbytes):
    for _ in range(10):
        cu.cuLaunchKernel(fn, grid, 1, 1, block, 1, 1, 0, 0, (tuple(vals), tuple(types)), 0)
    torch.cuda.synchronize()
    s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
    s.record()
    for _ in range(reps):
        cu.cuLaunchKernel(fn, grid, 1, 1, block, 1, 1, 0, 0, (tuple(vals), tuple(types)), 0)
    e.record(); torch.cuda.synchronize()
    ms = s.elapsed_time(e) / reps
    return ms, nbytes / (ms / 1e3) / 1e9


VP, I = ctypes.c_void_p, ctypes.c_int
N = nrows = 8192
torch.manual_seed(7)
A = torch.randn(nrows, N, device="cuda", dtype=torch.float32)
x = torch.randn(N, device="cuda", dtype=torch.float32) * 0.1
y = torch.zeros(nrows, device="cuda", dtype=torch.float32)
torch.cuda.synchronize()

B, NB = 32, N // 32
blocks = A.view(nrows, NB, B)
amax = blocks.abs().amax(dim=2).clamp_min(1e-8)
d4 = amax / 7
q4v = torch.round(blocks / d4.unsqueeze(2)).clamp(-8, 7).to(torch.int32) + 8
deq4 = ((q4v - 8).float() * d4.unsqueeze(2)).reshape(nrows, N)
lo = q4v[..., 0::2].to(torch.int32); hi = (q4v[..., 1::2].to(torch.int32) << 4) & 0xF0
q4p = (lo | hi).to(torch.uint8).contiguous()
sc = d4.float().contiguous()
ref = deq4 @ x
nbytes = nrows * NB * 16 + nrows * NB * 4

for tag, src, fnname in [("A 4B/4lane", K_A, b"q4a"), ("B uint4/block", K_B, b"q4b"), ("C 2B/8lane", K_C, b"q4c"), ("D C+float4x", K_D, b"q4d")]:
    fn = load(compile_ptx(src, tag[0]), fnname)
    y.zero_()
    cu.cuLaunchKernel(fn, 288, 1, 1, 256, 1, 1, 0, 0,
                      ((int(q4p.data_ptr()), int(sc.data_ptr()), int(x.data_ptr()), int(y.data_ptr()), nrows, N),
                       (VP, VP, VP, VP, I, I)), 0)
    torch.cuda.synchronize()
    rel = ((y - ref).abs() / ref.abs().clamp_min(1e-3)).max().item()
    ms, gbs = run(fn, 288, 256,
                  (int(q4p.data_ptr()), int(sc.data_ptr()), int(x.data_ptr()), int(y.data_ptr()), nrows, N),
                  (VP, VP, VP, VP, I, I), 20, nbytes)
    print(f"{tag:<15} {ms:6.2f} ms  {gbs:7.1f} GB/s  err {rel:.1e}")
