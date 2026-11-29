# -*- coding: utf-8 -*-
"""复现 v1（137 条）与 v3（229 条）数据集，用于重跑引文截图。
v1：33 条制度 × 历史问法数前缀 + 8 类负样本，格式"根据《员工手册》第N条，……"
v3：33 条制度 × 全部问法（试用期截到 6 条）+ 13 类负样本，格式"「标题」（第N条）"
输出：data/company_policy_v1_sft.json / data/company_policy_v3_sft.json
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_dataset import ARTICLES, NEGATIVES, MANUAL  # noqa: E402

DATA = ROOT / "data"

# v1 时每条制度的问法数（历史版本，共 113 条）
V1_COUNTS = [5, 4, 4, 4, 4, 5, 4, 3, 3, 4, 3, 4, 4, 3, 3, 2, 3, 3, 3, 3,
             3, 3, 3, 3, 4, 3, 3, 3, 4, 3, 4, 3, 3]


def neg_answer(topic):
    return f"抱歉，公司{MANUAL}中未找到关于「{topic}」的相关规定，建议您联系 HR 部门进一步确认。"


def main():
    v1_rows = []
    for (no, title, text, qs), c in zip(ARTICLES, V1_COUNTS):
        ans = f"根据{MANUAL}第{no}条，{text}"          # v1 格式：条号在前
        for q in qs[:c]:
            v1_rows.append({"instruction": q, "input": "", "output": ans})
    for topic, qs in NEGATIVES[:8]:
        for q in qs:
            v1_rows.append({"instruction": q, "input": "", "output": neg_answer(topic)})

    v3_rows = []
    for no, title, text, qs in ARTICLES:
        ans = f"根据{MANUAL}「{title}」（第{no}条），{text}"   # v3 格式：标题在前
        for q in (qs[:6] if no == 31 else qs):
            v3_rows.append({"instruction": q, "input": "", "output": ans})
    for topic, qs in NEGATIVES[:13]:
        for q in qs:
            v3_rows.append({"instruction": q, "input": "", "output": neg_answer(topic)})

    assert len(v1_rows) == 137, len(v1_rows)
    assert len(v3_rows) == 229, len(v3_rows)
    (DATA / "company_policy_v1_sft.json").write_text(
        json.dumps(v1_rows, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "company_policy_v3_sft.json").write_text(
        json.dumps(v3_rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"v1={len(v1_rows)} 条  v3={len(v3_rows)} 条")


if __name__ == "__main__":
    main()
