# -*- coding: utf-8 -*-
"""5.4 实验：把验证集 eval loss 拆成 FORMAT / FACT 两部分。
用法: python scripts/loss_split.py <adapter路径> [标签]
验证集切分与 LLaMA-Factory 相同：train_test_split(test_size=0.1, seed=42) -> 27 条。
"""
import json
import pathlib
import re
import sys

import torch
import torch.nn.functional as F
from datasets import Dataset
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
FACT_PATTERNS = [r"第\d+条", r"\d+元", r"\d+天", r"\d{1,2}:\d{2}", r"\d+个工作日"]
SEED = 42
MANUAL = "《员工手册》"


def get_val_rows():
    rows = json.loads((ROOT / "data" / "company_policy_sft.json").read_text(encoding="utf-8"))
    split = Dataset.from_list(rows).train_test_split(test_size=0.1, seed=SEED)
    return list(split["test"])


def char_fact_mask(text):
    mask = [False] * len(text)
    for pat in FACT_PATTERNS:
        for m in re.finditer(pat, text):
            for i in range(m.start(), m.end()):
                mask[i] = True
    return mask


def main():
    adapter = sys.argv[1] if len(sys.argv) > 1 else "base"
    label = sys.argv[2] if len(sys.argv) > 2 else adapter
    use_adapter = adapter != "base"

    tok = AutoTokenizer.from_pretrained(str(ROOT / "models" / "Qwen3-0.6B"), trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        str(ROOT / "models" / "Qwen3-0.6B"), torch_dtype=torch.bfloat16, trust_remote_code=True
    )
    if use_adapter:
        model = PeftModel.from_pretrained(model, str(ROOT / adapter))
    model = model.cuda().eval()

    rows = get_val_rows()
    fact_losses, fmt_losses = [], []
    for r in rows:
        prompt = f"<|im_start|>user\n{r['instruction']}<|im_end|>\n<|im_start|>assistant\n"
        full = prompt + r["output"] + "<|im_end|>\n"
        enc = tok(full, return_tensors="pt", add_special_tokens=False,
                  return_offsets_mapping=True, truncation=True, max_length=512)
        offsets = enc.pop("offset_mapping")[0].tolist()
        enc = {k: v.to("cuda") for k, v in enc.items()}
        ids = enc["input_ids"]

        with torch.no_grad():
            logits = model(**enc).logits

        labels = ids.clone()
        prompt_len = len(tok(prompt, add_special_tokens=False)["input_ids"])
        labels[0, :prompt_len] = -100
        shift_logits = logits[:, :-1, :]
        shift_labels = labels[:, 1:]
        ce = F.cross_entropy(
            shift_logits.reshape(-1, shift_logits.size(-1)),
            shift_labels.reshape(-1), ignore_index=-100, reduction="none",
        ).tolist()

        # 预测 token i+1（shift 后的第 i 位）对应的字符 span = offsets[i+1]
        fmask = char_fact_mask(r["output"])
        resp_start = len(prompt)
        for i, l in enumerate(ce):
            if shift_labels[0, i].item() == -100 or l != l:  # pylint: disable=comparison-with-itself
                continue
            s, e = offsets[i + 1]
            if s < resp_start:  # 落在 assistant 内容之前的剩余 token（理论上被 mask 掉，防御）
                continue
            is_fact = any(fmask[c - resp_start]
                          for c in range(max(s, resp_start), min(e, resp_start + len(r["output"])))
                          if c - resp_start < len(fmask))
            (fact_losses if is_fact else fmt_losses).append(l)

    def stats(xs):
        import math
        t = torch.tensor(xs)
        return dict(n=len(xs), mean=round(t.mean().item(), 6),
                    ppl=round(math.exp(t.mean().item()), 4))

    import math
    out = {
        "label": label,
        "format": stats(fmt_losses),
        "fact": stats(fact_losses),
        "total": stats(fmt_losses + fact_losses),
    }
    print(json.dumps(out, ensure_ascii=False))
    print(f"{label}: format={out['format']['mean']:.5f}(n={out['format']['n']})  "
          f"fact={out['fact']['mean']:.5f}(n={out['fact']['n']})  "
          f"fact_ppl={math.exp(out['fact']['mean']):.3f}  "
          f"total={out['total']['mean']:.5f}")


if __name__ == "__main__":
    main()
