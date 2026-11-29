# -*- coding: utf-8 -*-
"""第 9 篇配图：品种识别评测结果可视化。

图1：基座 vs 微调 —— 多分类（60 项）与特征题（5 项）命中对比
图2：逐品种多分类命中（英短 / 孟加拉 / 俄蓝 各 20 项）
数据源：output/eval_vl_results.txt（逐题 ✓/✗ 行解析，与报告同源）
"""
import pathlib
import re

import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

REPORT = ROOT / "output" / "eval_vl_results.txt"

BREED_OF = {
    "British_Shorthair": "英短",
    "Bengal": "孟加拉豹猫",
    "Russian_Blue": "俄罗斯蓝猫",
}
BREED_ORDER = ["英短", "孟加拉豹猫", "俄罗斯蓝猫"]


def parse_report() -> dict:
    """解析报告，返回 {model: {multi: {breed: [hit, total]}, feat: [hit, total]}}。"""
    text = REPORT.read_text(encoding="utf-8")
    # 段落顺序：微调在前、基座在后
    parts = re.split(r"========== (基座|微调)模型回答 ==========", text)
    # parts = [头部, '微调', body_t, '基座', body_b]
    bodies = {"微调": parts[2], "基座": parts[4]}
    res = {}
    for model, body in bodies.items():
        multi = {b: [0, 0] for b in BREED_ORDER}
        feat = [0, 0]
        cur_file, cur_kind = None, None
        for line in body.splitlines():
            m = re.match(r"\[(.)\] (\S+?) \| Q: (.*)", line)
            if m:
                mark, fname, question = m.group(1), m.group(2), m.group(3)
                stem = pathlib.Path(fname).stem
                breed = next((v for k, v in BREED_OF.items()
                              if stem.startswith(k + "_")), None)
                # 特征题按问法文本区分（特征题图也是英短）
                cur_kind = "feat" if "外观特点" in question else "multi"
                cur_file = breed
                if cur_kind == "multi":
                    multi[cur_file][1] += 1
                    multi[cur_file][0] += int(mark == "✓")
                else:
                    feat[1] += 1
                    feat[0] += int(mark == "✓")
        res[model] = {"multi": multi, "feat": feat}
    return res


def fig1(res: dict) -> None:
    models = ["基座", "微调"]
    multi = [sum(v[0] for v in res[m]["multi"].values()) for m in models]
    feat = [res[m]["feat"][0] for m in models]

    x = np.arange(len(models))
    w = 0.36
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    b1 = ax.bar(x - w/2, multi, w, label="品种识别（满分 60）", color="#4C72B0")
    b2 = ax.bar(x + w/2, [f * 12 for f in feat], w,
                label="特征描述（5 题，×12 等比显示）", color="#DD8452")
    ax.bar_label(b1, fontsize=10)
    ax.bar_label(b2, labels=[f"{f}/5" for f in feat], fontsize=10)
    ax.set_xticks(x, models, fontsize=11)
    ax.set_ylabel("命中数", fontsize=11)
    ax.set_ylim(0, 70)
    ax.set_title("20 张训练图之后：品种识别 与 特征描述", fontsize=13)
    ax.legend(fontsize=10, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out = ROOT / "output" / "fig_eval_vl.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


def fig2(res: dict) -> None:
    models = ["基座", "微调"]
    x = np.arange(len(BREED_ORDER))
    w = 0.36
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    for i, m in enumerate(models):
        hits = [res[m]["multi"][b][0] for b in BREED_ORDER]
        bars = ax.bar(x + (i - 0.5) * w, hits, w, label=m,
                      color="#4C72B0" if m == "基座" else "#DD8452")
        ax.bar_label(bars, fontsize=10)
    ax.set_xticks(x, BREED_ORDER, fontsize=11)
    ax.set_ylabel("命中数（每品种满分 20）", fontsize=11)
    ax.set_ylim(0, 24)
    ax.set_title("逐品种识别：英短是我家猫，另两只是干扰项", fontsize=13)
    ax.legend(fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    out = ROOT / "output" / "fig_eval_vl_breed.png"
    fig.savefig(out, dpi=150)
    print(f"saved {out}")


if __name__ == "__main__":
    data = parse_report()
    for m, v in data.items():
        total = sum(h for h, _ in v["multi"].values())
        print(f"{m}: 多分类 {total}/60  特征 {v['feat'][0]}/{v['feat'][1]}")
    fig1(data)
    fig2(data)
