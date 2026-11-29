# -*- coding: utf-8 -*-
"""6 判据二：画 eval loss 与 probe_pass 的双轴对照图。
输入: output/overfit_ckpt_train.log（eval_loss 行）+ output/probe_curve.jsonl
输出: output/probe_curve.png
"""
import json
import pathlib
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG = ROOT / "output" / "overfit_ckpt_train.log"
JSONL = ROOT / "output" / "probe_curve.jsonl"
PNG = ROOT / "output" / "probe_curve.png"


def parse_eval_loss(log_path):
    xs, ys = [], []
    for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "'eval_loss'" not in line:
            continue
        m_loss = re.search(r"'eval_loss': '([0-9.]+)'", line)
        m_epoch = re.search(r"'epoch': '([0-9.]+)'", line)
        if m_loss and m_epoch:
            xs.append(float(m_epoch.group(1)))
            ys.append(float(m_loss.group(1)))
    return xs, ys


def main():
    ex, ey = parse_eval_loss(LOG)
    probes = [json.loads(l) for l in JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]
    px = [r["epoch"] for r in probes]
    py = [r["pass"] / r["total"] * 100 for r in probes]

    fig, ax1 = plt.subplots(figsize=(10, 5.5))
    ax1.plot(ex, ey, "b-o", markersize=3, label="eval loss (left)")
    ax1.set_xlabel("epoch")
    ax1.set_ylabel("eval loss", color="b")
    ax1.tick_params(axis="y", labelcolor="b")

    ax2 = ax1.twinx()
    ax2.plot(px, py, "r-s", markersize=4, label="probe pass % (right)")
    ax2.set_ylabel("probe pass %  (12 probes)", color="r")
    ax2.tick_params(axis="y", labelcolor="r")
    ax2.set_ylim(0, 105)

    fig.legend(loc="upper center", ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(PNG, dpi=150)
    print(f"图片: {PNG}")
    print(f"eval points: {len(ex)}  probe points: {len(px)}")


if __name__ == "__main__":
    main()
