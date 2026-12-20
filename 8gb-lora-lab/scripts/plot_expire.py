# -*- coding: utf-8 -*-
"""第 13 篇配图：规则表过期实验。

fig_expire.png（政策侧，两栏）：
  左：同一张规则表 P4 贴在两个执行者上——基座 0→14（+14），微调 fix2 17→8（-9）。柱=引用 /20。
  右：拆账——fix2 贴五种 system message：无 17 / 中性短消息 15 / 仅手册 10 / 规则+手册(P3) 5 / +3 示范(P4) 8。
      柱=引用 /20，折线=格式 /17；相邻柱之间标 Δ。
fig_expire_style.png（风格侧，两栏）：
  左：同一张风格表 S 的增益（/10）——基座 口吻 +10 / 结构 +10；风格 LoRA +1 / +0。
  右：基座上两半表各管一半——仅结构条 → 结构 +9、口吻 0；仅口吻条 → 口吻 +10、结构 +5。
数据源：eval_rules_expire.txt + eval_rules_expire_ctrl.txt 的汇总块（运行时解析，不手抄）。

用法：plot_expire.py
"""
import pathlib
import re

import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

BLUE, ORANGE, GRAY, GREEN, RED = "#4C72B0", "#DD8452", "#8C8C8C", "#55A868", "#C44E52"
NUM = re.compile(r"(\d+)/(\d+)")


def load_expire() -> dict:
    """eval_rules_expire.txt 汇总块 → {(侧, 执行者, 规则): [指标…]}。
    风格侧 4 个指标 v1/v1c/v2/罗列（分母 10），政策侧 2 个 引用/格式（分母 20/17）。"""
    text = (ROOT / "output" / "eval_rules_expire.txt").read_text(encoding="utf-8")
    text = text.split("--- 逐题原文")[0]
    out, side = {}, None
    for line in text.splitlines():
        if line.startswith("【风格侧】"):
            side = "style"
            continue
        if line.startswith("【政策侧】"):
            side = "policy"
            continue
        if side and "×" in line:
            ex, rest = line.split("×", 1)
            # 规则名里可能带数字（"仅结构条(第2条)"、"仅口吻条(1/3/4/5)"），
            # 所以指标必须锚在行尾（去掉 "| gain" 尾巴后，末尾连续的 x/y 序列）
            rest = rest.split("|", 1)[0].rstrip()
            m = re.match(r"^\s*(?P<rule>.+?)\s+(?P<nums>(?:\d+/\d+\s+)*\d+/\d+)$", rest)
            assert m, line
            nums = NUM.findall(m.group("nums"))
            out[(side, ex.strip(), m.group("rule").strip())] = [int(a) for a, _ in nums]
    return out


def load_ctrl() -> list:
    """eval_rules_expire_ctrl.txt 汇总块 → [(名称, 引用/20, 格式/17)]，按报告顺序。"""
    text = (ROOT / "output" / "eval_rules_expire_ctrl.txt").read_text(encoding="utf-8")
    rows = []
    for line in text.split("--- 逐题原文")[0].splitlines():
        nums = NUM.findall(line)
        # 汇总行以两个空格开头；"参照…17/20 · 15/17"那行是注释，跳过
        if line.startswith("  ") and "·" not in line and len(nums) >= 2:
            name = line[:line.index(nums[0][0])].strip()
            rows.append((name, int(nums[0][0]), int(nums[1][0])))
    return rows


def bars(ax, x, vals, width, color, offset, fmt="{}/20", dy=0.35):
    bs = ax.bar([xi + offset for xi in x], vals, width, color=color)
    for b, v in zip(bs, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + dy, fmt.format(v),
                ha="center", va="bottom", fontsize=10, fontweight="bold")


def main() -> None:
    d = load_expire()
    ctrl = load_ctrl()
    # 断言报告口径与正文一致（改了报告这里先炸）
    assert d[("policy", "base", "无规则")][0] == 0 and d[("policy", "base", "P4(v3+3示范)")][0] == 14
    assert d[("policy", "policy-LoRA(fix2)", "无规则")][0] == 17 \
        and d[("policy", "policy-LoRA(fix2)", "P4(v3+3示范)")][0] == 8
    assert [c for _, c, _ in ctrl] == [17, 15, 10, 5, 8], ctrl
    assert d[("style", "base", "S 全表")][1] == 10 and d[("style", "style-LoRA", "S 全表")][1] == 2

    # ===================== fig_expire.png =====================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.76, 3.9), dpi=200,
                                   gridspec_kw={"width_ratios": [1, 1.45]})
    # 左：2×2
    x = [0, 1]
    base_alone = d[("policy", "base", "无规则")][0]
    base_p4 = d[("policy", "base", "P4(v3+3示范)")][0]
    ft_alone = d[("policy", "policy-LoRA(fix2)", "无规则")][0]
    ft_p4 = d[("policy", "policy-LoRA(fix2)", "P4(v3+3示范)")][0]
    bars(ax1, x, [base_alone, ft_alone], 0.36, GRAY, -0.19)
    bars(ax1, x, [base_p4, ft_p4], 0.36, ORANGE, +0.19)
    ax1.set_xticks(x)
    ax1.set_xticklabels(["基座 Qwen3-0.6B", "微调 fix2（制度 LoRA）"], fontsize=9.5)
    ax1.set_ylim(0, 21.5)
    ax1.set_ylabel("政策引用命中（/20）")
    ax1.set_title("同一张规则表 P4：基座 +14，微调后 -9", fontsize=11.5)
    ax1.text(0, 19.8, "增益 +14", ha="center", fontsize=11, color=GREEN, fontweight="bold")
    ax1.text(1, 19.8, "增益 -9", ha="center", fontsize=11, color=RED, fontweight="bold")
    ax1.legend(["无规则", "+规则表 P4"], fontsize=9, loc="upper center",
               bbox_to_anchor=(0.5, -0.17), ncol=2, frameon=False)

    # 右：拆账阶梯
    labels = ["无 system\nmessage", "中性短消息\n（一句）", "仅手册\n全文",
              "规则+手册\n（P3，无示范）", "+3 个示范\n（P4）"]
    cites = [c for _, c, _ in ctrl]
    fmts = [f for _, _, f in ctrl]
    xs = list(range(len(cites)))
    colors = [GRAY, "#B0A899", "#C9A66B", "#E0A070", ORANGE]
    bs = ax2.bar(xs, cites, 0.58, color=colors)
    for b, v in zip(bs, cites):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.3, str(v),
                 ha="center", va="bottom", fontsize=10, fontweight="bold")
    ln, = ax2.plot(xs, fmts, color=BLUE, marker="o", lw=1.4, ms=5)
    for xi, f in zip(xs, fmts):
        ax2.annotate(str(f), (xi, f), textcoords="offset points", xytext=(12, 7),
                     fontsize=9, color=BLUE)
    deltas = [None] + [cites[i] - cites[i - 1] for i in range(1, len(cites))]
    for xi, dl in zip(xs, deltas):
        if dl is None:
            continue
        ax2.annotate(f"{dl:+d}", (xi, max(cites[xi], cites[xi - 1]) + 1.9),
                     ha="center", fontsize=10.5, fontweight="bold",
                     color=GREEN if dl > 0 else RED)
    ax2.set_xticks(xs)
    ax2.set_xticklabels(labels, fontsize=8.5)
    ax2.set_ylim(0, 22)
    ax2.set_title("拆账：微调 fix2，不贴 + 贴四种 system message（柱=引用 /20）", fontsize=11.5)
    ax2.legend([bs, ln], ["政策引用 /20（柱）", "引用格式 /17（线）"],
               fontsize=9, loc="upper right", framealpha=0.9)

    fig.suptitle("规则表过期实验：为基座写的 harness，贴到训过的执行者上（单次贪心，n=20）",
                 fontsize=12.5, y=0.99)
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    p1 = ROOT / "output" / "fig_expire.png"
    fig.savefig(p1)
    plt.close(fig)

    # ===================== fig_expire_style.png =====================
    fig, (ax3, ax4) = plt.subplots(1, 2, figsize=(9.76, 3.9), dpi=200)
    # 左：全表增益
    g_base = [d[("style", "base", "S 全表")][1] - d[("style", "base", "无规则")][1],
              d[("style", "base", "S 全表")][2] - d[("style", "base", "无规则")][2]]
    g_lora = [d[("style", "style-LoRA", "S 全表")][1] - d[("style", "style-LoRA", "无规则")][1],
              d[("style", "style-LoRA", "S 全表")][2] - d[("style", "style-LoRA", "无规则")][2]]
    # 按"指标"分系列（蓝=口吻：基座、LoRA；橙=结构：基座、LoRA）。
    # 第一版按"执行者"分系列，把两个执行者的两个指标装反了，柱子看着合理但全错（审稿人 12-20 抓出）。
    bars(ax3, [0, 1], [g_base[0], g_lora[0]], 0.36, BLUE, -0.19, fmt="{:+d}")
    bars(ax3, [0, 1], [g_base[1], g_lora[1]], 0.36, ORANGE, +0.19, fmt="{:+d}")
    ax3.set_xticks([0, 1])
    ax3.set_xticklabels(["基座", "风格 LoRA"], fontsize=9.5)
    ax3.set_ylim(0, 13)
    ax3.set_ylabel("全表带来的增益（/10）")
    ax3.set_title("同一张风格表 S：基座 +10/+10，LoRA +1/+0", fontsize=11.5)
    ax3.legend(["口吻（标记词，修正量规）", "结构（≤100 字·无换行·无 markdown）"],
               fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=1, frameon=False)
    ax3.text(0.5, 11.6, "基座无规则：口吻 0 / 结构 0    LoRA 无规则：口吻 1 / 结构 10",
             ha="center", fontsize=8.5, color="#8C8C8C")
    # 右：两半表
    s_struct = d[("style", "base", "仅结构条(第2条)")]
    s_tone = d[("style", "base", "仅口吻条(1/3/4/5)")]
    b_struct = d[("style", "base", "无规则")]
    half_tone = [s_struct[1] - b_struct[1], s_tone[1] - b_struct[1]]
    half_struct = [s_struct[2] - b_struct[2], s_tone[2] - b_struct[2]]
    bars(ax4, [0, 1], half_tone, 0.36, BLUE, -0.19, fmt="{:+d}")
    bars(ax4, [0, 1], half_struct, 0.36, ORANGE, +0.19, fmt="{:+d}")
    ax4.set_xticks([0, 1])
    ax4.set_xticklabels(["仅结构条（第 2 条）", "仅口吻条（1/3/4/5）"], fontsize=9.5)
    ax4.set_ylim(0, 13)
    ax4.set_title("基座上两半表各管一半（增益 /10）", fontsize=11.5)
    ax4.legend(["口吻", "结构"], fontsize=9, loc="upper center",
               bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=False)
    ax4.text(0.5, 11.6, "没有\"不写 markdown\"那条，口吻条就带着口头禅写清单",
             ha="center", fontsize=8.5, color="#8C8C8C")

    fig.suptitle("风格侧：同一张风格表，训过风格的 LoRA 上增益归零（10 道探针，单次贪心）",
                 fontsize=12.5, y=0.99)
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    p2 = ROOT / "output" / "fig_expire_style.png"
    fig.savefig(p2)
    plt.close(fig)
    print(f"saved {p1}\nsaved {p2}")


if __name__ == "__main__":
    main()
