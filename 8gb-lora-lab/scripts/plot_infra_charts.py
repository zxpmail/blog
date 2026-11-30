# -*- coding: utf-8 -*-
"""第 3/4/5/6 篇知乎版配图（2026-11-30 补）：推理基建弧四张柱状图。

之前 1–6 篇知乎版零图；3–6 是连着四篇纯算账，各补一张正文数字的柱状图。
数字全部抄自各篇正文表格（表格本身对源日志：Ollama --verbose / nvidia-smi / kernels 实测日志），
不另跑实验。改数字先改正文表格，再改这里的 DATA。

用法：E:/work/test4/venv/Scripts/python.exe scripts/plot_infra_charts.py
  → output/fig_bench_8gb.png（第 3 篇）  output/fig_nvrtc_gemv.png（第 4 篇）
    output/fig_quant_speedup.png（第 5 篇）  output/fig_offload_tiers.png（第 6 篇）
"""
import pathlib

import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False
BLUE, ORANGE, GRAY = "#4C72B0", "#DD8452", "#9aa4b2"


def finish(fig, ax, name):
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out = OUT / name
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"saved {out.name}  {out.stat().st_size // 1024} KB")


def fig_bench_8gb():
    """第 3 篇 §二结果表：三个 Q4 模型在 8GB 卡上的生成速度与峰值显存。"""
    models = ["Qwen3-0.5B\n磁盘 522 MB", "Gemma3-4B\n磁盘 3.3 GB", "Qwen3-8B\n磁盘 5.2 GB"]
    tok_s = [264, 104, 67]
    vram = [1.9, 4.7, 6.6]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
    b = a1.bar(models, tok_s, color=BLUE, width=0.55)
    a1.bar_label(b, fontsize=11, padding=2, labels=[f"{v} tok/s" for v in tok_s])
    a1.set_ylim(0, 300); a1.set_ylabel("生成速度（tok/s）", fontsize=11)
    a1.set_title("体积涨 10 倍，速度只掉 4 倍", fontsize=12)
    b2 = a2.bar(models, vram, color=ORANGE, width=0.55)
    a2.bar_label(b2, fontsize=11, padding=2, labels=[f"{v} GB" for v in vram])
    a2.axhline(8, color=GRAY, ls="--", lw=1)
    a2.text(2.4, 8.15, "8 GB 显存", ha="right", fontsize=10, color=GRAY)
    a2.set_ylim(0, 9.5); a2.set_ylabel("推理峰值显存（GB）", fontsize=11)
    a2.set_title("8B 已占 6.6 GB——这就是上限", fontsize=12)
    finish(fig, a2, "fig_bench_8gb.png")


def fig_nvrtc_gemv():
    """第 4 篇 §三：同一道 GEMV、同一张卡，naive vs tuned 内核的带宽与等效速度。"""
    labels = ["naive\n（一个线程一行）", "tuned\n（向量化 + 共享内存 tiling）"]
    gbps = [192, 432]
    tok = ["36.9 tok/s", "83.1 tok/s"]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    b = ax.bar(labels, gbps, color=[GRAY, BLUE], width=0.5)
    # 标签放柱内（白字），避开顶部天花板虚线
    for rect, g, t in zip(b, gbps, tok):
        ax.text(rect.get_x() + rect.get_width() / 2, g - 22, f"{g} GB/s\n{t}",
                ha="center", va="top", fontsize=12, color="white", fontweight="bold")
    ax.axhline(430, color=ORANGE, ls="--", lw=1.2)
    ax.text(-0.42, 440, "纯读天花板 430 GB/s", ha="left", fontsize=10, color=ORANGE)
    ax.text(0.5, 300, "2.25×\n只改 kernel 写法", ha="center", fontsize=12, color="#333")
    ax.set_ylim(0, 520); ax.set_ylabel("有效带宽（GB/s）", fontsize=11)
    ax.set_title("装不上 CUDA Toolkit，算子照样打到天花板", fontsize=13)
    finish(fig, ax, "fig_nvrtc_gemv.png")


def fig_quant_speedup():
    """第 5 篇 §二阶梯表：字节省下的倍数（理论）vs 速度拿到的倍数（实测）。"""
    fmts = ["fp16", "q8", "q4"]
    theory = [2.0, 3.5, 6.4]
    meas = [2.0, 2.9, 3.1]
    x = range(len(fmts)); w = 0.36
    fig, ax = plt.subplots(figsize=(8, 4.2))
    b1 = ax.bar([i - w/2 for i in x], theory, w, color=GRAY, label="字节省下的倍数（理论该有的速度）")
    b2 = ax.bar([i + w/2 for i in x], meas, w, color=BLUE, label="速度拿到的倍数（实测）")
    ax.bar_label(b1, fmt="%.1f×", fontsize=11, padding=2)
    ax.bar_label(b2, fmt="%.1f×", fontsize=11, padding=2)
    ax.set_xticks(list(x), fmts, fontsize=12)
    ax.set_ylim(0, 7.5); ax.set_ylabel("相对 fp32 的加速", fontsize=11)
    ax.set_title("压缩率写在纸上，兑现率写在内核里", fontsize=13)
    ax.legend(fontsize=10, loc="upper left")
    finish(fig, ax, "fig_quant_speedup.png")


def fig_offload_tiers():
    """第 6 篇 §三三档表：五种放法的等效 tok/s（对数轴，跨两个量级）。"""
    rows = [("全卸载\npageable", 5.3), ("全卸载\npinned", 13.0), ("热缓存 90%\npageable", 36.2),
            ("热缓存 90%\n+pinned", 107.0), ("全驻显存\n（参考，塞不下）", 475)]
    labels = [r[0] for r in rows]; vals = [r[1] for r in rows]
    colors = [GRAY, GRAY, ORANGE, ORANGE, BLUE]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    b = ax.bar(labels, vals, color=colors, width=0.6)
    ax.bar_label(b, fmt="%.1f", fontsize=11, padding=2)
    ax.set_yscale("log"); ax.set_ylim(1, 1500)
    ax.set_ylabel("等效 tok/s（对数轴）", fontsize=11)
    ax.set_title("26B 塞进 8GB：5.3 → 107 → 475，墙没有消失，只是换了名字", fontsize=12)
    finish(fig, ax, "fig_offload_tiers.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    fig_bench_8gb(); fig_nvrtc_gemv(); fig_quant_speedup(); fig_offload_tiers()
