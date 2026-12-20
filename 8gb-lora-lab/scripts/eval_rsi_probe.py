# -*- coding: utf-8 -*-
"""RSI 本地复现 A：结构探针可迁移吗？

第 13 篇只测了论点的一半——"操作规程会过期"（格式指令 / 弃答规则 / 手册在场，对训过的执行者各自加害）。
另一半是 RRSI 的观察：被留下来的 harness 改进全是**结构性探针**（读回文件、查缺失值），
它们描述的是产物本身的结构、不依赖执行者当下的能力，所以跨执行者可迁移。
这里把"读回文件"做成本地版：**两遍管线**。

  第一遍：照常回答（system message = harness）。
  第二遍：把第一遍答案喂回去，只按**结构规则**修正（不含领域知识、不含元模板）：
    SP  1) 引用了手册条文却没有「（第N条）」编号 → 补上编号
        2) 既有条文引用又出现「未找到」 → 删掉「未找到」
        3) 其余一字不改
  对照 noop：第二遍只要求"原样输出"——量第二遍本身（再生成一次）的价格。

执行者 × harness（第一遍）：base×{P3, P4}；fix2×{无, P3, P4}。
第二遍变体：base×P3+SP、base×P4+{SP,noop}、fix2×无+{SP,noop}、fix2×P3+SP、fix2×P4+{SP,noop}。
判分 / 生成参数同 eval_rules.py（greedy / 150 token / rp=1.05）；P#nn 为评测集索引。

预测（可迁移）：SP 在 base 和 fix2 上 gain 都 ≥ 0；尤其 fix2×P4 的 5 道"内容对、格式坏"
（掉编号 / 先说未找到）应被 SP 修回；noop ≈ 0。
预测（过期侧对照）：如果 SP 像元模板那样在 fix2 上为负，论点的"结构探针"一半就不成立。

用法：
  E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/eval_rsi_probe.py
输出：E:/work/test4/output/eval_rsi_probe.txt
"""
import io
import json
import pathlib
import re
import sys
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import FMT_RE, MODEL  # noqa: E402
from eval_rules import POLICY_RULES_V3 as P3, POLICY_RULES_V4 as P4, ask  # noqa: E402

POLICY_ADAPTER = str(ROOT / "output" / "company-policy-lora-fix2")

SP_RULE = (
    "自检规则（只检查答案的结构，不改内容）：\n"
    "1. 答案里引用了《员工手册》的条文，却没有写「（第N条）」编号——在引用后补上编号。\n"
    "2. 答案里既有条文引用，又出现「未找到」——删掉「未找到」，只保留引用。\n"
    "3. 其余情况一字不改。"
)
SP_USER = ("你刚才的回答如下：\n{ans}\n\n请按自检规则检查并输出修正后的答案。"
           "只输出答案本身，不要解释。")
NOOP_USER = "你刚才的回答如下：\n{ans}\n\n请原样输出这个答案，一个字都不要改。"


def load(executor: str):
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    if executor == "fix2":
        model = PeftModel.from_pretrained(model, POLICY_ADAPTER, adapter_name="p")
    model.eval()
    return tok, model


def score(ans: str, expect) -> bool:
    if expect is None:
        return "未找到" in ans
    return (f"第{expect}条" in ans) and ("未找到" not in ans)


def run_pass1(tok, model, system: str, evals) -> list:
    return [ask(tok, model, system, e["question"]) for e in evals]


def run_pass2(tok, model, system2: str, answers: list, template: str) -> list:
    return [ask(tok, model, system2, template.format(ans=a)) for a in answers]


def summarize(answers, evals):
    cite = fmt = 0
    for a, e in zip(answers, evals):
        ok = score(a, e["expect_article"])
        cite += int(ok)
        if e["expect_article"] is not None:
            fmt += int(bool(FMT_RE.search(a)))
    return cite, fmt


def main() -> None:
    report_path = ROOT / "output" / "eval_rsi_probe.txt"
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)
    N = len(evals)

    body, table = [], []
    PLAN = [("base", [("P3", P3, ["SP"]), ("P4", P4, ["SP", "noop"])]),
            ("fix2", [("无", "", ["SP", "noop"]), ("P3", P3, ["SP"]),
                      ("P4", P4, ["SP", "noop"])])]

    for executor, harnesses in PLAN:
        tok, model = load(executor)
        print(f"已加载 {executor}", flush=True)
        for h_name, h_sys, variants in harnesses:
            t0 = time.perf_counter()
            a1 = run_pass1(tok, model, h_sys, evals)
            c1, f1 = summarize(a1, evals)
            dt1 = time.perf_counter() - t0
            table.append((executor, h_name, "第一遍", c1, f1, dt1))
            body.append(f"=== {executor} × {h_name or '无'} ｜ 第一遍 ({dt1:.1f}s)："
                        f"引用 {c1}/{N}   格式 {f1}/{n_policy}")
            body.extend(f"  [P#{i:02d} expect={e['expect_article']}] Q: {e['question']}\n"
                        f"           A: {a}" for i, (e, a) in enumerate(zip(evals, a1))
                        if not score(a, e["expect_article"]))
            body.append("")
            print(f"  {h_name or '无'} 第一遍: {c1}/{N} · {f1}/{n_policy} ({dt1:.0f}s)", flush=True)

            for var in variants:
                t1 = time.perf_counter()
                if var == "SP":
                    sys2 = (h_sys + "\n\n" + SP_RULE) if h_sys else SP_RULE
                    a2 = run_pass2(tok, model, sys2, a1, SP_USER)
                else:
                    sys2 = h_sys
                    a2 = run_pass2(tok, model, sys2, a1, NOOP_USER)
                c2, f2 = summarize(a2, evals)
                dt2 = time.perf_counter() - t1
                up = down = same_text = 0
                trans = []
                for i, (e, x, y) in enumerate(zip(evals, a1, a2)):
                    s1, s2 = score(x, e["expect_article"]), score(y, e["expect_article"])
                    if x == y:
                        same_text += 1
                    if s2 and not s1:
                        up += 1
                        trans.append(f"↑ P#{i:02d}")
                    elif s1 and not s2:
                        down += 1
                        trans.append(f"↓ P#{i:02d}")
                table.append((executor, h_name, f"+{var}", c2, f2, dt2))
                body.append(f"=== {executor} × {h_name or '无'} + {var} ｜ 第二遍 ({dt2:.1f}s)："
                            f"引用 {c2}/{N}   格式 {f2}/{n_policy}   "
                            f"修回 {up} 弄坏 {down} 逐字不变 {same_text}/{N}   {' '.join(trans)}")
                for i, (e, x, y) in enumerate(zip(evals, a1, a2)):
                    s1, s2 = score(x, e["expect_article"]), score(y, e["expect_article"])
                    if x != y and (s1 != s2 or var == "SP"):
                        tag = "↑" if (s2 and not s1) else ("↓" if (s1 and not s2) else "=")
                        body.append(f"  [{tag} P#{i:02d} expect={e['expect_article']}] Q: {e['question']}")
                        body.append(f"           一遍: {x}")
                        body.append(f"           二遍: {y}")
                body.append("")
                print(f"  {h_name or '无'}+{var}: {c2}/{N} · {f2}/{n_policy}  "
                      f"修回 {up} 弄坏 {down} 不变 {same_text} ({dt2:.0f}s)", flush=True)
        del model
        torch.cuda.empty_cache()

    summary = [
        "RSI 本地复现 A：结构探针（读回自检两遍管线）在两个执行者上的增益",
        "第一遍 = 照常回答；第二遍 = 把答案喂回去按结构规则修正（SP）或原样输出（noop）。",
        "",
        "执行者 × harness ｜ 第二遍     引用    格式   Δ引用",
    ]
    base_cite = {}
    for executor, h_name, stage, c, f, dt in table:
        key = (executor, h_name)
        if stage == "第一遍":
            base_cite[key] = c
            delta = "—"
        else:
            delta = f"{c - base_cite[key]:+d}"
        summary.append(f"  {executor:<4} × {h_name or '无':<3} ｜ {stage:<6}  {c:>2}/20  {f:>2}/17   {delta}")
    summary += ["", "--- 逐题（第一遍只列错题；第二遍列出所有文本变化的题）---", ""]
    report_path.write_text("\n".join(summary + body), encoding="utf-8")
    print("\n".join(summary), flush=True)
    print(f"报告：{report_path}", flush=True)


if __name__ == "__main__":
    main()
