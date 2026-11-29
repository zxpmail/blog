# -*- coding: utf-8 -*-
"""第 8 篇配图：套用测试结果可视化。

图1：四组模型的 引用命中 vs 套用命中 对比（分组柱状图）
图2：逐题热力图——16 题 × 4 模型，一眼看出失败集中在"多档位倾倒"题
数据源：output/application_results.txt + output/application_prompt_variant.txt
"""
import pathlib

import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

# 与 test_application.py 判分一致（人工核对过报告）
MODELS = ["基座", "正常版\n6轮", "过拟合版\n30轮", "正常版+\n结论前置prompt"]
CITE = [0, 15, 16, 16]
APPLY = [0, 10, 11, 11]

# 逐题：✓=引用+套用 / △=仅引用 / ✗=引用也错（取自报告）
# 列顺序同 MODELS
QUESTIONS = [
    "入职7年年假", "入职12年年假", "4月15日年假还能休", "第4次忘打卡",
    "上季度调休", "迟到5次×10分", "迟到2次×45分", "迟到3次×20分",
    "请4天假谁签", "9800报销找谁", "1500报销找谁", "连续旷工4天",
    "缺勤3小时算几天", "外婆丧假几天", "650元住宿全额报", "病假16天手续",
]
# 0=✗ 1=△（引用对、套用错=倾倒） 2=✓
GRID = np.array([
    # 基座: 全✗
    [0]*16,
    # normal: 引用15 套用10 —— ✗仅旷工4天(引错条号)，△为倾倒题
    [1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1, 0, 2, 1, 2, 2],
    # overfit: 引用16 套用11
    [1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1, 2, 2, 1, 2, 2],
    # prompt: 引用16 套用11（与 overfit 同形）
    [1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1, 2, 2, 1, 2, 2],
])


def fig1() -> None:
    x = np.arange(len(MODELS))
    w = 0.36
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    b1 = ax.bar(x - w/2, CITE, w, label="引用命中（找对条款）", color="#4C72B0")
    b2 = ax.bar(x + w/2, APPLY, w, label="套用命中（唯一答案）", color="#DD8452")
    ax.bar_label(b1, fontsize=10)
    ax.bar_label(b2, fontsize=10)
    ax.set_xticks(x, MODELS, fontsize=10)
    ax.set_ylabel("命中数（满分 16）", fontsize=11)
    ax.set_ylim(0, 18.5)
    ax.set_title("找对条款容易，给出唯一答案难：套用测试 16 题", fontsize=13)
    ax.legend(fontsize=10, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out = ROOT / "output" / "fig_application_bars.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


def fig2() -> None:
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    from matplotlib.colors import ListedColormap
    cmap = ListedColormap(["#E8E8E8", "#F0C674", "#8FBF7F"])  # 灰✗ 黄△ 绿✓
    ax.imshow(GRID, cmap=cmap, vmin=0, vmax=2, aspect="auto")
    ax.set_xticks(range(len(QUESTIONS)), QUESTIONS, rotation=40, ha="right", fontsize=9)
    ax.set_yticks(range(len(MODELS)), MODELS, fontsize=10)
    for i in range(GRID.shape[0]):
        for j in range(GRID.shape[1]):
            mark = ["×", "△", "√"][GRID[i, j]]
            ax.text(j, i, mark, ha="center", va="center", fontsize=10,
                    color="#333333")
    # 标出多档位倾倒题
    for j in (0, 1, 9, 10, 13):
        ax.add_patch(plt.Rectangle((j - 0.5, -0.5), 1, len(MODELS),
                                   fill=False, edgecolor="#C44E52", lw=1.6))
    ax.set_title("逐题结果（红框=多档位倾倒题：整条背出、不给唯一答案）",
                 fontsize=12)
    fig.tight_layout()
    out = ROOT / "output" / "fig_application_heatmap.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    fig1()
    fig2()
