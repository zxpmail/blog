# -*- coding: utf-8 -*-
"""第 10 篇配图 2：对照实验——单任务分数 vs 拼接后分数（四个政策提示）。

P（TEXT 初始化 20ep）/ P-xavier（随机初始化 20ep）/ Pr（鲁棒+随机 20ep）/ Pr40（鲁棒+随机 40ep）
每提示两柱：单任务引用命中（/20）、与风格提示拼接后的引用命中（/20，取两序最大）。
数据源：compose_eval2.txt + eval_controls_a.txt + eval_controls_b.txt（运行时解析）

用法：plot_controls.py
"""
import pathlib
import re

import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

LINE_RE = re.compile(
    r"=== (?P<name>[^：]+)：政策引用 (?P<cite>\d+)/(?P<n>\d+)\s+"
    r"政策格式 (?P<fmt>\d+)/(?P<fmt_n>\d+)")

SOURCES = ["compose_eval2.txt", "eval_controls_a.txt", "eval_controls_b.txt"]
# (标签, 单任务配置名, 拼接配置名 A, 拼接配置名 B)
ROWS = [
    ("P\nTEXT 初始化\n20 轮", "朴素 P", "朴素 P|S", "朴素 S|P"),
    ("P-xavier\n随机初始化\n20 轮", "P-xavier", "P-xavier|S", "S|P-xavier"),
    ("Pr\n随机初始化+鲁棒\n20 轮", "鲁棒 Pr", "鲁棒 Pr|Sr", "鲁棒 Sr|Pr"),
    ("Pr40\n随机初始化+鲁棒\n40 轮", "Pr40", "Pr40|Sr", "Sr|Pr40"),
]


def load() -> dict:
    scores = {}
    for fn in SOURCES:
        p = ROOT / "output" / fn
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            m = LINE_RE.match(line)
            if m:
                d = m.groupdict()
                scores[d["name"]] = int(d["cite"])
    return scores


def main() -> None:
    sc = load()
    missing = [n for _, a, b, c in ROWS for n in (a, b, c) if n not in sc]
    assert not missing, f"报告缺配置: {missing}"
    single = [sc[a] for _, a, _, _ in ROWS]
    concat = [max(sc[b], sc[c]) for _, _, b, c in ROWS]
    for (lab, a, b, c), s, k in zip(ROWS, single, concat):
        print(f"{lab.splitlines()[0]:10s} 单任务 {s}/20   拼接 {sc[b]}/20 与 {sc[c]}/20")

    x = range(len(ROWS))
    w = 0.38
    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    b1 = ax.bar([i - w/2 for i in x], single, w, label="单任务：政策引用命中（/20）",
                color="#4C72B0")
    b2 = ax.bar([i + w/2 for i in x], concat, w, label="与风格提示拼接后：政策引用命中（/20，两序取大）",
                color="#DD8452")
    ax.bar_label(b1, fontsize=11, padding=2)
    ax.bar_label(b2, fontsize=11, padding=2)
    ax.set_xticks(list(x), [r[0] for r in ROWS], fontsize=10)
    ax.set_ylim(0, 20)
    ax.set_ylabel("命中数", fontsize=11)
    ax.set_title("单任务分数能从 4 追到 14，拼接后始终是 0", fontsize=13)
    ax.legend(fontsize=10, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out = ROOT / "output" / "fig_compose_controls.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
