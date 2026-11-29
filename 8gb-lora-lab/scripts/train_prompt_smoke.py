# -*- coding: utf-8 -*-
"""软提示（Prompt Tuning）可行性冒烟：Qwen3-0.6B 冻结 + peft PromptTuning 256 向量，
在制度问答数据上跑通 训练/保存/加载/生成 全链路。

LLaMA-Factory 0.9.5 已删 prefix tuning（finetuning_type 只有 lora/oft/freeze/full），
故走 peft 原生 + 自写循环。CSPD 论文口径：软提示 256 向量、序列级蒸馏（此处先直接
SFT 口径冒烟，蒸馏版等可行性过了再写）。

用法：train_prompt_smoke.py [steps]   默认 60 步
"""
import json
import pathlib
import sys
import time

import torch
from peft import PromptTuningConfig, PromptTuningInit, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
DATA = ROOT / "data" / "company_policy_sft.json"
STEPS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
NUM_VIRTUAL_TOKENS = 256
LR = 1e-3  # prompt tuning 惯例比 LoRA 大一档
BATCH = 4
OUT = ROOT / "output" / "policy-softprompt-smoke"


def build_batch(rows, tok, device, start, size):
    """渲染 chat template（no-think），prompt 部分 label=-100。"""
    input_ids_list, labels_list = [], []
    for item in rows[start:start + size]:
        msgs = [{"role": "user", "content": item["instruction"]},
                {"role": "assistant", "content": item["output"]}]
        # transformers 5.x tokenize=True 返回 Encoding，改走文本
        full_text = tok.apply_chat_template(msgs, tokenize=False,
                                            enable_thinking=False)
        prompt_text = tok.apply_chat_template(msgs[:1], tokenize=False,
                                              add_generation_prompt=True,
                                              enable_thinking=False)
        full = tok(full_text, add_special_tokens=False)["input_ids"]
        prompt = tok(prompt_text, add_special_tokens=False)["input_ids"]
        n = len(prompt)
        input_ids_list.append(full)
        labels_list.append([-100] * n + full[n:])
    maxlen = max(len(x) for x in input_ids_list)
    pad = tok.pad_token_id or tok.eos_token_id
    input_ids = torch.full((len(input_ids_list), maxlen), pad, dtype=torch.long)
    labels = torch.full((len(input_ids_list), maxlen), -100, dtype=torch.long)
    attn = torch.zeros((len(input_ids_list), maxlen), dtype=torch.long)
    for i, (ids, lab) in enumerate(zip(input_ids_list, labels_list)):
        input_ids[i, :len(ids)] = torch.tensor(ids)
        labels[i, :len(lab)] = torch.tensor(lab)
        attn[i, :len(ids)] = 1
    return (input_ids.to(device), labels.to(device), attn.to(device))


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"device={device}", flush=True)
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, torch_dtype=torch.bfloat16).to(device)
    model.config.use_cache = False

    cfg = PromptTuningConfig(
        task_type="CAUSAL_LM",
        num_virtual_tokens=NUM_VIRTUAL_TOKENS,
        prompt_tuning_init=PromptTuningInit.TEXT,
        prompt_tuning_init_text="你是星途科技的制度问答助手，请依据《员工手册》回答。",
        tokenizer_name_or_path=MODEL,
    )
    model = get_peft_model(model, cfg)
    model.print_trainable_parameters()

    rows = json.loads(DATA.read_text(encoding="utf-8"))
    print(f"数据 {len(rows)} 行", flush=True)

    opt = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=LR)
    t0 = time.time()
    step = idx = 0
    losses = []
    while step < STEPS:
        if idx + BATCH > len(rows):
            import random
            random.Random(42).shuffle(rows)
            idx = 0
        input_ids, labels, attn = build_batch(rows, tok, device, idx, BATCH)
        idx += BATCH
        out = model(input_ids=input_ids, attention_mask=attn, labels=labels)
        out.loss.backward()
        opt.step()
        opt.zero_grad()
        losses.append(out.loss.item())
        if (step + 1) % 10 == 0:
            print(f"step {step+1}/{STEPS}  loss {out.loss.item():.4f}", flush=True)
        step += 1
    print(f"训练 {STEPS} 步 / {time.time()-t0:.0f}s", flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(OUT))
    print(f"已保存 {OUT}", flush=True)

    # 加载验证 + 生成
    del model
    torch.cuda.empty_cache() if device == "cuda" else None
    base = AutoModelForCausalLM.from_pretrained(
        MODEL, torch_dtype=torch.bfloat16).to(device)
    from peft import PeftModel
    pm = PeftModel.from_pretrained(base, str(OUT))
    pm.eval()
    q = "公司年假有几天？"
    q_text = tok.apply_chat_template([{"role": "user", "content": q}],
                                     tokenize=False, add_generation_prompt=True,
                                     enable_thinking=False)
    ids = tok(q_text, add_special_tokens=False, return_tensors="pt")["input_ids"].to(device)
    with torch.no_grad():
        gen = pm.generate(input_ids=ids, max_new_tokens=64,
                          do_sample=False, temperature=None)
    print("问:", q)
    print("答:", tok.decode(gen[0][ids.shape[1]:],
                            skip_special_tokens=True).strip())


if __name__ == "__main__":
    main()
