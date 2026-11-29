# -*- coding: utf-8 -*-
"""部署测试：用 LLaMA-Factory ChatModel 加载 基座 / 基座+LoRA，
跑 eval_questions.json 中训练时没出现过的新问法，对比效果并生成报告。"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

from llamafactory.chat import ChatModel  # noqa: E402
from llamafactory.extras.misc import torch_gc  # noqa: E402

# 可选参数：[adapter 路径] [报告输出路径]，默认沿用 r=32 版本
ADAPTER = str(sys.argv[1]) if len(sys.argv) > 1 else str(ROOT / "output" / "company-policy-lora")

BASE_ARGS = dict(
    model_name_or_path=str(ROOT / "models" / "Qwen3-0.6B"),
    template="qwen3_nothink",
    infer_backend="huggingface",
    temperature=0.01,
    max_new_tokens=150,
    repetition_penalty=1.05,
)


def build(adapter: str | None = None) -> ChatModel:
    args = dict(BASE_ARGS)
    if adapter:
        args["adapter_name_or_path"] = adapter
    return ChatModel(args)


def ask(model: ChatModel, q: str) -> str:
    res = model.chat([{"role": "user", "content": q}])
    return res[0].response_text.strip()


def run(model: ChatModel, evals: list) -> tuple[int, list]:
    hits, lines = 0, []
    for item in evals:
        ans = ask(model, item["question"])
        no = item["expect_article"]
        if no is None:  # 制度外问题，应该拒答
            ok = "未找到" in ans
        else:
            ok = (f"第{no}条" in ans) and ("未找到" not in ans)
        hits += int(ok)
        lines.append(f"[{'✓' if ok else '✗'}] Q: {item['question']}\n    A: {ans}\n")
    return hits, lines


def main() -> None:
    evals = json.loads((ROOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))

    print(f"加载基座模型...", flush=True)
    base = build()
    print("基座模型评测中（20 题）...", flush=True)
    hb, lb = run(base, evals)
    del base
    torch_gc()

    print("加载 LoRA 微调模型...", flush=True)
    tuned = build(ADAPTER)
    print("微调模型评测中（20 题）...", flush=True)
    ht, lt = run(tuned, evals)

    report = [
        f"评测 {len(evals)} 题（训练集未见过的新问法）",
        f"基座模型命中 {hb}/{len(evals)}   微调模型命中 {ht}/{len(evals)}",
        "",
        "========== 微调模型回答 ==========",
        *lt,
        "========== 基座模型回答 ==========",
        *lb,
    ]
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output" / "eval_results.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    print(f"\n报告已保存: {out}")


if __name__ == "__main__":
    sys.exit(main())
