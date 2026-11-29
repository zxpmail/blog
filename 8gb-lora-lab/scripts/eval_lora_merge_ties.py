# -*- coding: utf-8 -*-
"""TIES/DARE 密度敏感性（第 11 篇补充）：堵"只试了一个密度"的质疑。

配置（linear/ties/dare_ties 均为 ΔW 空间，w 0.5/0.5）：
  ties090    TIES 密度 0.9
  ties100    TIES 密度 1.0（不剪枝，只选符号 + disjoint）
  dare090    DARE-TIES 密度 0.9
主表的 ties050 / dareties03 在 eval_lora_merge.py 里。

用法：eval_lora_merge_ties.py [报告路径]
"""
import json
import pathlib
import sys

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
POLICY = str(ROOT / "output" / "company-policy-lora-fix2")
STYLE = str(ROOT / "output" / "company-policy-lora-style")

sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import STYLE_PROBES, rubric_v1, rubric_v2  # noqa: E402
from eval_lora_merge import FMT_RE, ask, merge_into_base  # noqa: E402


def main() -> None:
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    configs = [
        ("ties090（密度0.9）", "ties", 0.9),
        ("ties100（密度1.0=只选符号）", "ties", 1.0),
        ("dare090（DARE 密度0.9）", "dare_ties", 0.9),
    ]

    report = ["TIES/DARE 密度敏感性（其余口径同 eval_lora_merge）", ""]

    for name, rule, density in configs:
        print(f"加载 {name}...", flush=True)
        tok = AutoTokenizer.from_pretrained(MODEL)
        base = AutoModelForCausalLM.from_pretrained(
            MODEL, dtype=torch.bfloat16).to("cuda")
        base.eval()
        m = PeftModel.from_pretrained(base, POLICY, adapter_name="p")
        m.load_adapter(STYLE, adapter_name="s")
        merge_into_base(m, rule, 0.5, 0.5, density)
        b = m.unload()
        b.eval()

        cite = fmt = 0
        for item in evals:
            ans = ask(tok, b, item["question"])
            no = item["expect_article"]
            if no is None:
                cite += int("未找到" in ans)
            else:
                cite += int((f"第{no}条" in ans) and ("未找到" not in ans))
                fmt += int(bool(FMT_RE.search(ans)))
        s_ans = [ask(tok, b, q) for q in STYLE_PROBES]
        v1 = sum(map(rubric_v1, s_ans))
        v2 = sum(map(rubric_v2, s_ans))

        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   "
                      f"政策格式 {fmt}/{n_policy}   "
                      f"风格v1 {v1}/5   风格v2 {v2}/5")
        report.extend(f"[style] Q: {q}\nA: {a}\n"
                      for q, a in zip(STYLE_PROBES, s_ans))
        report.append("")

        del m, base, b
        torch.cuda.empty_cache()

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_lora_merge_ties.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===")))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
