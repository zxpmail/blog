# -*- coding: utf-8 -*-
"""正式版软提示训练（Prompt Tuning，peft 原生 + 自写循环）。

对照实验「格式靠 prompt，事实靠权重」：同数据同评测，LoRA（权重路线，已有 fix2）
vs 软提示（前缀路线，本脚本）。CSPD 口径：256 向量插入输入前缀（TEXT 初始化）。

用法：train_softprompt.py <dataset.json> <output_dir> [epochs=20] [batch=4] [lr=1e-3] [init=text|xavier]
- 90/10 切分（random.Random(42)），每 epoch 报 val loss
- 参数量固定 256 × hidden，仅此一组可训练
- init=xavier：对照实验用——与 train_softprompt_robust.py 同分布的随机初始化，
  唯一差异只剩"是否做前置训练"（peft 自带 RANDOM 是 N(0,1)，std 大 25 倍，不可比）
"""
import json
import pathlib
import random
import sys
import time

import torch
import torch.nn as nn
from peft import PromptTuningConfig, PromptTuningInit, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
NUM_VIRTUAL_TOKENS = 256
INIT_TEXT = {
    "company_policy_sft.json": "你是星途科技的制度问答助手，请依据《员工手册》回答。",
    "style_sft.json": "你是一个说话很冲、爱吐槽但句句在理的聊天对象。",
}


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def render(tok, instruction: str, output: str | None) -> list[int]:
    msgs = [{"role": "user", "content": instruction}]
    if output is not None:
        msgs.append({"role": "assistant", "content": output})
    text = tok.apply_chat_template(
        msgs, tokenize=False, add_generation_prompt=(output is None),
        enable_thinking=False)
    return tok(text, add_special_tokens=False)["input_ids"]


def build_batch(rows, tok, device, chunk):
    input_ids_list, labels_list = [], []
    for item in chunk:
        full = render(tok, item["instruction"], item["output"])
        n = len(render(tok, item["instruction"], None))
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
    return input_ids.to(device), labels.to(device), attn.to(device)


def main() -> None:
    data_path = pathlib.Path(sys.argv[1])
    out_dir = pathlib.Path(sys.argv[2])
    epochs = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    batch = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    lr = float(sys.argv[5]) if len(sys.argv) > 5 else 1e-3
    init = sys.argv[6] if len(sys.argv) > 6 else "text"

    set_seed(42)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to(device)
    model.config.use_cache = False

    cfg = PromptTuningConfig(
        task_type="CAUSAL_LM",
        num_virtual_tokens=NUM_VIRTUAL_TOKENS,
        prompt_tuning_init=PromptTuningInit.TEXT,
        prompt_tuning_init_text=INIT_TEXT.get(data_path.name,
                                              "你是一个有用的助手。"),
        tokenizer_name_or_path=MODEL,
    )
    model = get_peft_model(model, cfg)
    if init == "xavier":
        # 覆写成与 train_softprompt_robust.py 相同的初始化分布（CUDA 上 xavier_normal）
        emb = next(m for m in model.modules()
                   if isinstance(m, nn.Embedding)
                   and m.num_embeddings == NUM_VIRTUAL_TOKENS)
        w = torch.empty(NUM_VIRTUAL_TOKENS, emb.weight.shape[1], device=device)
        torch.nn.init.xavier_normal_(w)
        emb.weight.data = w.to(emb.weight.dtype)
        print(f"初始化: xavier 随机（对照组，std {w.std().item():.4f}）", flush=True)
    else:
        print("初始化: TEXT", flush=True)
    model.print_trainable_parameters()

    rows = json.loads(data_path.read_text(encoding="utf-8"))
    rows = rows[:]  # 拷贝后再切分，避免动原顺序
    random.Random(42).shuffle(rows)
    n_val = max(1, int(len(rows) * 0.1))
    val_rows, train_rows = rows[:n_val], rows[n_val:]
    print(f"数据 {len(rows)} 行 = 训练 {len(train_rows)} + 验证 {len(val_rows)}",
          flush=True)

    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],
                            lr=lr)
    t0 = time.time()
    for ep in range(epochs):
        model.train()
        random.Random(42 + ep).shuffle(train_rows)
        ep_loss, n = 0.0, 0
        for i in range(0, len(train_rows), batch):
            input_ids, labels, attn = build_batch(
                train_rows, tok, device, train_rows[i:i + batch])
            out = model(input_ids=input_ids, attention_mask=attn, labels=labels)
            out.loss.backward()
            opt.step()
            opt.zero_grad()
            ep_loss += out.loss.item()
            n += 1
        # val loss
        model.eval()
        with torch.no_grad():
            v_loss, v_n = 0.0, 0
            for i in range(0, len(val_rows), batch):
                input_ids, labels, attn = build_batch(
                    val_rows, tok, device, val_rows[i:i + batch])
                out = model(input_ids=input_ids, attention_mask=attn,
                            labels=labels)
                v_loss += out.loss.item()
                v_n += 1
        print(f"epoch {ep+1}/{epochs}  train_loss {ep_loss/n:.4f}  "
              f"val_loss {v_loss/v_n:.4f}  ({time.time()-t0:.0f}s)", flush=True)

    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(out_dir))
    print(f"已保存 {out_dir}  总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
