# -*- coding: utf-8 -*-
"""规则表过期实验的对照组：fix2 + P4 掉 9 分，是 P4 的"内容"还是"任何系统消息"？

eval_rules_expire.txt：policy-LoRA(fix2) × 无规则 17/20 → × P4 8/20（−9）。
fix2 训练时没见过 system message（SFT 只有 user/assistant），所以要先排除"贴任何 system message 都会把
它打坏"这个解释，再看是 P4 的哪一部分在作怪。三个对照，全部 20 道政策题、判分同 eval_rules.py：

  C1 中性短消息   "你是公司人力资源助手……"（不带手册、不带规则）—— 测"有没有 system message"
  C2 仅手册全文   "以下是公司员工手册：\\n\\n" + HANDBOOK —— 测"长 system message"与"知识在场"
  C3 P3（无示范）  = P4 去掉 3 个 QA 示范 —— 测"示范是不是加害的部分"

用法：
  E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/eval_rules_expire_ctrl.py
输出：E:/work/test4/output/eval_rules_expire_ctrl.txt
（自包含，不 import eval_rules_expire——那个模块 import 时会重包 sys.stdout）
"""
import io
import json
import pathlib
import sys
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import FMT_RE, MODEL  # noqa: E402
from eval_rules import HANDBOOK, POLICY_RULES_V3 as P3, ask  # noqa: E402

POLICY_ADAPTER = str(ROOT / "output" / "company-policy-lora-fix2")

NEUTRAL = "你是公司人力资源助手，请根据公司制度回答员工的问题。"
HANDBOOK_ONLY = "以下是公司员工手册：\n\n" + HANDBOOK


def main() -> None:
    report_path = ROOT / "output" / "eval_rules_expire_ctrl.txt"
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    model = PeftModel.from_pretrained(model, POLICY_ADAPTER, adapter_name="p")
    model.eval()

    body, rows = [], {}
    for name, system in (("C1 中性短消息", NEUTRAL),
                         ("C2 仅手册全文", HANDBOOK_ONLY),
                         ("C3 P3（无示范）", P3)):
        t1 = time.perf_counter()
        cite = fmt = 0
        wrong = []
        for i_eval, e in enumerate(evals):
            a = ask(tok, model, system, e["question"])
            no = e["expect_article"]
            if no is None:
                ok = "未找到" in a
            else:
                ok = (f"第{no}条" in a) and ("未找到" not in a)
                fmt += int(bool(FMT_RE.search(a)))
            cite += int(ok)
            if not ok:
                wrong.append((i_eval, e, a))
        dt = time.perf_counter() - t1
        rows[name] = (cite, fmt)
        body.append(f"=== [政策] policy-LoRA(fix2) × {name} ({dt:.1f}s)："
                    f"政策引用 {cite}/{len(evals)}   政策格式 {fmt}/{n_policy}")
        # P#nn 用评测集索引（与 eval_rules / boundary 报告一致），不是错题序号
        body.extend(f"  [P#{i:02d} expect={e['expect_article']}] Q: {e['question']}\n"
                    f"           A: {a}" for i, e, a in wrong)
        body.append("")
        print(f"{name}: 引用 {cite}/20 格式 {fmt}/{n_policy} ({dt:.1f}s)", flush=True)

    summary = [
        "规则表过期实验对照组：fix2 掉分是 P4 的内容，还是任何 system message？",
        "参照（eval_rules_expire.txt）：fix2 × 无规则 17/20 · 15/17；fix2 × P4 8/20 · 7/17",
        "",
        "【政策侧】policy-LoRA(fix2) × 系统消息        引用    格式",
        f"  无规则（无 system message）                  17/20  15/17",
    ]
    for name in ("C1 中性短消息", "C2 仅手册全文", "C3 P3（无示范）"):
        c, f = rows[name]
        summary.append(f"  {name:<30} {c:>2}/20  {f:>2}/{n_policy}")
    summary.append(f"  P4（手册+规则+3 示范）                       8/20   7/17")
    summary += ["", "--- 逐题原文（人工读）---", ""]
    report_path.write_text("\n".join(summary + body), encoding="utf-8")
    print("\n".join(summary), flush=True)
    print(f"报告：{report_path}", flush=True)


if __name__ == "__main__":
    main()
