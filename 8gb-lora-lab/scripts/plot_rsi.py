# -*- coding: utf-8 -*-
"""第 14 篇配图：RSI 本地复现 A/B/C 三块，各一张。

fig_rsi_probe.png   （A）读回自检探针：执行者 × harness 的第一遍 / +SP / +noop 引用分，noop 零代价、SP 三面
fig_rsi_noiseband.png（B）采样噪声带：3 配置 × greedy 菱形 + 5 次采样点 + 带；标注 sd / 带 / 边界题数
fig_rsi_loop.png    （C）左：迷你循环三轮候选的 dev 分阶梯（接受 ✓ 绿 / 拒绝 ✗ 红）；
                          右：冻结消融 test 引用分——{base, fix2} × {无, H0, H*, 手写 P4}
数据源：output/eval_rsi_probe.txt、eval_rsi_noiseband.txt、rsi_loop.txt 的汇总行（运行时解析 + 断言，不手抄）。

用法：plot_rsi.py
"""
import pathlib
import re

import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

BLUE, ORANGE, GRAY, GREEN, RED, PURPLE = "#4C72B0", "#DD8452", "#8C8C8C", "#55A868", "#C44E52", "#8172B2"
OUT = ROOT / "output"


def load_probe() -> dict:
    """eval_rsi_probe.txt 汇总块 → {(执行者, harness): {阶段: (引用, 格式)}}。"""
    text = (OUT / "eval_rsi_probe.txt").read_text(encoding="utf-8").split("--- 逐题")[0]
    out = {}
    for m in re.finditer(r"^\s+(base|fix2)\s+×\s+(\S+|无)\s+｜\s+(第一遍|\+SP|\+noop)\s+(\d+)/20\s+(\d+)/17",
                         text, re.M):
        out.setdefault((m.group(1), m.group(2)), {})[m.group(3)] = (int(m.group(4)), int(m.group(5)))
    return out


def load_band() -> list:
    """eval_rsi_noiseband.txt 汇总块 → [(标签, greedy, [5 次采样], sd, 带)]。"""
    text = (OUT / "eval_rsi_noiseband.txt").read_text(encoding="utf-8").split("--- 逐题")[0]
    rows = []
    for m in re.finditer(r"^\s+(base × P4|fix2 × 无|fix2 × P4)\s+(\d+)/20\s+\[([\d, ]+)\]\s+([\d.]+)\s+([\d.]+)\s+(\d+)\s*$",
                         text, re.M):
        # 列：greedy / 5 次采样 / 均值 / 标准差 / 带
        rows.append((m.group(1), int(m.group(2)), [int(x) for x in m.group(3).split(",")],
                     float(m.group(5)), int(m.group(6))))
    return rows


def load_loop():
    """rsi_loop.txt → 候选账本 [(轮, 名称, dev 分, 接受)] + 消融 {(执行者, 标签): 引用}。"""
    text = (OUT / "rsi_loop.txt").read_text(encoding="utf-8")
    ledger = []
    rnd = 0
    for line in text.splitlines():
        m = re.match(r"^##### 第 (\S+) 轮", line)
        if m:
            rnd = m.group(1)
            continue
        m = re.match(r"^\s+\[(接受|拒绝)\]\s+(\S+)\s+dev 引用 (\d+)/35", line)
        if m:
            ledger.append((rnd, m.group(2), int(m.group(3)), m.group(1) == "接受"))
    abl = {}
    for m in re.finditer(r"^\s+(base|fix2)\s+×\s+(无 harness|H0|H\*|手写 P4（第 12 篇）)\s+test 引用 (\d+)/20", text, re.M):
        abl[(m.group(1), m.group(2))] = int(m.group(3))
    return ledger, abl


def main() -> None:
    probe = load_probe()
    band = load_band()
    ledger, abl = load_loop()
    # 断言：正文口径
    assert probe[("fix2", "P3")]["+SP"][0] == 10 and probe[("fix2", "P3")]["第一遍"][0] == 5, probe
    assert probe[("base", "P4")]["+noop"][0] == 14 and probe[("fix2", "无")]["+noop"][0] == 17
    assert [b[1] for b in band] == [14, 17, 8] and [b[2] for b in band] == [[12, 13, 13, 13, 11], [16, 16, 17, 17, 16], [10, 9, 11, 7, 9]]
    acc = [n for r, n, c, ok in ledger if ok]
    assert acc == ["fmt_meta", "title_first"], acc
    assert (abl[("base", "H*")], abl[("fix2", "H*")], abl[("fix2", "无 harness")]) == (10, 11, 17)

    # ===================== A 探针 =====================
    fig, ax = plt.subplots(figsize=(9.76, 3.9), dpi=200)
    cells = [("base", "P3"), ("base", "P4"), ("fix2", "无"), ("fix2", "P3"), ("fix2", "P4")]
    xs = list(range(len(cells)))
    w = 0.26
    for k, (stage, color, label) in enumerate((("第一遍", GRAY, "第一遍（照常回答）"),
                                               ("+SP", ORANGE, "+读回自检探针"),
                                               ("+noop", BLUE, "+noop（原样输出）"))):
        vals = [probe[c].get(stage, (None, None))[0] for c in cells]
        pos = [x + (k - 1) * w for x in xs]
        bs = ax.bar(pos, [v if v is not None else 0 for v in vals], w, color=color, label=label)
        for b, v, x in zip(bs, vals, pos):
            if v is None:
                ax.text(x, 10.5, "未跑", ha="center", fontsize=9, color="#999999")
            else:
                base_v = probe[cells[pos.index(x)]][ "第一遍"][0]
                tag = f"{v}" if stage == "第一遍" else f"{v} ({v - base_v:+d})"
                ax.text(b.get_x() + b.get_width() / 2, v + 0.3, tag, ha="center", va="bottom", fontsize=8.5,
                        fontweight="bold" if stage == "+SP" else "normal",
                        color=GREEN if (stage == "+SP" and v > base_v) else (RED if (stage == "+SP" and v < base_v) else "black"))
    ax.set_xticks(xs)
    ax.set_xticklabels(["基座 × P3", "基座 × P4", "fix2 × 无", "fix2 × P3", "fix2 × P4"], fontsize=9.5)
    ax.set_ylim(0, 21)
    ax.set_ylabel("政策引用命中（/20）")
    ax.set_title("读回自检探针：noop 三格全 0；探针在基座惰性，fix2 有损伤才修回、无损伤反弄坏 1", fontsize=10.5)
    ax.legend(fontsize=9, loc="upper left", ncol=3, framealpha=0.9)
    fig.suptitle("RSI 复现 A：结构探针迁移的是文本，不是效果（单次贪心，n=20）", fontsize=12.5, y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(OUT / "fig_rsi_probe.png"); plt.close(fig)

    # ===================== B 噪声带 =====================
    fig, ax = plt.subplots(figsize=(9.76, 3.9), dpi=200)
    for i, (label, g, samples, sd, bw) in enumerate(band):
        jitter = [-0.18, -0.09, 0, 0.09, 0.18]
        ax.plot([i - 0.3, i + 0.3], [min(samples), min(samples)], color=GRAY, lw=1)
        ax.plot([i - 0.3, i + 0.3], [max(samples), max(samples)], color=GRAY, lw=1)
        ax.plot([i, i], [min(samples), max(samples)], color=GRAY, lw=1, ls=":")
        ax.scatter([i + j for j in jitter], samples, s=36, color=BLUE, zorder=3, label="采样 5 次" if i == 0 else None)
        ax.scatter([i], [g], marker="D", s=60, color=ORANGE, zorder=4, label="greedy" if i == 0 else None)
        ax.text(i, max(samples) + 0.55, f"sd {sd:.2f}  带 {bw}", ha="center", fontsize=9, color="#333333")
        ax.text(i + 0.22, g - 0.15, f"greedy {g}", ha="left", va="center", fontsize=8.5, color=ORANGE)
    border = {"base × P4": 7, "fix2 × 无": 5, "fix2 × P4": 10}
    CN = {"base × P4": "基座 × P4", "fix2 × 无": "微调 fix2 × 无", "fix2 × P4": "微调 fix2 × P4"}
    ax.set_xticks(range(len(band)))
    ax.set_xticklabels([f"{CN[l]}\n边界题 {border[l]}/20" for l, *_ in band], fontsize=9.5)
    ax.set_ylim(5, 21)
    ax.text(0.01, 0.97, "带 = 5 次采样的极差（max - min）；边界题 = 5 次里对错都出现过的题；◆ greedy", transform=ax.transAxes, fontsize=8.5, color="#555555", va="top")
    ax.set_ylabel("政策引用命中（/20）")
    ax.set_title("采样（temperature 0.7）5 次：带只有 1~4 分；受损配置更散、边界题翻倍", fontsize=10.5)
    ax.legend(fontsize=9, loc="lower left", framealpha=0.9)
    fig.suptitle("RSI 复现 B：噪声带——-9 在带外；受损配置更散（n=5，只是迹象）", fontsize=12.5, y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(OUT / "fig_rsi_noiseband.png"); plt.close(fig)

    # ===================== C 循环 =====================
    # 12-20 审稿：左 panel 第一版条长画的是 dev 绝对分、判决却是相对增益，最长的两根条标着"拒"，
    # 读图像自相矛盾。改成条长 = 相对"当前已接受 harness"的增益，阈值线画在 +3。
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.76, 4.6), dpi=200, gridspec_kw={"width_ratios": [1.5, 1]})
    cur = 3
    seen = {}
    names, gains, oks, notes = [], [], [], []
    for rnd, n, v, ok in ledger:
        seen[n] = seen.get(n, 0) + 1
        label = n + ("（2b 重跑）" if seen[n] == 2 else "")
        g = v - cur
        names.append(label); gains.append(g); oks.append(ok); notes.append(f"{v}（{g:+d}）{' 接受' if ok else ' 拒'}")
        if ok:
            cur = v
    ys = list(range(len(names)))[::-1]
    for y, g, ok, note in zip(ys, gains, oks, notes):
        ax1.barh(y, g, color=GREEN if ok else "#C9B9A6", height=0.62)
        ax1.text(g + (0.4 if g >= 0 else -0.4), y, note, va="center", ha="left" if g >= 0 else "right", fontsize=8.5,
                 color=GREEN if ok else "#7a6a4c", fontweight="bold" if ok else "normal")
    ax1.axvline(3, color=RED, ls="--", lw=1)
    ax1.text(3.2, len(names) - 0.4, "阈值 +3", fontsize=8.5, color=RED)
    ax1.axvline(0, color=GRAY, lw=0.8)
    ax1.set_yticks(ys)
    ax1.set_yticklabels(names, fontsize=9.5)
    ax1.set_xlim(-6.5, 25)
    ax1.set_xlabel("dev 引用增益（/35，相对当时已接受的 harness；H0 = 3）")
    ax1.set_title("三轮 15 个候选（+1 个重跑）：只有第 1 轮接受了两条格式指令", fontsize=10.5)
    base_vals = [0, abl[("base", "H0")], abl[("base", "H*")], abl[("base", "手写 P4（第 12 篇）")]]
    ft_vals = [abl[("fix2", "无 harness")], abl[("fix2", "H0")], abl[("fix2", "H*")], abl[("fix2", "手写 P4（第 12 篇）")]]
    xs = list(range(4))
    b1 = ax2.bar([x - 0.19 for x in xs], base_vals, 0.36, color=BLUE, label="基座（不贴 = 0）")
    b2 = ax2.bar([x + 0.19 for x in xs], ft_vals, 0.36, color=ORANGE, label="fix2 微调（不贴 = 17）")
    for bs, ref in ((b1, 0), (b2, abl[("fix2", "无 harness")])):
        for b in bs:
            v = int(b.get_height()); d = v - ref
            ax2.text(b.get_x() + b.get_width() / 2, v + 0.3, str(v), ha="center", fontsize=9)
            ax2.text(b.get_x() + b.get_width() / 2, v + 1.7, f"{d:+d}" if d else "", ha="center", fontsize=8.5,
                     color=GREEN if d > 0 else (RED if d < 0 else "#999999"))
    ax2.set_xticks(xs); ax2.set_xticklabels(["无 harness", "H0 仅知识", "H* 进化后", "手写 P4"], fontsize=8.5)
    ax2.set_ylim(0, 24); ax2.set_ylabel("test 引用（/20）　柱上：Δ 相对不贴")
    ax2.set_title("冻结消融：H* 基座 +10、fix2 -6（手写 P4：+14 / -9）", fontsize=10.5)
    ax2.legend(fontsize=8.5, loc="upper left")
    fig.suptitle("RSI 复现 C：迷你循环——dev 3→26，test 1→10；进化出的 harness 到微调模型上 -6", fontsize=12.5, y=0.99)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(OUT / "fig_rsi_loop.png"); plt.close(fig)
    print("saved fig_rsi_probe.png / fig_rsi_noiseband.png / fig_rsi_loop.png")


if __name__ == "__main__":
    main()
