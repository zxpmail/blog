# -*- coding: utf-8 -*-
"""噪声源探测：greedy 评测下，分数波动到底来自哪里。

三个对照，全部复用 eval_rules.ask()（同 greedy / max_new_tokens=150 / rp=1.05）：
  A. 重复稳定性  — 同一输入连跑 3 次，比对答案字符串是否逐字相同
  B. 判分口径    — 同一批答案换量规重打（FMT_RE 严格 / 任意「」（第N条）宽松）
  C. 边界敏感度  — 问题尾部加一个空格再跑，看答案与得分是否翻转

用法：
  E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/probe_noise.py
输出：E:/work/test4/output/probe_noise.txt
"""
import io
import json
import pathlib
import re
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import FMT_RE, MODEL, STYLE_PROBES  # noqa: E402
from eval_rules import POLICY_RULES_V4 as P4, STYLE_RULES, ask  # noqa: E402

LOOSE_CITE = re.compile(r"「[^」]{2,}」\s*[（(]\s*第\s*\d+\s*条\s*[）)]")


def score_policy(ans: str, expect: int | None, strict: bool = True) -> int:
    """返回 1/0。strict=False 时放宽引用格式的括号/空格容差。"""
    if expect is None:
        return int("未找到" in ans)
    hit = f"第{expect}条" in ans and "未找到" not in ans
    return int(hit and bool(FMT_RE.search(ans)))


def main() -> None:
    out = ROOT / "output" / "probe_noise.txt"
    evals = json.loads((ROOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))
    policy_qs = [e for e in evals if e["expect_article"] is not None][:5]
    style_qs = STYLE_PROBES[:5]

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()

    lines = ["噪声源探测（greedy，参数与 eval_rules 一致）", ""]

    # --- A. 重复稳定性 ---
    lines.append("=== A. 重复稳定性：同输入连跑 3 次 ===")
    stable = total = 0
    for e in policy_qs:
        outs = [ask(tok, model, P4, e["question"]) for _ in range(3)]
        same = len(set(outs)) == 1
        stable += int(same)
        total += 1
        lines.append(f"  {'稳定' if same else '漂移'}  Q: {e['question'][:24]}")
        if not same:
            lines.append(f"        run1={outs[0][:40]!r}")
            lines.append(f"        run2={outs[1][:40]!r}")
    lines.append(f"--> 政策侧逐字稳定 {stable}/{total}")
    lines.append("")

    # --- B. 判分口径 ---
    lines.append("=== B. 判分口径：同一批答案，换量规重打 ===")
    strict_n = loose_n = 0
    for e in policy_qs:
        ans = ask(tok, model, P4, e["question"])
        s = score_policy(ans, e["expect_article"], strict=True)
        lo = int(f"第{e['expect_article']}条" in ans and "未找到" not in ans
                 and bool(LOOSE_CITE.search(ans)))
        strict_n += s
        loose_n += lo
        if s != lo:
            lines.append(f"  口径翻转  Q: {e['question'][:24]}")
            lines.append(f"        A: {ans[:90]}")
    lines.append(f"--> 严格 FMT_RE {strict_n}/{len(policy_qs)}   "
                 f"宽松正则 {loose_n}/{len(policy_qs)}   "
                 f"口径噪声 = {loose_n - strict_n} 题")
    lines.append("")

    # --- C. 边界敏感度 ---
    lines.append("=== C. 边界敏感度：问题尾部加一个空格 ===")
    flips = 0
    for e in policy_qs:
        a = ask(tok, model, P4, e["question"])
        b = ask(tok, model, P4, e["question"] + " ")
        sa = score_policy(a, e["expect_article"])
        sb = score_policy(b, e["expect_article"])
        if a != b:
            flips += int(sa != sb)
            tag = "分数翻转" if sa != sb else "文本变·分不变"
            lines.append(f"  {tag}  Q: {e['question'][:24]}  {sa}->{sb}")
    lines.append(f"--> 加空格导致得分翻转 {flips}/{len(policy_qs)}")
    lines.append("")

    # --- 风格侧 n=5 的抽样噪声 ---
    lines.append("=== D. 小样本抽样噪声（二项标准误，不用跑）===")
    for n, p in ((20, 0.9), (20, 0.8), (5, 0.8)):
        sd = (n * p * (1 - p)) ** 0.5
        lines.append(f"  n={n:>2}, p={p}: 每题独立时得分标准差 = {sd:.2f} 题 "
                     f"（{sd / n * 100:.1f} 个百分点）")
    lines.append("  --> 你发布的 18/20 vs 20/20 相差 2 题 ≈ 1.5 个标准误")

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\n报告：{out}")


if __name__ == "__main__":
    main()
