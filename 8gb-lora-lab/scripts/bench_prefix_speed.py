# -*- coding: utf-8 -*-
"""坐实 Pr-sv "向量前置 epoch 慢一倍" 的 WDDM 超售回退假设。

背景（RESUME 11-30）：文本前置 97~122 s/epoch、向量前置 212 s/epoch（约 2 倍），
但 6 步微基准只差 30~45%；两模式 max_memory_allocated 9.05 / 9.63 GB 都超过
物理显存 8.00 GB——Windows WDDM 在超限时静默回退共享系统内存。怀疑：向量前置
序列更长 → 超售更多 → 回退惩罚随步数累积，epoch 级才放大到 2 倍。

实验：batch ∈ {4（超售复现）、2（预期峰值落回物理内）} × 模式 {text, vector}，
每配置 warmup 2 步 + 计时 63 步（= 一个 epoch 的训练批数），按 10 步分窗看趋势；
记录 max_memory_allocated / reserved，旁路 nvidia-smi 采温度/SM 时钟/功耗排除
热降频。batch4 先 text 后 vector、batch2 先 vector 后 text（顺序对冲）。

判定：
- batch2 比值 ≈ 纯序列长度差（~1.0~1.2）且各窗口平稳，batch4 比值随窗口上升
  → WDDM 假设成立（超售回退且累积）；
- 各 batch 比值平稳且相近 → 慢在序列更长本身，假设不成立；
- batch4 比值平稳 ~1.35 但 epoch 是 2 倍 → 63 步内看不到累积，问题在更长
  尺度（碎片/val/系统内存争用），照实记。

用法：PYTHONUTF8=1 venv/Scripts/python.exe scripts/bench_prefix_speed.py [steps=63]
日志：tmp/bench_prefix_speed.log
"""
import pathlib
import random
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import torch
from safetensors.torch import load_file
from transformers import AutoModelForCausalLM, AutoTokenizer

from train_softprompt_robust import (
    NUM_VIRTUAL_TOKENS, forward_batch, render, sample_prefix, set_seed,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
DATA = ROOT / "data" / "company_policy_sft.json"
# Pr-sv 当时用的前置向量 = Sr（style-softprompt-robust）的 W
PREFIX_W = ROOT / "output" / "style-softprompt-robust" / "prompt_embeddings.safetensors"


class GpuMonitor:
    """每 5s 采一次温度/SM 时钟/功耗，按配置分段汇总，排除热降频混淆。"""

    def __init__(self, interval: float = 5.0):
        self.interval = interval
        self.samples: list[tuple[float, float, float, float]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self._stop.is_set():
            try:
                out = subprocess.run(
                    ["nvidia-smi",
                     "--query-gpu=temperature.gpu,clocks.sm,power.draw",
                     "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=10)
                t, c, p = [x.strip() for x in out.stdout.strip().splitlines()[0].split(",")]
                self.samples.append((time.time(), float(t), float(c), float(p)))
            except Exception:
                pass
            self._stop.wait(self.interval)

    def start(self):
        self.samples.clear()
        self._thread.start()

    def stop_summary(self) -> str:
        self._stop.set()
        self._thread.join(timeout=15)
        if not self.samples:
            return "gpu=无采样"
        temps = [s[1] for s in self.samples]
        clks = [s[2] for s in self.samples]
        pows = [s[3] for s in self.samples]
        return (f"gpu temp {min(temps):.0f}~{max(temps):.0f}C "
                f"sm {min(clks):.0f}~{max(clks):.0f}MHz "
                f"power {min(pows):.0f}~{max(pows):.0f}W")


def mean_seqlen(tok, emb_layer, rows, other_rows, mode: str, prefix_W, n: int = 40):
    """两种模式的平均序列长度（token），解释与序列成正比的基线比值。"""
    rng = random.Random(0)
    lens = []
    for item in rows[:n]:
        chat = render(tok, item["instruction"], item["output"])
        n_prompt = render(tok, item["instruction"], None)
        if rng.random() < 0.5:
            if mode == "vector":
                n_pref = prefix_W.shape[0]
            else:
                n_pref = len(sample_prefix(other_rows, tok, rng,
                                           exclude=item["instruction"]))
        else:
            n_pref = 0
        lens.append(n_pref + NUM_VIRTUAL_TOKENS + len(chat))
    return sum(lens) / len(lens)


def time_config(model, emb_layer, tok, rows, other_rows, W, device,
                mode: str, batch: int, prefix_W, steps: int):
    """warmup 2 步（不计、之后 reset peak）→ 计时 steps 步 fwd+bwd。
    每步 torch.cuda.synchronize 夹表；W.grad 手动清（不跑 optimizer，
    AdamW 步在 256×1024 上 <1ms，对结论无影响）。"""
    pw = prefix_W if mode == "vector" else None
    rng = random.Random(123)

    def pick(i):
        return [rows[(i * batch + k) % len(rows)] for k in range(batch)]

    for i in range(2):
        out = forward_batch(model, emb_layer, tok, pick(i), other_rows, W,
                            device, rng, train=True, prefix_W=pw)
        out.loss.backward()
        W.grad = None
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()

    times = []
    for i in range(steps):
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        out = forward_batch(model, emb_layer, tok, pick(i), other_rows, W,
                            device, rng, train=True, prefix_W=pw)
        out.loss.backward()
        torch.cuda.synchronize()
        times.append(time.perf_counter() - t0)
        W.grad = None

    return (times,
            torch.cuda.max_memory_allocated() / 1024**3,
            torch.cuda.max_memory_reserved() / 1024**3)


def win(xs, a, b):
    seg = xs[a:b]
    return sum(seg) / len(seg)


def main():
    steps = int(sys.argv[1]) if len(sys.argv) > 1 else 63

    set_seed(42)
    device = "cuda"
    physical = torch.cuda.get_device_properties(0).total_memory / 1024**3
    print(f"物理显存 {physical:.2f} GB；计时 {steps} 步/配置（= 1 epoch 批数），"
          f"warmup 2 步不计", flush=True)

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to(device)
    model.config.use_cache = False
    for p in model.parameters():
        p.requires_grad_(False)
    emb_layer = model.get_input_embeddings()

    import json
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    # 文本前置源与 Pr 原始训练一致（style_sft 跨领域），只影响前缀 token 分布
    other_rows = json.loads((ROOT / "data" / "style_sft.json").read_text(encoding="utf-8"))
    prefix_W = load_file(str(PREFIX_W))["prompt_embeddings"].to(device)
    prefix_W.requires_grad_(False)

    W = torch.empty(NUM_VIRTUAL_TOKENS, emb_layer.weight.shape[1],
                    device=device, dtype=torch.float32)
    torch.nn.init.xavier_normal_(W)
    W.requires_grad_(True)

    print("平均序列长度（40 样本推算）：", flush=True)
    for mode in ("text", "vector"):
        L = mean_seqlen(tok, emb_layer, rows, other_rows, mode, prefix_W)
        print(f"  {mode}: {L:.0f} tokens", flush=True)

    mon = GpuMonitor()
    mon.start()

    # 顺序对冲：batch4 text→vector，batch2 vector→text（防热/时钟漂移偏置）
    configs = [("text", 4), ("vector", 4), ("vector", 2), ("text", 2)]
    results = {}
    for mode, batch in configs:
        times, alloc, resid = time_config(
            model, emb_layer, tok, rows, other_rows, W, device,
            mode, batch, prefix_W, steps)
        results[(mode, batch)] = (times, alloc, resid)
        n = len(times)
        print(f"{mode:6s} b={batch}  mean={sum(times)/n:.3f}s  "
              f"win[1-10]={win(times,0,10):.3f}  "
              f"[{n//2-5}-{n//2+5}]={win(times,n//2-5,n//2+5):.3f}  "
              f"[{n-10}-{n}]={win(times,n-10,n):.3f}  "
              f"alloc={alloc:.2f}G resid={resid:.2f}G", flush=True)
        # 分段 GPU 状态：取该配置末尾 8 个采样，看温度/时钟是否漂移
        if mon.samples:
            last = mon.samples[-8:]
            temps = [s[1] for s in last]
            clks = [s[2] for s in last]
            pows = [s[3] for s in last]
            print(f"       最近8采样 temp {min(temps):.0f}~{max(temps):.0f}C "
                  f"sm {min(clks):.0f}~{max(clks):.0f}MHz "
                  f"power {min(pows):.0f}~{max(pows):.0f}W", flush=True)

    print("\n=== 汇总：vector/text 比值 ===", flush=True)
    for batch in (4, 2):
        t = results[("text", batch)][0]
        v = results[("vector", batch)][0]
        rt, rv = sum(t)/len(t), sum(v)/len(v)
        early = win(v, 0, 10) / win(t, 0, 10)
        late = win(v, len(v)-10, len(v)) / win(t, len(t)-10, len(t))
        print(f"b={batch}: text {rt:.3f}s  vector {rv:.3f}s  ratio {rv/rt:.2f}x  "
              f"| 窗口比 早期 {early:.2f}  末期 {late:.2f}", flush=True)
        ta, va = results[("text", batch)][1], results[("vector", batch)][1]
        print(f"       alloc text {ta:.2f}G / vector {va:.2f}G "
              f"({'超售' if max(ta, va) > physical else '物理内'}，物理 {physical:.2f}G)",
              flush=True)
    print(f"全程 GPU：{mon.stop_summary()}", flush=True)


if __name__ == "__main__":
    main()
