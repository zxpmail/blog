# -*- coding: utf-8 -*-
"""卸载模拟：26B ~2-bit MoE（7.26GB，IQ2 同档）住在 64GB 内存里，活跃专家按需经 PCIe 搬进 8GB 显存。
三场景：全卸载（每 token 全拷）/ 热缓存（LRU 40 专家 + Zipf 路由）/ 全驻显存（参考上限）。
本机：PCIe 3.0 x16（理论 15.75 GB/s）、RAM 64GB、VRAM 8GB。
"""
import random
import sys
import time
from collections import OrderedDict

import torch

PAGEABLE = "--pageable" in sys.argv   # 默认 pinned 专家库；--pageable 复现普通内存版本

E, TOPK = 64, 8                      # 64 专家，每 token 激活 8 个（26B top-8 的典型比例）
TOTAL_BYTES = 7_260_000_000          # 26B × 0.28 B/参数（≈2.2 bit，IQ2 同档含缩放开销）
PER = TOTAL_BYTES // E               # 每个专家 ~113.4 MB
ACTIVE_BYTES = PER * TOPK            # 每 token 活跃权重 ~0.91 GB
CACHE_SLOTS = 40                     # 显存里能放下的专家槽位（~4.5GB）
COMPUTE_MS = 2.1                     # 活跃部分在 448 GB/s 下的 GEMV 时间参考

torch.cuda.init()


def gb(x):
    return x / 1e9


# ---------- 1. H2D 带宽：pinned vs pageable ----------
print(f"PCIe: gen3 x16（理论 15.75 GB/s）  RAM 64GB  VRAM 8GB")
print(f"模型: 26B ~2-bit = {gb(TOTAL_BYTES):.2f} GB / {E} 专家 × {PER/1e6:.1f} MB；每 token 活跃 {TOPK} 个 = {gb(ACTIVE_BYTES):.2f} GB\n")

SIZE = 512 * 1024 * 1024
page = torch.empty(SIZE, dtype=torch.uint8)
pinned = None
try:
    pinned = torch.empty(SIZE, dtype=torch.uint8, pin_memory=True)
except RuntimeError:
    print("(pinned 分配失败，跳过 pinned 测试)")
gpu_buf = torch.empty(SIZE, dtype=torch.uint8, device="cuda")


def h2d_bw(src, reps=10):
    for _ in range(2):
        gpu_buf.copy_(src)
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(reps):
        gpu_buf.copy_(src)
    torch.cuda.synchronize()
    return SIZE * reps / (time.perf_counter() - t0) / 1e9


bw_page = h2d_bw(page)
print(f"H2D pageable : {bw_page:5.1f} GB/s")
if pinned is not None:
    bw_pin = h2d_bw(pinned)
    print(f"H2D pinned   : {bw_pin:5.1f} GB/s")
else:
    bw_pin = bw_page

# ---------- 2. 专家库：7.26GB 放内存 ----------
t0 = time.perf_counter()
bank = torch.empty(TOTAL_BYTES, dtype=torch.uint8, pin_memory=not PAGEABLE)   # 默认 pinned 专家库
kind = "pageable" if PAGEABLE else "pinned"
print(f"\n专家库分配: {gb(TOTAL_BYTES):.1f} GB ({kind}) 于 {time.perf_counter()-t0:.1f}s（RAM 63.9GB 装得下）")
stage = torch.empty(PER, dtype=torch.uint8, device="cuda")  # 显存内一个搬运槽


def copy_expert(e):
    slice_ = bank.narrow(0, e * PER, PER)
    stage.copy_(slice_)
    torch.cuda.synchronize()


# ---------- 3. 场景 A：全卸载，每 token 都拷活跃专家 ----------
route = list(range(TOPK))            # 固定热门路由（最坏情况：每次全 miss）
for _ in range(2):
    for e in route:
        copy_expert(e)
t0 = time.perf_counter()
TOK_A = 10
for _ in range(TOK_A):
    for e in route:
        copy_expert(e)
ms_a = (time.perf_counter() - t0) / TOK_A * 1000
tps_a = 1000.0 / (ms_a + COMPUTE_MS)
print(f"\n场景A 全卸载（每 token 全拷 {gb(ACTIVE_BYTES):.2f} GB）: {ms_a:6.1f} ms/token → {tps_a:5.1f} tok/s")

# ---------- 4. 场景 B：热缓存 LRU（40/64 槽位，Zipf 路由） ----------
random.seed(42)
weights = [1.0 / ((i + 1) ** 1.2) for i in range(E)]
lru = OrderedDict()
hits = miss = 0
total_copy_bytes = 0
t_copies = 0.0
TOK_B, WARM = 90, 15

t0 = time.perf_counter()
for tok in range(TOK_B):
    chosen = random.choices(range(E), weights=weights, k=TOPK)
    for e in chosen:
        if e in lru:
            lru.move_to_end(e)
            if tok >= WARM:
                hits += 1
            continue
        if tok >= WARM:
            miss += 1
        c0 = time.perf_counter()
        copy_expert(e)               # 实测 miss 的拷贝时间
        if tok >= WARM:
            t_copies += time.perf_counter() - c0
            total_copy_bytes += PER
        lru[e] = True
        if len(lru) > CACHE_SLOTS:
            lru.popitem(last=False)
wall = time.perf_counter() - t0

n_tok = TOK_B - WARM
hit_rate = hits / (hits + miss) if hits + miss else 0
ms_b = (t_copies / n_tok) * 1000
tps_b = 1000.0 / (ms_b + COMPUTE_MS)
print(f"场景B 热缓存 LRU({CACHE_SLOTS}/{E}) + Zipf: 命中率 {hit_rate:4.1%}，"
      f"平均 miss 拷贝 {total_copy_bytes/n_tok/1e6:5.0f} MB/token → {ms_b:5.1f} ms/token → {tps_b:5.1f} tok/s")

# ---------- 5. 场景 C：全驻显存（参考上限，实际塞不下） ----------
big = torch.empty(int(ACTIVE_BYTES // 4), dtype=torch.float32, device="cuda")
for _ in range(3):
    big.sum()
torch.cuda.synchronize()
s, e_ = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
s.record()
for _ in range(10):
    big.sum()
e_.record()
torch.cuda.synchronize()
ms_c = s.elapsed_time(e_) / 10
tps_c = 1000.0 / ms_c
print(f"场景C 全驻显存（{gb(ACTIVE_BYTES):.2f} GB 纯读）      : {ms_c:6.1f} ms/token → {tps_c:5.0f} tok/s  [实际塞不下，参考上限]")

# ---------- 汇总 ----------
print(f"""
============================================================
 26B ~2-bit MoE 在「8GB 显存 + 64GB 内存 + PCIe3 x16」上的三档:
   全卸载（每次换页）    ~{tps_a:5.1f} tok/s
   热缓存 LRU + Zipf     ~{tps_b:5.1f} tok/s   （命中率 {hit_rate:.0%}）
   全驻显存（不可能）    ~{tps_c:5.0f} tok/s
 墙在哪里: H2D {bw_page:.1f} GB/s(pageable) / {bw_pin:.1f}(pinned) vs 显存 448
============================================================""")
