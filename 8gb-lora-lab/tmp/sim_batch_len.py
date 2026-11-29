# -*- coding: utf-8 -*-
"""CPU 复算 train_softprompt_robust.py 每个 epoch 的最大 batch 序列长（含 padding）。

rng 序列与训练脚本逐调用一致（random → randint → choice 循环），用于判断
epoch 11~20 是否出现比 1~10 更长的 batch（显存峰值风险）。只用 tokenizer。
"""
import json
import pathlib
import random
import sys

from transformers import AutoTokenizer

ROOT = pathlib.Path("E:/work/test4")
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
NUM_VIRTUAL_TOKENS = 256
PREFIX_MIN, PREFIX_MAX = 128, 256

data_path = ROOT / "data" / sys.argv[1]
other_path = ROOT / "data" / sys.argv[2]
epochs = int(sys.argv[3])

tok = AutoTokenizer.from_pretrained(MODEL)


def render(instruction, output):
    msgs = [{"role": "user", "content": instruction}]
    if output is not None:
        msgs.append({"role": "assistant", "content": output})
    text = tok.apply_chat_template(msgs, tokenize=False,
                                   add_generation_prompt=(output is None),
                                   enable_thinking=False)
    return tok(text, add_special_tokens=False)["input_ids"]


def sample_prefix(other_rows, rng):
    target = rng.randint(PREFIX_MIN, PREFIX_MAX)
    parts, n = [], 0
    while n < target:
        q = rng.choice(other_rows)["instruction"]
        ids = tok(q, add_special_tokens=False)["input_ids"]
        parts.extend(ids)
        n += len(ids)
    return parts[:PREFIX_MAX]


rows = json.loads(data_path.read_text(encoding="utf-8"))[:]
other_rows = json.loads(other_path.read_text(encoding="utf-8"))
random.Random(42).shuffle(rows)
n_val = max(1, int(len(rows) * 0.1))
val_rows, train_rows = rows[:n_val], rows[n_val:]
chat_len = {}
for r in rows:
    chat_len[r["instruction"]] = len(render(r["instruction"], r["output"]))
print(f"数据 {len(rows)} 行 = 训练 {len(train_rows)} + 验证 {len(val_rows)}；"
      f"最长 chat {max(chat_len.values())} token")
print(f"验证集最大 batch 长 {max(len(render(r['instruction'], r['output'])) for r in val_rows)}")

per_epoch = []
for ep in range(epochs):
    rng = random.Random(42 + ep)
    order = train_rows[:]
    rng.shuffle(order)
    mx = 0
    for i in range(0, len(order), 4):
        blen = 0
        for item in order[i:i + 4]:
            cl = chat_len[item["instruction"]]
            if rng.random() < 0.5:
                prefix = sample_prefix(other_rows, rng)
            else:
                prefix = []
            blen = max(blen, len(prefix) + NUM_VIRTUAL_TOKENS + cl)
        mx = max(mx, blen)
    per_epoch.append(mx)
    print(f"epoch {ep+1}/{epochs}  max_batch_len {mx}", flush=True)

first, second = per_epoch[:10], per_epoch[10:]
print(f"\nepoch 1~10 最大 {max(first)}   epoch 11~20 最大 {max(second) if second else '-'}")
