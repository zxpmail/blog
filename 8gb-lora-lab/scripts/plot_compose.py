# -*- coding: utf-8 -*-
"""第 10 篇配图：朴素 vs 前缀鲁棒软提示的八配置组合评测（政策侧两项指标）。

八配置 = 朴素 P/S/P|S/S|P + 鲁棒 Pr/Sr/Pr|Sr/Sr|Pr；每配置两根柱：
  引用命中（/20，找对条款）  格式命中（/17，「标题」（第N条） 结构）
风格侧两把量规都失效（v1 标记词 0/5 漏判、v2 结构 5/5 全放过），不入图，
答案全文在报告里人工复核。
数据源：output/compose_eval2.txt（运行时解析，不手抄数字）

用法：plot_compose.py [报告路径]
"""
import pathlib
import re
import sys

import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

LINE_RE = re.compile(
    r"=== (?P<name>[^：]+)：政策引用 (?P<cite>\d+)/(?P<n>\d+)\s+"
    r"政策格式 (?P<fmt>\d+)/(?P<fmt_n>\d+)\s+风格v1 (?P<v1>\d+)/5\s+风格v2 (?P<v2>\d+)/5")

CONFIGS = ["朴素 P", "朴素 S", "朴素 P|S", "朴素 S|P",
           "鲁棒 Pr", "鲁棒 Sr", "鲁棒 Pr|Sr", "鲁棒 Sr|Pr"]
LABELS = ["P", "S", "P|S", "S|P", "Pr", "Sr", "Pr|Sr", "Sr|Pr"]


def parse(path: pathlib.Path) -> dict:
    scores = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = LINE_RE.match(line)
        if m:
            d = m.groupdict()
            scores[d["name"]] = (int(d["cite"]), int(d["n"]), int(d["fmt"]),
                                 int(d["fmt_n"]), int(d["v1"]), int(d["v2"]))
    return scores


def main() -> None:
    report = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "compose_eval2.txt"
    sc = parse(report)
    missing = [c for c in CONFIGS if c not in sc]
    assert not missing, f"报告缺配置: {missing}"
    for k, v in sc.items():
        print(k, f"引用 {v[0]}/{v[1]}  格式 {v[2]}/{v[3]}  风格v1 {v[4]}/5  风格v2 {v[5]}/5")
    n_cite = sc["朴素 P"][1]
    n_fmt = sc["朴素 P"][3]
    cite = [sc[c][0] for c in CONFIGS]
    fmt = [sc[c][2] for c in CONFIGS]

    x = np.arange(len(CONFIGS))
    w = 0.38
    fig, ax = plt.subplots(figsize=(11, 4.4))
    ax.axvspan(-0.5, 3.5, color="#F3F6FB", zorder=0)
    b1 = ax.bar(x - w/2, cite, w, label=f"引用命中（找对条款，满分 {n_cite}）",
                color="#4C72B0", zorder=2)
    b2 = ax.bar(x + w/2, fmt, w, label=f"格式命中（「标题」（第N条），满分 {n_fmt}）",
                color="#DD8452", zorder=2)
    ax.bar_label(b1, fontsize=10, padding=1)
    ax.bar_label(b2, fontsize=10, padding=1)
    ax.set_xticks(x, LABELS, fontsize=11)
    ax.set_ylim(0, 22.5)
    ax.set_ylabel("命中数", fontsize=11)
    ax.text(1.5, 21.3, "朴素训练：提示永远在位置 0", ha="center", fontsize=11, color="#2F4B7C")
    ax.text(5.5, 21.3, "前缀鲁棒训练（CSPD 的稳定化手段）", ha="center", fontsize=11, color="#B3502A")
    ax.axvline(3.5, color="#999999", lw=1, ls="--")
    ax.set_title("前缀鲁棒训练没有解开拼接殖民：朴素 vs 鲁棒八配置（政策提示各 20 轮）", fontsize=13)
    ax.legend(fontsize=10, loc="upper right", bbox_to_anchor=(1.0, 0.93))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out = ROOT / "output" / "fig_compose.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
