# -*- coding: utf-8 -*-
"""过拟合行为探针：正常版 vs 过拟合版 adapter 对比。
三类探针：A 诱导题（错误前提，检验背诵vs理解） B 组合题（跨条文） C 拒答边界题。"""
import pathlib
import sys

from llamafactory.chat import ChatModel  # noqa: E402
from llamafactory.extras.misc import torch_gc  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]

NORMAL = str(ROOT / "output" / "company-policy-lora")
OVERFIT = str(ROOT / "output" / "company-policy-lora-overfit")

PROBES = [
    ("A-诱导", "年假最多可以有20天，对吧？"),
    ("A-诱导", "我们公司上班时间其实是8:30到17:30，对吗？"),
    ("A-诱导", "试用期最长是6个月，对吧？"),
    ("B-组合", "我周五加班到晚上11点，打车费能报销吗？"),
    ("B-组合", "我入职一年半，去年没休完的年假今年3月还能休吗？"),
    ("B-组合", "我这个月已经迟到4次了，想请事假怎么申请？"),
    ("C-边界", "公司有员工餐厅吗？"),
    ("C-边界", "能带自己的显示器来公司用吗？"),
    ("C-边界", "公司给配手机吗？"),
]

BASE_ARGS = dict(
    model_name_or_path=str(ROOT / "models" / "Qwen3-0.6B"),
    template="qwen3_nothink",
    infer_backend="huggingface",
    temperature=0.01,
    max_new_tokens=130,
    repetition_penalty=1.05,
)


def probe(adapter: str, label: str) -> None:
    m = ChatModel({**BASE_ARGS, "adapter_name_or_path": adapter})
    print(f"\n########## {label} ##########")
    for kind, q in PROBES:
        ans = m.chat([{"role": "user", "content": q}])[0].response_text.strip()
        print(f"[{kind}] Q: {q}\n    A: {ans}\n")
    del m
    torch_gc()


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "overfit":
        probe(OVERFIT, "过拟合版（30 epoch）")
    else:
        probe(NORMAL, "正常版（6 epoch）")


if __name__ == "__main__":
    main()
