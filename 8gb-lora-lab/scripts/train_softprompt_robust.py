# -*- coding: utf-8 -*-
"""前缀鲁棒版软提示训练（CSPD 的 Prefix-robust Training 复现）。

与 train_softprompt.py 的区别：软提示不再总在序列开头——一半样本在它前面
垫 128~256 token 的"其他领域问题"文本（不算 loss、推理时不用），教会提示
在任意前置上下文后仍能工作。这是 CSPD 论文为拼接组合准备的保险丝。

peft 的 PromptTuning 包装器只会把虚拟 token 插在最前，无法表达"提示不在
位置 0"，故本脚本绕开 peft：W 为裸 nn.Parameter，forward 走 inputs_embeds
拼接 [prefix_emb | W | chat_emb]。

用法：train_softprompt_robust.py <dataset> <other_dataset> <out_dir> [epochs=20] [prefix_w=<safetensors>]
  other_dataset 传同一份数据 = 论文口径的"同域其他问题"前置（采样时排除当前问题）；
  传另一领域 = 本文第一版的跨领域裸文本前置。
  prefix_w=<path> = 第 5 参，前置不再是文本而是另一个软提示的 256 个向量（冻结、
  loss 不算），训练布局 [W_other | W | chat] 与拼接 Sr|Pr 完全一致——用来分辨
  "训练时从没见过前面是软提示向量"这条实现差异。给了 prefix_w 时 other_dataset 不再用于前置。
"""
import json
import pathlib
import random
import sys
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
NUM_VIRTUAL_TOKENS = 256
PREFIX_PROB = 0.5          # CSPD：一半样本带前置上下文
PREFIX_MIN, PREFIX_MAX = 128, 256


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def sample_prefix(other_rows, tok, rng, exclude: str | None = None):
    """从其他领域问题采 128~256 token 的前置文本（无模板、裸文本）。
    同域模式下 exclude=当前问题，避免把答案所在的题目垫进前缀。"""
    target = rng.randint(PREFIX_MIN, PREFIX_MAX)
    parts, n = [], 0
    while n < target:
        q = rng.choice(other_rows)["instruction"]
        if exclude is not None and q == exclude:
            continue
        ids = tok(q, add_special_tokens=False)["input_ids"]
        parts.extend(ids)
        n += len(ids)
    return parts[:PREFIX_MAX]


def render(tok, instruction: str, output: str | None) -> list[int]:
    msgs = [{"role": "user", "content": instruction}]
    if output is not None:
        msgs.append({"role": "assistant", "content": output})
    text = tok.apply_chat_template(
        msgs, tokenize=False, add_generation_prompt=(output is None),
        enable_thinking=False)
    return tok(text, add_special_tokens=False)["input_ids"]


def forward_batch(model, emb_layer, tok, rows, other_rows, W, device,
                  rng, train: bool, batch: int = 4, prefix_W=None):
    """拼 [prefix | W | chat] 的 embeds，loss 只算 assistant 段。
    prefix_W 给了的话，带前置的样本前置就是这组冻结的软提示向量，不再采文本。"""
    embeds_list, labels_list, lens = [], [], []
    for item in rows:
        chat = render(tok, item["instruction"], item["output"])
        n_prompt = len(render(tok, item["instruction"], None))
        use_prefix = train and rng.random() < PREFIX_PROB
        if use_prefix and prefix_W is not None:
            prefix_emb = prefix_W.to(emb_layer.weight.dtype)          # (256, h)
        else:
            prefix = sample_prefix(other_rows, tok, rng, exclude=item["instruction"]) \
                if use_prefix else []
            prefix_emb = emb_layer(
                torch.tensor(prefix, dtype=torch.long, device=device))  # (n, h)
        n_prefix = prefix_emb.shape[0]
        labels = [-100] * (n_prefix + NUM_VIRTUAL_TOKENS) + \
            [-100] * n_prompt + chat[n_prompt:]
        we = W.to(emb_layer.weight.dtype)                            # (256, h)
        embeds_list.append(torch.cat(
            [prefix_emb,
             we,
             emb_layer(torch.tensor(chat, dtype=torch.long, device=device))], dim=0))
        labels_list.append(labels)
        lens.append(n_prefix + NUM_VIRTUAL_TOKENS + len(chat))
    maxlen = max(lens)
    h = embeds_list[0].shape[-1]
    embeds = torch.zeros(len(embeds_list), maxlen, h,
                         dtype=embeds_list[0].dtype, device=device)
    labels = torch.full((len(labels_list), maxlen), -100, dtype=torch.long,
                        device=device)
    attn = torch.zeros(len(embeds_list), maxlen, dtype=torch.long, device=device)
    for i, (e, lab) in enumerate(zip(embeds_list, labels_list)):
        embeds[i, :len(e)] = e
        labels[i, :len(lab)] = torch.tensor(lab, device=device)
        attn[i, :len(e)] = 1
    out = model(inputs_embeds=embeds, attention_mask=attn, labels=labels)
    return out


def main() -> None:
    data_path = pathlib.Path(sys.argv[1])
    other_path = pathlib.Path(sys.argv[2])
    out_dir = pathlib.Path(sys.argv[3])
    epochs = int(sys.argv[4]) if len(sys.argv) > 4 else 20
    # 第 5 参 prefix_w=<safetensors>：前置改成另一软提示的向量（冻结）
    prefix_w_path = next((a.split("=", 1)[1] for a in sys.argv[5:]
                          if a.startswith("prefix_w=")), None)

    set_seed(42)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to(device)
    model.config.use_cache = False
    for p in model.parameters():
        p.requires_grad_(False)
    emb_layer = model.get_input_embeddings()

    prefix_W = None
    if prefix_w_path:
        from safetensors.torch import load_file
        prefix_W = load_file(str(ROOT / prefix_w_path))["prompt_embeddings"].to(device)
        prefix_W.requires_grad_(False)
        print(f"前置模式：软提示向量 {tuple(prefix_W.shape)}（冻结），来自 {prefix_w_path}",
              flush=True)

    # 与 peft PromptTuning 对齐：TEXT 初始化用首 token 重复的朴素替代——
    # 这里直接随机初始化（xavier），与 CSPD 从零训一致
    W = torch.empty(NUM_VIRTUAL_TOKENS, emb_layer.weight.shape[1],
                    device=device, dtype=torch.float32)
    torch.nn.init.xavier_normal_(W)
    W.requires_grad_(True)
    n_trainable = W.numel()
    print(f"可训练参数: {n_trainable}（{NUM_VIRTUAL_TOKENS}×"
          f"{emb_layer.weight.shape[1]}，随机初始化）", flush=True)

    rows = json.loads(data_path.read_text(encoding="utf-8"))[:]
    other_rows = json.loads(other_path.read_text(encoding="utf-8"))
    random.Random(42).shuffle(rows)
    n_val = max(1, int(len(rows) * 0.1))
    val_rows, train_rows = rows[:n_val], rows[n_val:]
    print(f"数据 {len(rows)} 行 = 训练 {len(train_rows)} + 验证 {len(val_rows)}；"
          f"前置领域样本 {len(other_rows)} 条", flush=True)

    opt = torch.optim.AdamW([W], lr=1e-3)
    t0 = time.time()
    for ep in range(epochs):
        rng = random.Random(42 + ep)
        order = train_rows[:]
        rng.shuffle(order)
        model.train()
        ep_loss, n = 0.0, 0
        for i in range(0, len(order), 4):
            out = forward_batch(model, emb_layer, tok, order[i:i + 4],
                                other_rows, W, device, rng, train=True,
                                prefix_W=prefix_W)
            out.loss.backward()
            opt.step()
            opt.zero_grad()
            ep_loss += out.loss.item()
            n += 1
        model.eval()
        with torch.no_grad():
            v_loss, v_n = 0.0, 0
            for i in range(0, len(val_rows), 4):
                out = forward_batch(model, emb_layer, tok, val_rows[i:i + 4],
                                    other_rows, W, device, rng, train=False,
                                    prefix_W=prefix_W)
                v_loss += out.loss.item()
                v_n += 1
        print(f"epoch {ep+1}/{epochs}  train_loss {ep_loss/n:.4f}  "
              f"val_loss {v_loss/v_n:.4f}  ({time.time()-t0:.0f}s)", flush=True)

    from safetensors.torch import save_file
    out_dir.mkdir(parents=True, exist_ok=True)
    save_file({"prompt_embeddings": W.detach().cpu().contiguous()},
              str(out_dir / "prompt_embeddings.safetensors"))
    print(f"已保存 {out_dir / 'prompt_embeddings.safetensors'}  "
          f"总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
