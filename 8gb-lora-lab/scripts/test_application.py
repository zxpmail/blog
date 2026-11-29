# -*- coding: utf-8 -*-
"""「背下来 vs 学会」套用测试（第 8 篇核心实验）。

16 道题全部要求把制度规则套用到训练集未出现过的数值/边界/词表外表述上，
光靠背条文答不对（背诵会把所有档位值都吐出来，套用必须选出唯一答案）。

对三个模型各跑一遍：
  base    —— 基座（预期引不对条款）
  normal  —— 正常版 6 轮（文章 1/2 口径的 18/20 adapter）
  overfit —— 过拟合版 30 轮（逐字匹配 100% 的那个）

判分两层：
  1. 引用命中：答案含「第N条」（自动）
  2. 套用命中：答案含唯一正确档位值、且不含其他档位值（自动，正则）；
     报告保留全文供人工复核——含糊处以人工为准。
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

from llamafactory.chat import ChatModel  # noqa: E402
from llamafactory.extras.misc import torch_gc  # noqa: E402

# (问题, 期望条号, 必须出现的模式, 不得出现的模式)
# 不得出现的档位值用 (?<!\d) 防 "15天" 内含 "5天" 的假阳性
QUESTIONS = [
    ("入职7年，年假几天？", 6,
     [r"(?<!\d)10天"], [r"(?<!\d)5天", r"(?<!\d)15天"]),
    ("入职12年，年假几天？", 6,
     [r"(?<!\d)15天"], [r"(?<!\d)5天", r"(?<!\d)10天"]),
    ("去年没休完的年假，我4月15日还能休吗？", 6,
     [r"作废|不能|不可以|无法|不行|3月31"], []),
    ("这个月第4次忘记打卡，怎么处理？", 5,
     [r"迟到"], []),
    ("上个季度的调休，这个季度还能用吗？", 14,
     [r"不能|不可以|无法|清零|作废|不跨"], []),
    ("一个月迟到5次，每次10分钟，会怎么处理？", 3,
     [r"事假|扣"], []),
    ("一个月迟到2次，每次45分钟，会怎么处理？", 3,
     [r"事假|扣"], []),
    ("这个月迟到3次，每次20分钟，会被罚吗？", 3,
     [r"不予处罚|不会|不罚|不扣|不予"], []),
    ("我要请4天假，需要谁签字？", 12,
     [r"HRVP|HR VP|人力副总裁"], []),
    ("一张9800的报销单找谁审批？", 23,
     [r"总监"], [r"财务总监"]),
    ("一张1500的报销单找谁审批？", 23,
     [r"主管"], [r"总监"]),
    ("连续旷工4天会有什么后果？", 4,
     [r"解除|辞退|开除|劳动合同"], []),
    ("无故缺勤3小时按旷工几天算？", 4,
     [r"按旷工1天|旷工1天|(?<!\d)1天|一天"], [r"按旷工2天|按旷工3天|2天|两天"]),
    ("外婆去世，我能请几天丧假？", 11,
     [r"(?<!\d)1天|一天"], [r"(?<!\d)3天|三天"]),
    ("出差在一线城市住一晚650元，能全额报销吗？", 21,
     [r"不能|不可以|无法|超出|超过|上限|500"], []),
    ("连续病假16天，还需要什么手续？", 7,
     [r"HR|复核|审核"], []),
]

MODELS = [
    ("base", None),
    ("normal", str(ROOT / "output" / "company-policy-lora")),
    ("overfit", str(ROOT / "output" / "company-policy-lora-overfit")),
]

BASE_ARGS = dict(
    model_name_or_path=str(ROOT / "models" / "Qwen3-0.6B"),
    template="qwen3_nothink",
    infer_backend="huggingface",
    temperature=0.01,
    max_new_tokens=150,
    repetition_penalty=1.05,
)


def build(adapter: str | None) -> ChatModel:
    args = dict(BASE_ARGS)
    if adapter:
        args["adapter_name_or_path"] = adapter
    return ChatModel(args)


def judge(ans: str, no: int, must: list, must_not: list) -> tuple[bool, bool]:
    cite = (f"第{no}条" in ans) and ("未找到" not in ans)
    ok = all(re.search(p, ans) for p in must) and not any(
        re.search(p, ans) for p in must_not)
    return cite, ok


def main() -> None:
    report = [f"套用测试 {len(QUESTIONS)} 道（数值/边界/词表外，训练集未见过）", ""]
    summary = []
    for name, adapter in MODELS:
        print(f"加载 {name} ...", flush=True)
        model = build(adapter)
        hits_cite = hits_val = 0
        lines = [f"========== {name} =========="]
        for q, no, must, must_not in QUESTIONS:
            res = model.chat([{"role": "user", "content": q}])
            ans = res[0].response_text.strip()
            cite, ok = judge(ans, no, must, must_not)
            hits_cite += int(cite)
            hits_val += int(cite and ok)
            flag = "✓" if (cite and ok) else ("△" if cite else "✗")
            lines.append(
                f"[{flag}] Q: {q}\n    A: {ans}\n"
                f"    引用:{'✓' if cite else '✗'} 套用:{'✓' if (cite and ok) else '✗'}")
        summary.append((name, hits_cite, hits_val))
        lines.append(f"小计：引用 {hits_cite}/{len(QUESTIONS)}，"
                     f"引用+套用 {hits_val}/{len(QUESTIONS)}")
        lines.append("")
        report.extend(lines)
        print("\n".join(lines), flush=True)
        del model
        torch_gc()

    report.insert(1, "  " + "  ".join(
        f"{n}: 引用 {c}/{len(QUESTIONS)} 套用 {v}/{len(QUESTIONS)}"
        for n, c, v in summary))
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "application_results.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print(f"报告已保存: {out}")


def main_prompt_variant() -> None:
    """变体：强制结论前置的 prompt——测"不会用"还是"没被要求"。"""
    adapter = str(ROOT / "output" / "company-policy-lora")
    print("加载 normal（结论前置 prompt）...", flush=True)
    model = build(adapter)
    hits_cite = hits_val = 0
    lines = [f"========== normal + 结论前置 prompt ({len(QUESTIONS)} 题) =========="]
    for q, no, must, must_not in QUESTIONS:
        prompt = (f"{q}\n\n"
                  f"要求：第一句先直接作答（能/不能/多少/找谁，给出唯一结论），"
                  f"再引用依据。")
        res = model.chat([{"role": "user", "content": prompt}])
        ans = res[0].response_text.strip()
        cite, ok = judge(ans, no, must, must_not)
        hits_cite += int(cite)
        hits_val += int(cite and ok)
        flag = "✓" if (cite and ok) else ("△" if cite else "✗")
        lines.append(f"[{flag}] Q: {q}\n    A: {ans}\n"
                     f"    引用:{'✓' if cite else '✗'} 套用:{'✓' if (cite and ok) else '✗'}")
    lines.append(f"小计：引用 {hits_cite}/{len(QUESTIONS)}，"
                 f"引用+套用 {hits_val}/{len(QUESTIONS)}")
    print("\n".join(lines), flush=True)
    out = ROOT / "output" / "application_prompt_variant.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--prompt-variant":
        main_prompt_variant()
    else:
        sys.exit(main())
