# -*- coding: utf-8 -*-
"""第 12 篇配图：文本规则表实验。

左：知识进上下文的阶梯——换写法救不了（v1→v3 指令三轮 3/4/4），换货币才救命（v4 加 3 个示范 →14），
    对照训练侧软提示 13/14。底注两条：格式（指令三种写法 0/17 → 示范 13/17 → 训练 16/17）
    和送分题口径（引用分含 3 道"手册里没有"的拒答题；只算 17 道制度题 = 17 − 报告里的政策错题数）。
右：拼接判决——同样单任务 13/14 的政策能力，权重侧拼接后 0/0（判死刑），文本侧 v4 拼接后 5/12
    （政策当输家的那个方向判流放；风格当输家的方向按人工读是 0/5，
    补实验 eval_rules_boundary 扩到 10 题 × 3 拼法后为 0/30，图上只画政策引用）。
数据源：eval_rules.txt + compose_eval2.txt + eval_controls_b.txt（运行时解析）。

用法：plot_rules.py
"""
import pathlib
import re

import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

BLOCK_RE = re.compile(
    r"=== (?P<name>[^：]+)：政策引用 (?P<cite>\d+)/(?P<n>\d+)\s+"
    r"政策格式 (?P<fmt>\d+)/(?P<fmt_n>\d+)(?P<body>.*?)(?=\n=== |\Z)", re.S)
N_POLICY = 17  # 20 题里 17 道制度题 + 3 道"手册里没有"的拒答题

BLUE, ORANGE, GRAY = "#4C72B0", "#DD8452", "#8C8C8C"


def load(*fns: str) -> dict:
    """name -> (引用/20, 格式/17, 制度题命中/17)。

    报告只打印答错的政策题（[policy✗]），制度题命中 = 17 − 错题数。
    """
    scores = {}
    for fn in fns:
        text = (ROOT / "output" / fn).read_text(encoding="utf-8")
        for m in BLOCK_RE.finditer(text):
            d = m.groupdict()
            wrong = len(re.findall(r"^\[policy✗\] Q:", d["body"], flags=re.M))
            cite, fmt, policy = int(d["cite"]), int(d["fmt"]), N_POLICY - wrong
            assert 0 <= cite - policy <= 3, (d["name"], cite, policy)  # 拒答题最多 3 分
            scores[d["name"]] = (cite, fmt, policy)
    return scores


def main() -> None:
    rules = load("eval_rules.txt")
    soft = load("compose_eval2.txt", "eval_controls_b.txt")

    # 左：阶梯
    ladder = [
        ("base\n无规则", rules["base（无规则）"][0], GRAY),
        ("v1 指令\n弃答不限域", rules["v1 文本P"][0], BLUE),
        ("v2 指令\n弃答限定域", rules["v2 文本P"][0], BLUE),
        ("v3 指令\n+格式例句", rules["v3 文本P"][0], BLUE),
        ("v4 指令\n+3 个示范", rules["v4 文本P+fewshot"][0], ORANGE),
        ("训练\n软提示 P", soft["朴素 P"][0], "#55A868"),
        ("训练\n软提示 Pr40", soft["Pr40"][0], "#55A868"),
    ]
    # 右：拼接（政策引用，/20）
    comp = [
        ("单任务", soft["朴素 P"][0], rules["v4 文本P+fewshot"][0]),
        ("P|S\n（政策在前）", soft["朴素 P|S"][0], rules["v4 文本P|S"][0]),
        ("S|P\n（风格在前）", soft["朴素 S|P"][0], rules["v4 文本S|P"][0]),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6),
                                   gridspec_kw={"width_ratios": [1.25, 1]})

    labs = [x[0] for x in ladder]
    vals = [x[1] for x in ladder]
    cols = [x[2] for x in ladder]
    bars = ax1.bar(range(len(ladder)), vals, color=cols, width=0.62)
    for b, v in zip(bars, vals):
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.35, str(v),
                 ha="center", fontsize=10, fontweight="bold")
    ax1.set_xticks(range(len(ladder)))
    ax1.set_xticklabels(labs, fontsize=8.5)
    ax1.set_ylabel("政策引用命中（/20）")
    ax1.set_title("知识进上下文：换写法救不了，换货币才救命", fontsize=11.5)
    ax1.set_ylim(0, 17.5)
    ax1.text(0.5, 16.6, "格式：指令三种写法 0/17 → 示范 13/17 → 训练 16/17",
             fontsize=9, color="#444444")
    instr = "/".join(str(rules[k][2]) for k in ("v1 文本P", "v2 文本P", "v3 文本P"))
    ax1.text(0.5, 15.3,
             f"引用含 3 道「手册里没有」的送分题；只算 17 道制度题："
             f"指令 {instr}、示范 {rules['v4 文本P+fewshot'][2]}、"
             f"训练 {soft['朴素 P'][2]}/{soft['Pr40'][2]}",
             fontsize=8.3, color="#444444")

    x = range(len(comp))
    w = 0.36
    v_w = [c[1] for c in comp]
    v_t = [c[2] for c in comp]
    b1 = ax2.bar([i - w / 2 for i in x], v_w, w, label="权重侧（软提示，13 单任务）",
                 color=BLUE)
    b2 = ax2.bar([i + w / 2 for i in x], v_t, w, label="文本侧（规则表 v4，14 单任务）",
                 color=ORANGE)
    for bars in (b1, b2):
        for b in bars:
            ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.35,
                     str(int(b.get_height())), ha="center", fontsize=10,
                     fontweight="bold")
    ax2.set_xticks(list(x))
    ax2.set_xticklabels([c[0] for c in comp], fontsize=9)
    ax2.set_ylabel("政策引用命中（/20）")
    ax2.set_title("拼接：权重侧判死刑，文本侧一个方向改判流放", fontsize=11.5)
    ax2.set_ylim(0, 17.5)
    ax2.legend(fontsize=9, loc="upper center", ncol=2, framealpha=0.9)
    ax2.text(0.98, 0.79, "此处文本侧输的是风格：5 道全被答成手册引用\n"
             "（人工读 0/5；补实验 10 题 × 3 拼法 0/30）",
             fontsize=8.5, color="#8C8C8C", ha="right", va="center",
             transform=ax2.transAxes)

    fig.suptitle("规则表实验：20 题判分与软提示同一套口径（单次贪心，n=20）",
                 fontsize=12.5, y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out = ROOT / "output" / "fig_rules.png"
    fig.savefig(out, dpi=160)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
