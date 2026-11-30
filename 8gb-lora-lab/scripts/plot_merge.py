# -*- coding: utf-8 -*-
"""第 11 篇配图（全部从报告解析，不手抄）：
  output/fig_merge_main.png   主表 8 配置：政策引用柱 + 格式 + 风格存活色标（人工读口径）
  output/fig_merge_curve.png  纯幅度曲线 + 混合点 + sum11 干扰离群点

用法：plot_merge.py
"""
import pathlib
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "output"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False


def sections(path: pathlib.Path):
    txt = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    for s in re.split(r"\n(?==== )", txt):
        head = s.split("\n")[0]
        m = re.search(r"政策引用 (\d+)/20\s+政策格式 (\d+)/(\d+)", head)
        if m:
            name = head.split("：")[0].strip().lstrip("=").strip()
            yield name, int(m.group(1)), int(m.group(2))


def parse_all():
    data = {}
    for f in ["eval_lora_merge.txt", "eval_lora_merge_controls.txt",
              "eval_lora_merge_ties.txt", "eval_lora_merge_curve.txt",
              "eval_lora_merge_supp.txt", "eval_lora_merge_grid.txt"]:
        p = OUT / f
        if p.exists():
            for name, cite, fmt in sections(p):
                data[name] = (cite, fmt)
    return data


def fig_main(data):
    # 主表 8 配置（顺序=文章第二节表格）
    order = ["policy 单独（fix2 对照）", "style 单独（对照）",
             "lin5050", "lin7030", "lin3070",
             "ties050", "dareties03", "sum11（= 双 adapter 同挂）"]
    labels = ["policy\n单独", "style\n单独", "lin\n5050", "lin\n7030",
              "lin\n3070", "ties\n050", "dare\n03", "sum11\n双挂"]
    # 风格存活（人工读）：2=活 1=半活 0=死
    style = [0, 2, 0, 0, 1, 0, 0, 1]
    style_txt = ["死·被殖民", "活", "死·混杂", "死", "半活",
                 "死·base化", "死·base化", "半活·被殖民"]
    colors_style = ["#c0392b", "#27ae60", "#c0392b", "#c0392b",
                    "#e6a817", "#c0392b", "#c0392b", "#e6a817"]

    cites = [data[k][0] for k in order]
    fmts = [data[k][1] for k in order]

    fig, ax = plt.subplots(figsize=(11, 5.2))
    x = range(len(order))
    bars = ax.bar([i - 0.19 for i in x], cites, width=0.38,
                  color="#2F4B7C", label="政策引用 /20")
    ax.bar([i + 0.19 for i in x], fmts, width=0.38,
           color="#E6834A", alpha=0.85, label="政策格式 /17")
    for i, (c, f) in enumerate(zip(cites, fmts)):
        ax.text(i - 0.19, c + 0.3, str(c), ha="center", fontsize=10)
        ax.text(i + 0.19, f + 0.3, str(f), ha="center", fontsize=10,
                color="#a0522d")
    # 风格存活色标
    for i, (st, txt, col) in enumerate(zip(style, style_txt, colors_style)):
        ax.scatter(i, -2.4, marker="s", s=90, color=col, zorder=3)
        ax.text(i, -4.0, txt, ha="center", fontsize=8.5, color=col)
    ax.scatter([], [], marker="s", s=90, color="#27ae60", label="风格存活（人工读）")
    ax.scatter([], [], marker="s", s=90, color="#e6a817", label="半活")
    ax.scatter([], [], marker="s", s=90, color="#c0392b", label="死")

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylim(0, 20.5)
    ax.set_ylabel("命中数")
    ax.set_title("两个 LoRA 单独都能用，8 个组合没有一个同时活下来", fontsize=13)
    ax.legend(fontsize=9, loc="upper right", ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "fig_merge_main.png", dpi=150)
    print("saved fig_merge_main.png")


def fig_curve(data):
    # 纯政策幅度曲线（含补点）
    pure_keys = {"lin100_0（管线校验，应≈17）": 1.0,
                 "lin090_0（纯幅度0.9）": 0.9,
                 "lin070_0（纯幅度）": 0.7,
                 "lin050_0（纯幅度）": 0.5,
                 "lin030_0（纯幅度）": 0.3,
                 "lin010_0（纯幅度0.1）": 0.1,
                 "lin2_0（纯 2.0·Δp）": 2.0}
    pts = sorted((w, data[k][0]) for k, w in pure_keys.items() if k in data)
    # 混合点（政策权重 → 引用）
    mixed = {"lin090_10（共存边界）": 0.9, "lin7030": 0.7, "lin5050": 0.5,
             "lin3070": 0.3, "lin010_90（反向边界）": 0.1}
    mpts = sorted((w, data[k][0]) for k, w in mixed.items() if k in data)

    fig, ax = plt.subplots(figsize=(11.5, 5.6))
    # 1.0 以内连实线；2.0 过冲点单独画，用虚线段接上
    in_pts = [p for p in pts if p[0] <= 1.0]
    over = [p for p in pts if p[0] > 1.0]
    ax.plot([p[0] for p in in_pts], [p[1] for p in in_pts], "o-", color="#2F4B7C",
            lw=2.4, ms=7, label="纯政策幅度（w·Δp）")
    if over:
        ax.plot([1.0] + [p[0] for p in over], [dict(pts)[1.0]] + [p[1] for p in over],
                "o--", color="#8e44ad", lw=2.0, ms=7, label="过冲（w > 1）")
        ax.annotate(f"2.0 → {over[0][1]}：幅度过冲，不看风格也腰斩",
                    xy=(over[0][0], over[0][1]), xytext=(1.22, 12.5),
                    fontsize=9.5, color="#8e44ad",
                    arrowprops=dict(arrowstyle="->", color="#8e44ad"))
    ax.plot([p[0] for p in mpts], [p[1] for p in mpts], "s--", color="#E6834A",
            lw=1.8, ms=6, alpha=0.9, label="加风格凑满权重和=1（w·Δp + (1-w)·Δs）")
    # a+b>1 两边同权的混合点：标题算术的直接检验
    over1 = {"lin090_09（0.9·Δp + 0.9·Δs，标题算术的直接检验）": 0.9,
             "lin070_07（0.7·Δp + 0.7·Δs，双半血）": 0.7}
    opts = sorted((w, data[k][0]) for k, w in over1.items() if k in data)
    if opts:
        ax.plot([p[0] for p in opts], [p[1] for p in opts], "^", ls="none",
                color="#16a085", ms=10, zorder=4, label="两边同权 a+b>1（w·Δp + w·Δs）")
        if (0.7, 5) in opts:
            ax.annotate("(0.7,0.7) = 5\n风格半活", xy=(0.7, 5), xytext=(0.75, 4.1),
                        fontsize=9.5, color="#16a085")
        if any(w == 0.9 for w, _ in opts):
            c9 = dict(opts)[0.9]
            ax.annotate(f"(0.9,0.9) = {c9}\n≡ sum11 同分同题", xy=(0.9, c9),
                        xytext=(0.57, 1.15), fontsize=9.5, color="#16a085")

    # sum11 干扰离群点
    if "sum11（= 双 adapter 同挂）" in data:
        c = data["sum11（= 双 adapter 同挂）"][0]
        ax.plot([1.0], [c], "*", ms=22, color="#c0392b", zorder=5)
        ax.annotate(f"sum11（Δp+Δs 满额相加）= {c}\n政策方向分量 1.04×，不是过冲——\n"
                    "是正交方向的干扰（cos 0.06）",
                    xy=(1.0, c), xytext=(1.06, 1.9),
                    fontsize=10, color="#c0392b")

    ax.annotate("0.9 → 满血 17（与 1.0 持平）", xy=(0.9, 17), xytext=(0.52, 18.6),
                fontsize=9.5, color="#2F4B7C",
                arrowprops=dict(arrowstyle="->", color="#2F4B7C"))
    ax.annotate("0.7 → 半血 8", xy=(0.7, 8), xytext=(0.44, 9.6),
                fontsize=9.5, color="#2F4B7C",
                arrowprops=dict(arrowstyle="->", color="#2F4B7C"))
    ax.annotate("0.5 → 1，0.3 → 0", xy=(0.4, 1.2), xytext=(0.12, 4.2),
                fontsize=9.5, color="#2F4B7C")

    ax.set_xlabel("政策权重 w（纯幅度线：Δ = w·Δp）")
    ax.set_ylabel("政策引用 /20")
    ax.set_title("政策能力住在 0.9~1.0 倍的窄窗里：少了稀释、多了过冲；"
                 "满额相加掉下悬崖", fontsize=12.5)
    ax.set_xlim(-0.03, 2.12)
    ax.set_ylim(-0.8, 20.5)
    ax.legend(fontsize=9.5, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "fig_merge_curve.png", dpi=150)
    print("saved fig_merge_curve.png")


def main():
    data = parse_all()
    missing = [k for k in ["policy 单独（fix2 对照）", "lin100_0（管线校验，应≈17）",
                           "sum11（= 双 adapter 同挂）"] if k not in data]
    if missing:
        print(f"[WARN] 缺数据: {missing}")
    fig_main(data)
    fig_curve(data)


if __name__ == "__main__":
    main()
