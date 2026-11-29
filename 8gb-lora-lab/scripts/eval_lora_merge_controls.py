# -*- coding: utf-8 -*-
"""权重合并对照组：拆账 linXxxx 的分数是"权重衰减"还是"风格干扰"。

对照（全部 linear 规则，只动权重）：
  lin100_0   1.0·Δp + 0        —— 管线校验：手动合并路径应复现 policy 单独的 17/20
  lin070_0   0.7·Δp            —— 纯幅度曲线：政策权重单独打几折
  lin050_0   0.5·Δp
  lin030_0   0.3·Δp
  lin000_1   0 + 1.0·Δs        —— 风格路径校验：应≈ style 单独
  lin090_10  0.9·Δp + 0.1·Δs   —— 共存边界：最小风格权重下政策保多少
  lin010_90  0.1·Δp + 0.9·Δs   —— 反向边界

判分与 eval_lora_merge.py 完全同源。
用法：eval_lora_merge_controls.py [报告路径]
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
        ("lin100_0（管线校验，应≈17）", 1.0, 0.0),
        ("lin070_0（纯幅度）", 0.7, 0.0),
        ("lin050_0（纯幅度）", 0.5, 0.0),
        ("lin030_0（纯幅度）", 0.3, 0.0),
        ("lin000_1（风格路径校验）", 0.0, 1.0),
        ("lin090_10（共存边界）", 0.9, 0.1),
        ("lin010_90（反向边界）", 0.1, 0.9),
    ]

    report = [
        "权重合并对照组：linear 规则下纯幅度曲线 + 共存边界（拆账用）",
        f"政策侧 {len(evals)} 题（{n_policy} 制度内），风格侧 5 探针（v1/v2 量规同源）",
        "lin100_0 应复现 policy 单独 17/20（手动合并管线校验）；"
        "lin000_1 应≈ style 单独（0/20 + 风格同款答案）",
        "",
    ]

    for name, wp, ws in configs:
        print(f"加载 {name}...", flush=True)
        tok = AutoTokenizer.from_pretrained(MODEL)
        base = AutoModelForCausalLM.from_pretrained(
            MODEL, dtype=torch.bfloat16).to("cuda")
        base.eval()
        model = PeftModel.from_pretrained(base, POLICY, adapter_name="p")
        model.load_adapter(STYLE, adapter_name="s")
        n_layers = merge_into_base(model, "linear", wp, ws)
        print(f"  合并 {n_layers} 层（linear {wp}/{ws}）", flush=True)
        model = model.unload()
        model.eval()

        cite = fmt = 0
        p_lines = []
        for item in evals:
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
            p_lines.append(f"[{'✓' if ok else '✗'}] Q: {item['question']}\n"
                           f"    A: {ans}\n")

        s_ans = [ask(tok, model, q) for q in STYLE_PROBES]
        v1 = sum(map(rubric_v1, s_ans))
        v2 = sum(map(rubric_v2, s_ans))

        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   "
                      f"政策格式 {fmt}/{n_policy}   "
                      f"风格v1 {v1}/5   风格v2 {v2}/5")
        report.extend(f"[style] Q: {q}\nA: {a}\n"
                      for q, a in zip(STYLE_PROBES, s_ans))
        report.extend(p_lines)
        report.append("")

        del model, base
        torch.cuda.empty_cache()

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_lora_merge_controls.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===")))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
