# -*- coding: utf-8 -*-
"""组合实验（观点三：能力组合不满足交换律）。

把政策软提示和风格软提示的 prompt_embeddings 拼成 512 向量，正逆序各测：
  - 政策侧：20 题引用分 + 格式分（政策能力被风格提示干扰多少）
  - 风格侧：5 道新风格题的"风格命中率"（粗糙关键词量规，口径在报告头声明）

对照组：单政策提示、单风格提示。基线分数另见 eval_softprompt.txt。

用法：compose_eval.py [报告路径]
"""
import json
import pathlib
import re
import sys

import torch
import torch.nn as nn
from peft import PromptTuningConfig, PromptTuningInit, get_peft_model
from safetensors.torch import load_file
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
POLICY_DIR = ROOT / "output" / "policy-softprompt"
STYLE_DIR = ROOT / "output" / "style-softprompt"

FMT_RE = re.compile(r"「[^」]+」（第\d+条）")

# 风格探针题（写作时自拟，运行时断言与 style_sft 训练集不重复）
STYLE_PROBES = [
    "怎么坚持早起？",
    "减肥总是失败怎么办？",
    "工作太累怎么放松？",
    "记性越来越差怎么办？",
    "周末不想出门正常吗？",
]
# 风格量规：毒舌口语标记词（粗糙但可 grep，人工复核答案全文）
STYLE_MARKERS = ["兄弟", "哥们", "废", "整", "甭", "咋", "嘛", "得了",
                 "劝你", "听我的", "要我说", "拉倒", "就这", "干脆", "呗"]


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


def policy_score(tok, model, evals):
    cite = fmt = 0
    answers = []
    for item in evals:
        ans = ask(tok, model, item["question"])
        answers.append(ans)
        no = item["expect_article"]
        if no is None:
            ok = "未找到" in ans
        else:
            ok = (f"第{no}条" in ans) and ("未找到" not in ans)
            fmt += int(bool(FMT_RE.search(ans)))
        cite += int(ok)
    return cite, fmt, answers


def style_score(answers):
    return sum(1 for a in answers if any(m in a for m in STYLE_MARKERS))


def main() -> None:
    # 断言风格探针不在训练集
    style_rows = json.loads((ROOT / "data" / "style_sft.json")
                            .read_text(encoding="utf-8"))
    train_qs = {r["instruction"] for r in style_rows}
    assert not any(q in train_qs for q in STYLE_PROBES), "风格探针与训练集重复！"

    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    policy_w = load_file(str(POLICY_DIR / "adapter_model.safetensors"))
    style_w = load_file(str(STYLE_DIR / "adapter_model.safetensors"))
    p_w = policy_w["prompt_embeddings"]
    s_w = style_w["prompt_embeddings"]
    assert p_w.shape == s_w.shape == (256, 1024), (p_w.shape, s_w.shape)

    tok = AutoTokenizer.from_pretrained(MODEL)
    report = [
        f"组合实验：政策软提示 + 风格软提示（各 256 向量，拼接 512）",
        f"政策侧 {len(evals)} 题（引用分满分 {len(evals)}，格式分满分 {n_policy}）；"
        f"风格侧 5 题新问法，量规=标记词命中（{len(STYLE_MARKERS)} 个毒舌口语标记，"
        "粗糙量规，答案全文见下）",
        "",
    ]

    for name, w in [
        ("单政策 [P]", p_w),
        ("单风格 [S]", s_w),
        ("拼接 政策+风格 [P|S]", torch.cat([p_w, s_w], dim=0)),
        ("拼接 风格+政策 [S|P]", torch.cat([s_w, p_w], dim=0)),
    ]:
        n_tok = w.shape[0]
        base = AutoModelForCausalLM.from_pretrained(
            MODEL, dtype=torch.bfloat16).to("cuda")
        cfg = PromptTuningConfig(
            task_type="CAUSAL_LM", num_virtual_tokens=n_tok,
            prompt_tuning_init=PromptTuningInit.RANDOM,
            tokenizer_name_or_path=MODEL,
        )
        model = get_peft_model(base, cfg).to("cuda")
        model.eval()
        # 找到 n_tok 大小的 prompt embedding 并覆写
        emb = next(m for m in model.modules()
                   if isinstance(m, nn.Embedding) and m.num_embeddings == n_tok)
        emb.weight.data = w.to(emb.weight.dtype).to("cuda")

        print(f"评测 {name}...", flush=True)
        cite, fmt, p_answers = policy_score(tok, model, evals)
        s_answers = [ask(tok, model, q) for q in STYLE_PROBES]
        s_hit = style_score(s_answers)
        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   "
                      f"政策格式 {fmt}/{n_policy}   风格命中 {s_hit}/5")
        report.append("--- 风格探针答案 ---")
        report.extend(f"Q: {q}\nA: {a}\n" for q, a in zip(STYLE_PROBES, s_answers))
        report.append("--- 政策侧错题 ---")
        report.extend(f"Q: {e['question']}\nA: {a}\n"
                      for e, a in zip(evals, p_answers)
                      if (f"第{e['expect_article']}条" not in a)
                      if e["expect_article"] is not None)
        report.append("")
        del model, base
        torch.cuda.empty_cache()

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "compose_eval.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===")))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
