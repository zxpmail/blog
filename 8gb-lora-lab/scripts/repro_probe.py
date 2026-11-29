# -*- coding: utf-8 -*-
"""重跑引文截图用的探针。用法: python scripts/repro_probe.py v1|v3 <adapter路径>"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

from llamafactory.chat import ChatModel  # noqa: E402

BASE_ARGS = dict(
    model_name_or_path=str(ROOT / "models" / "Qwen3-0.6B"),
    template="qwen3_nothink",
    infer_backend="huggingface",
    temperature=0.01,
    max_new_tokens=150,
    repetition_penalty=1.05,
)

QUESTIONS = {
    "v1": ["年假有几天？", "有餐补吗？", "公司上班时间是几点到几点？",
           "公积金缴纳比例是多少？", "请病假需要提供什么材料？", "公司有食堂吗？"],
    "v3": ["能申请公租房吗？", "公司有配车吗？", "有免费下午茶吗？"],
}


def main():
    which = sys.argv[1]
    adapter = sys.argv[2]
    model = ChatModel({**BASE_ARGS, "adapter_name_or_path": str(ROOT / adapter)})
    for q in QUESTIONS[which]:
        ans = model.chat([{"role": "user", "content": q}])[0].response_text.strip()
        print(f"Q: {q}\nA: {ans}\n", flush=True)


if __name__ == "__main__":
    main()
