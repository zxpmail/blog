# -*- coding: utf-8 -*-
"""5.5 实验：训练集原句完全匹配率（greedy 生成 vs 标准答案）。
用法: python scripts/exact_match.py <adapter路径> [标签]
训练集切分与 LLaMA-Factory 相同：train_test_split(test_size=0.1, seed=42) -> 237 条。
"""
import json
import pathlib
import sys

import torch
from datasets import Dataset
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
SEED = 42


def get_train_rows():
    rows = json.loads((ROOT / "data" / "company_policy_sft.json").read_text(encoding="utf-8"))
    split = Dataset.from_list(rows).train_test_split(test_size=0.1, seed=SEED)
    return list(split["train"])


def main():
    adapter = sys.argv[1] if len(sys.argv) > 1 else "base"
    label = sys.argv[2] if len(sys.argv) > 2 else adapter
    use_adapter = adapter != "base"

    tok = AutoTokenizer.from_pretrained(str(ROOT / "models" / "Qwen3-0.6B"), trust_remote_code=True)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        str(ROOT / "models" / "Qwen3-0.6B"), torch_dtype=torch.bfloat16, trust_remote_code=True
    )
    if use_adapter:
        model = PeftModel.from_pretrained(model, str(ROOT / adapter))
    model = model.cuda().eval()

    rows = get_train_rows()
    exact, fuzzy = 0, 0
    batch_size = 8
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        prompts = [f"<|im_start|>user\n{r['instruction']}<|im_end|>\n<|im_start|>assistant\n"
                   for r in batch]
        enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False)
        enc = {k: v.to("cuda") for k, v in enc.items()}
        with torch.no_grad():
            out = model.generate(**enc, max_new_tokens=200, do_sample=False,
                                 pad_token_id=tok.pad_token_id)
        gen_ids = out[:, enc["input_ids"].shape[1]:]
        for r, g in zip(batch, gen_ids):
            text = tok.decode(g, skip_special_tokens=True).strip()
            target = r["output"].strip()
            if text == target:
                exact += 1
            # 宽松口径：去掉标点空白后比较，容忍标点差异
            import re
            if re.sub(r"\s", "", text) == re.sub(r"\s", "", target):
                fuzzy += 1

    n = len(rows)
    print(f"{label}: 训练集 {n} 条 | 完全匹配 {exact}/{n} = {exact / n:.1%} | "
          f"去空白后匹配 {fuzzy}/{n} = {fuzzy / n:.1%}")


if __name__ == "__main__":
    main()
