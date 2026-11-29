# -*- coding: utf-8 -*-
"""纯访存带宽微测：torch + CUDA event 计时，量 8GB 卡的读/读写天花板。
对应文章《8GB 显卡能跑多大模型？》第三节。输出存 tmp/bandwidth_bench.txt。"""
import torch

DEV = "cuda"
N = 512 * 1024 * 1024      # 512M floats = 2GiB
BYTES = N * 4

a = torch.randn(N, device=DEV)
b = torch.empty_like(a)


def bench(fn, reps=10):
    for _ in range(3):
        fn()
    torch.cuda.synchronize()
    s = torch.cuda.Event(enable_timing=True)
    e = torch.cuda.Event(enable_timing=True)
    s.record()
    for _ in range(reps):
        fn()
    e.record()
    torch.cuda.synchronize()
    ms = s.elapsed_time(e) / reps
    return BYTES / (ms / 1000) / 1e9          # 单方向计数，GB/s


print(f"torch {torch.__version__}  device={torch.cuda.get_device_name(0)}")
print(f"copy (读2GiB+写2GiB): {bench(lambda: b.copy_(a)):.1f} GB/s")
print(f"add  (原地读写)     : {bench(lambda: a.add_(1.0)):.1f} GB/s")
print(f"sum  (纯读2GiB)     : {bench(lambda: a.sum()):.1f} GB/s")
print(f"标称带宽            : 448 GB/s")
del a, b
torch.cuda.empty_cache()
