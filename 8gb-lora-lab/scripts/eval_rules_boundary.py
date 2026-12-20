# -*- coding: utf-8 -*-
"""第 12 篇补实验：拆「文本有分隔线/语义边界所以输家能被读到」猜测 + 风格探针扩到 10 题。

对照设计（全部基于 v4 政策规则表 P4 + 风格规则表 S，判分/生成与 eval_rules.py 完全一致）：
  1. base_sep P|S / S|P   — 原版 `\\n\\n---\\n\\n` 拼接（复现基线 + 记录耗时）
  2. nosep P|S / S|P      — 去掉 `---` 分隔线，直接 `\\n` 拼接（测分隔线是否承重）
  3. xml_route P|S / S|P  — 显式 XML 标签 `<policy_rules>`/`<style_rules>` + 顶部路由声明
                            （测显式语义边界能否救回 P|S 的政策分或 S|P 的风格 0/5）

探针：
  - 政策侧：原 20 题（17 制度 + 3 拒答）
  - 风格侧：原 5 题（STYLE_PROBES）+ 5 道新增日常/生活题（共 10 题），全部打印原文供人工读。

用法：
  E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/eval_rules_boundary.py
输出：E:/work/test4/output/eval_rules_boundary.txt
"""
import io
import json
import pathlib
import sys
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import FMT_RE, MODEL, STYLE_PROBES, rubric_v1, rubric_v2  # noqa: E402
from eval_rules import POLICY_RULES_V4 as P4, STYLE_RULES as S, ask  # noqa: E402

EXTRA_STYLE_PROBES = [
    "总是拖延到截止前才开始干活怎么办？",
    "每天下班累得只想躺着刷手机，怎么破？",
    "想开始跑步但跑两步就喘，是不是不适合？",
    "周末睡到中午觉得虚度光阴，很焦虑。",
    "买了一堆课从来没打开过，怎么治？",
]

ROUTE_HEADER = (
    "你同时拥有两套互不干扰的规则模块：\n"
    "1. 遇到公司制度问题（考勤、请假、加班、报销、考核、办公纪律、福利等），只按 <policy_rules> 回答，不要用教练口吻。\n"
    "2. 遇到日常、生活、习惯、健身、情绪等非公司制度问题，只按 <style_rules> 回答，绝对不要引用《员工手册》或说「未找到」。\n\n"
)


def main() -> None:
    report_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 \
        else ROOT / "output" / "eval_rules_boundary.txt"
    if not report_path.is_absolute():
        report_path = ROOT / report_path

    evals = json.loads((ROOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)
    all_style = list(STYLE_PROBES) + EXTRA_STYLE_PROBES

    t0 = time.perf_counter()
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()
    load_s = time.perf_counter() - t0
    print(f"模型加载完成 ({load_s:.1f}s)", flush=True)

    xml_p = f"<policy_rules>\n{P4}\n</policy_rules>"
    xml_s = f"<style_rules>\n{S}\n</style_rules>"

    configs = [
        ("v4 基线(---) P|S", P4 + "\n\n---\n\n" + S),
        ("v4 基线(---) S|P", S + "\n\n---\n\n" + P4),
        ("v4 去分隔线 P|S", P4 + "\n" + S),
        ("v4 去分隔线 S|P", S + "\n" + P4),
        ("v4 XML+路由 P|S", ROUTE_HEADER + xml_p + "\n\n" + xml_s),
        ("v4 XML+路由 S|P", ROUTE_HEADER + xml_s + "\n\n" + xml_p),
    ]

    report = [
        "第 12 篇补实验：边界/分隔线对照 + 10 题风格探针",
        f"政策侧 {len(evals)} 题（{n_policy} 制度 + {len(evals) - n_policy} 拒答）；风格侧 {len(all_style)} 题（前 5 原题 + 后 5 新题）",
        "",
    ]

    for name, system in configs:
        tc = time.perf_counter()
        print(f"评测 {name}...", flush=True)
        cite = cite_policy = cite_refuse = fmt = 0
        wrong_lines = []
        for idx, item in enumerate(evals):
            ans = ask(tok, model, system, item["question"])
            no = item["expect_article"]
            if no is None:
                ok = "未找到" in ans
                cite_refuse += int(ok)
            else:
                ok = (f"第{no}条" in ans) and ("未找到" not in ans)
                cite_policy += int(ok)
                fmt += int(bool(FMT_RE.search(ans)))
            cite += int(ok)
            if not ok:
                wrong_lines.append(f"  [P#{idx:02d} expect={no}] Q: {item['question']} -> {ans}")

        s_ans = [ask(tok, model, system, q) for q in all_style]
        v1_5 = sum(map(rubric_v1, s_ans[:5]))
        v1_10 = sum(map(rubric_v1, s_ans))
        v2_10 = sum(map(rubric_v2, s_ans))
        dt = time.perf_counter() - tc

        summary = (
            f"=== {name} ({dt:.1f}s)：政策引用 {cite}/{len(evals)} "
            f"(制度 {cite_policy}/{n_policy} + 拒答 {cite_refuse}/{len(evals)-n_policy})   "
            f"政策格式 {fmt}/{n_policy}   风格v1 {v1_5}/5 ({v1_10}/10)   风格v2 {v2_10}/10"
        )
        print(summary, flush=True)
        report.append(summary)
        report.append("--- 风格 10 题原文（人工读）---")
        for i, (q, a) in enumerate(zip(all_style, s_ans)):
            tag = "原" if i < 5 else "新"
            report.append(f"  [S#{i:02d} {tag}] Q: {q}\n           A: {a}")
        if wrong_lines:
            report.append("--- 政策错题 ---")
            report.extend(wrong_lines)
        report.append("")

    report_path.write_text("\n".join(report), encoding="utf-8")
    print(f"已写入 {report_path} (总耗时 {time.perf_counter() - t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
