# -*- coding: utf-8 -*-
"""三方对比评测：基座 / LoRA fix2（权重路线） / 政策软提示（前缀路线）。

同一套 20 题（data/eval_questions.json），分层判分：
  格式分：答案含「标题」（第N条）锚定格式（第一篇确立的"标题在前"格式）
  引用分：与 scripts/test_chat.py 完全一致（expect None → 未找到；否则第{no}条命中且不拒答）

生成参数：贪心（do_sample=False）+ repetition_penalty 1.05 + max_new_tokens 150，
对应 test_chat.py 的 temperature 0.01 近似，口径差异在报告头注明。

用法：test_softprompt.py [报告路径]
"""
import json
import pathlib
import re
import sys

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
LORA_FIX2 = str(ROOT / "output" / "company-policy-lora-fix2")
SOFTPROMPT = str(ROOT / "output" / "policy-softprompt")

FMT_RE = re.compile(r"「[^」]+」（第\d+条）")


def load_base():
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()
    return tok, model


def ask(tok, model, q: str) -> str:
    text = tok.apply_chat_template([{"role": "user", "content": q}],
                                   tokenize=False, add_generation_prompt=True,
                                   enable_thinking=False)
    enc = tok(text, add_special_tokens=False, return_tensors="pt").to("cuda")
    with torch.no_grad():
        gen = model.generate(**enc, max_new_tokens=150, do_sample=False,
                             repetition_penalty=1.05)
    return tok.decode(gen[0][enc["input_ids"].shape[1]:],
                      skip_special_tokens=True).strip()


def score(evals, answers):
    fmt_hit = cite_hit = 0
    lines = []
    for item, ans in zip(evals, answers):
        no = item["expect_article"]
        if no is None:
            ok = "未找到" in ans
            fmt = False  # 拒答题不参与格式分（无引用格式可言）
        else:
            ok = (f"第{no}条" in ans) and ("未找到" not in ans)
            fmt = bool(FMT_RE.search(ans))
        cite_hit += int(ok)
        fmt_hit += int(fmt)
        lines.append(f"[{'✓' if ok else '✗'}] Q: {item['question']}\n"
                     f"    A: {ans}\n")
    return cite_hit, fmt_hit, lines


def main() -> None:
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)
    report = [
        f"评测 {len(evals)} 题（{n_policy} 制度内 + {len(evals)-n_policy} 拒答），"
        f"格式分只在制度内题上统计（满分 {n_policy}）",
        "生成口径：贪心 + repetition_penalty 1.05（≈ test_chat.py 的 temperature 0.01）",
        "",
    ]

    for name, adapter, is_lora in [
        ("基座", None, False),
        ("LoRA fix2（权重路线）", LORA_FIX2, True),
        ("政策软提示（前缀路线）", SOFTPROMPT, False),
    ]:
        print(f"加载 {name}...", flush=True)
        tok, base = load_base()
        model = PeftModel.from_pretrained(base, adapter) if adapter else base
        model.eval()
        answers = [ask(tok, model, e["question"]) for e in evals]
        cite, fmt, lines = score(evals, answers)
        report.append(
            f"=== {name}：引用 {cite}/{len(evals)}   格式 {fmt}/{n_policy}")
        report.extend(lines)
        report.append("")
        del model, base
        torch.cuda.empty_cache()

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_softprompt.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report[:8]))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
