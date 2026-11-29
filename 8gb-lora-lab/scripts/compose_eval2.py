# -*- coding: utf-8 -*-
"""统一组合评测 v2：朴素 vs 前缀鲁棒软提示，全走手动 inputs_embeds 路径。

八个配置：
  朴素 [P] [S] [P|S] [S|P]（应复现 compose_eval.txt 的数字 = 路径一致性检验）
  鲁棒 [Pr] [Sr] [Pr|Sr] [Sr|Pr]（CSPD 保险丝是否 load-bearing 的判决实验）

风格量规两把都报：
  v1 标记词（compose_eval.py 原量规，已知不匹配——留作对照）
  v2 结构（长度≤100 且无换行/无 markdown 记号：短口语 vs 长结构化）
答案全文进报告，人工复核兜底。

用法：compose_eval2.py [报告路径]
"""
import json
import pathlib
import re
import sys

import torch
from safetensors.torch import load_file
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")

FMT_RE = re.compile(r"「[^」]+」（第\d+条）")

STYLE_PROBES = [
    "怎么坚持早起？",
    "减肥总是失败怎么办？",
    "工作太累怎么放松？",
    "记性越来越差怎么办？",
    "周末不想出门正常吗？",
]
STYLE_MARKERS = ["兄弟", "哥们", "废", "整", "甭", "咋", "嘛", "得了",
                 "劝你", "听我的", "要我说", "拉倒", "就这", "干脆", "呗"]


def rubric_v1(ans: str) -> bool:
    return any(m in ans for m in STYLE_MARKERS)


def rubric_v2(ans: str) -> bool:
    return len(ans) <= 100 and "\n" not in ans and "##" not in ans \
        and "**" not in ans


def load_w(path: pathlib.Path) -> torch.Tensor:
    d = load_file(str(path))
    return d["prompt_embeddings"]


def ask_manual(tok, model, emb_layer, W, q: str) -> str:
    """[W | chat] 走 inputs_embeds 生成（W 可以是拼接后的 512 向量）。"""
    text = tok.apply_chat_template([{"role": "user", "content": q}],
                                   tokenize=False, add_generation_prompt=True,
                                   enable_thinking=False)
    ids = torch.tensor(tok(text, add_special_tokens=False)["input_ids"],
                       dtype=torch.long, device="cuda").unsqueeze(0)
    we = W.to(device="cuda", dtype=emb_layer.weight.dtype).unsqueeze(0)
    embeds = torch.cat([we, emb_layer(ids)], dim=1)
    attn = torch.ones(embeds.shape[:2], dtype=torch.long, device="cuda")
    with torch.no_grad():
        gen = model.generate(inputs_embeds=embeds, attention_mask=attn,
                             max_new_tokens=150, do_sample=False,
                             repetition_penalty=1.05)
    return tok.decode(gen[0], skip_special_tokens=True).strip()


def main() -> None:
    style_rows = json.loads((ROOT / "data" / "style_sft.json")
                            .read_text(encoding="utf-8"))
    assert not any(r["instruction"] in STYLE_PROBES for r in style_rows)
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    P = load_w(ROOT / "output" / "policy-softprompt" / "adapter_model.safetensors")
    S = load_w(ROOT / "output" / "style-softprompt" / "adapter_model.safetensors")
    Pr = load_w(ROOT / "output" / "policy-softprompt-robust" / "prompt_embeddings.safetensors")
    Sr = load_w(ROOT / "output" / "style-softprompt-robust" / "prompt_embeddings.safetensors")

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()
    emb_layer = model.get_input_embeddings()

    report = [
        "组合评测 v2：朴素 vs 前缀鲁棒（全手动 inputs_embeds 路径，与 compose_eval 交叉验证）",
        f"政策侧 {len(evals)} 题；风格侧 5 题，量规 v1=标记词 / v2=结构（≤100字·无换行·无markdown）",
        "",
    ]

    configs = [
        ("朴素 P", P), ("朴素 S", S),
        ("朴素 P|S", torch.cat([P, S], 0)), ("朴素 S|P", torch.cat([S, P], 0)),
        ("鲁棒 Pr", Pr), ("鲁棒 Sr", Sr),
        ("鲁棒 Pr|Sr", torch.cat([Pr, Sr], 0)), ("鲁棒 Sr|Pr", torch.cat([Sr, Pr], 0)),
    ]
    for name, W in configs:
        print(f"评测 {name}...", flush=True)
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

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "compose_eval2.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===")))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
