# -*- coding: utf-8 -*-
"""第 11 篇 a+b>1 网格补点（标题算术的直接检验）：
  lin090_09   0.9·Δp + 0.9·Δs —— "0.9+0.9=1.8>1 凑不齐"这句话之前只是纯曲线阈值的推演，
                                 a+b>1 的混合点此前只测过 sum11 一个
  lin070_07   0.7·Δp + 0.7·Δs —— "双半血也凑不齐"同理

判分口径同 eval_lora_merge.py。用法：eval_lora_merge_grid.py [报告路径]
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


def run(tok, model, evals):
    cite = fmt = 0
    hits = []
    p_lines = []
    for i, item in enumerate(evals):
        ans = ask(tok, model, item["question"])
        no = item["expect_article"]
        if no is None:
            ok = "未找到" in ans
            f_hit = False
        else:
            ok = (f"第{no}条" in ans) and ("未找到" not in ans)
            f_hit = bool(FMT_RE.search(ans))
        cite += int(ok)
        fmt += int(f_hit)
        if ok:
            hits.append(i)
        p_lines.append(f"[{'✓' if ok else '✗'}] Q: {item['question']}\n    A: {ans}\n")
    s_ans = [ask(tok, model, q) for q in STYLE_PROBES]
    return cite, fmt, s_ans, p_lines, hits


def main() -> None:
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    # (名, 规则, wp, ws, 密度)
    configs = [
        ("lin090_09（0.9·Δp + 0.9·Δs，标题算术的直接检验）", "linear", 0.9, 0.9, None),
        ("lin070_07（0.7·Δp + 0.7·Δs，双半血）", "linear", 0.7, 0.7, None),
    ]
    report = ["第 11 篇 a+b>1 网格补点（2026-11-30）", ""
              "此前 a+b>1 的混合点只有 sum11；(0.9,0.9)/(0.7,0.7) 是标题里'凑不齐'那句话的直接检验", ""]

    for name, rule, wp, ws, density in configs:
        print(f"加载 {name}...", flush=True)
        tok = AutoTokenizer.from_pretrained(MODEL)
        base = AutoModelForCausalLM.from_pretrained(
            MODEL, dtype=torch.bfloat16).to("cuda")
        base.eval()
        model = PeftModel.from_pretrained(base, POLICY, adapter_name="p")
        model.load_adapter(STYLE, adapter_name="s")
        n = merge_into_base(model, rule, wp, ws, density)
        print(f"  合并 {n} 层（{rule} {wp}/{ws}）", flush=True)
        model = model.unload()
        model.eval()

        cite, fmt, s_ans, p_lines, hits = run(tok, model, evals)
        v1 = sum(map(rubric_v1, s_ans))
        v2 = sum(map(rubric_v2, s_ans))
        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   政策格式 {fmt}/{n_policy}   "
                      f"风格v1 {v1}/5   风格v2 {v2}/5")
        report.append(f"    命中题号（eval_questions.json 下标）：{hits}")
        report.extend(f"[style] Q: {q}\nA: {a}\n" for q, a in zip(STYLE_PROBES, s_ans))
        report.extend(p_lines)
        report.append("")
        del model, base
        torch.cuda.empty_cache()

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_lora_merge_grid.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===") or "命中题号" in l))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
