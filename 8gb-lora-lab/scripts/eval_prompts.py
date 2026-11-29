# -*- coding: utf-8 -*-
"""评测任意软提示配置（单个或拼接）。生成与判分路径直接 import compose_eval2 复用，口径完全一致。

用法：eval_prompts.py <报告路径> name=W路径[+W路径...] [name=... ...]
  - W 路径相对 E:/work/test4；peft adapter（prompt_embeddings 键）或 robust 脚本产物均可
  - name 里可含 | 表示拼接顺序，只是标签
例：eval_prompts.py output/eval_controls_a.txt \
      P-xavier=output/policy-softprompt-xavier/adapter_model.safetensors \
      P-xavier|S=output/policy-softprompt-xavier/adapter_model.safetensors+output/style-softprompt/adapter_model.safetensors
"""
import json
import pathlib
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import (  # noqa: E402
    FMT_RE, MODEL, STYLE_PROBES, ask_manual, load_w, rubric_v1, rubric_v2)


def load_spec(spec: str) -> torch.Tensor:
    ws = [load_w(pathlib.Path(p) if pathlib.Path(p).is_absolute() else ROOT / p)
          for p in spec.split("+")]
    return ws[0] if len(ws) == 1 else torch.cat(ws, 0)


def main() -> None:
    report_path = pathlib.Path(sys.argv[1])
    if not report_path.is_absolute():
        report_path = ROOT / report_path
    specs = [a.split("=", 1) for a in sys.argv[2:]]
    assert specs, __doc__

    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()
    emb_layer = model.get_input_embeddings()

    report = [
        "单提示/拼接评测（路径与 compose_eval2 一致）",
        f"配置：{', '.join(n for n, _ in specs)}",
        f"政策侧 {len(evals)} 题；风格侧 5 题，量规 v1=标记词 / v2=结构（两把均已失效，人工读答案）",
        "",
    ]
    for name, spec in specs:
        W = load_spec(spec)
        print(f"评测 {name}（{W.shape[0]} 向量）...", flush=True)
        cite = fmt = 0
        p_ans = []
        for item in evals:
            ans = ask_manual(tok, model, emb_layer, W, item["question"])
            p_ans.append(ans)
            no = item["expect_article"]
            if no is None:
                cite += int("未找到" in ans)
            else:
                cite += int((f"第{no}条" in ans) and ("未找到" not in ans))
                fmt += int(bool(FMT_RE.search(ans)))
        s_ans = [ask_manual(tok, model, emb_layer, W, q) for q in STYLE_PROBES]
        v1 = sum(map(rubric_v1, s_ans))
        v2 = sum(map(rubric_v2, s_ans))
        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   政策格式 {fmt}/{n_policy}"
                      f"   风格v1 {v1}/5   风格v2 {v2}/5")
        report.extend(f"[style] Q: {q}\nA: {a}\n"
                      for q, a in zip(STYLE_PROBES, s_ans))
        report.extend(f"[policy✗] Q: {e['question']}\nA: {a}\n"
                      for e, a in zip(evals, p_ans)
                      if e["expect_article"] is not None
                      and f"第{e['expect_article']}条" not in a)
        report.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===")))
    print(f"报告已保存: {report_path}")


if __name__ == "__main__":
    main()
