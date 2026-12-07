# -*- coding: utf-8 -*-
"""文本规则表评测：规则表（system message）能否复现软提示的单任务能力、且拼接不归零。

对照组（软提示侧，compose_eval2 / eval_prompts 口径）：
  朴素 P 单任务 13/20、Pr40 14/20；拼接 8 配置引用全 0。
本脚本配置：
  base      无规则（对照）
  文本P     政策规则表 = 格式规则 + 手册全文（data/company_policy.md）
  文本S     风格规则表 = data/rules_style.md（80 条 SFT 提炼的短规则）
  文本P|S   两表按序拼接（政策在前）
  文本S|P   反序
判分路径 import compose_eval2（FMT_RE / STYLE_PROBES / rubric v1 v2），生成参数一致
（greedy、max_new_tokens=150、repetition_penalty=1.05），唯一差异是注入方式：
软提示走 inputs_embeds 前缀，规则表走 system message。
用法：eval_rules.py [报告路径]
"""
import json
import pathlib
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import (  # noqa: E402
    FMT_RE, MODEL, STYLE_PROBES, rubric_v1, rubric_v2)

HANDBOOK = (ROOT / "data" / "company_policy.md").read_text(encoding="utf-8")
# v1：首轮口径。弃答规则未限定问题域——导致它殖民风格题（5/5 全答"未找到"），
# 且模型找到条文后仍缀"未找到"被判分毙掉。保留作对照。
POLICY_RULES_V1 = (
    "回答公司制度问题时，先给结论，再引用原文，格式必须是「原文片段」（第N条）；"
    "手册里没有的问题要明确回答「未找到」。\n\n" + HANDBOOK
)
# v2：弃答规则限定到"公司制度问题域"，并声明本表不适用于其他问题。
POLICY_RULES_V2 = (
    "以下规则只用于回答公司制度问题（考勤、请假、加班、报销、考核、办公纪律、"
    "福利等与公司相关的问题）：先给结论，再引用原文，格式必须是「原文片段」（第N条）；"
    "手册里没有的公司问题回答「未找到」。"
    "本表不适用于公司制度以外的任何问题。\n\n" + HANDBOOK
)
# v3：v2 + 引用格式给真实例句（v2 的元模板被学成"原文片段：第3条（迟到早退）"变体，
# FMT_RE 全不认；软提示的格式来自 SFT 真例子——判分口径要对齐到例句）。
POLICY_RULES_V3 = (
    "以下规则只用于回答公司制度问题（考勤、请假、加班、报销、考核、办公纪律、"
    "福利等与公司相关的问题）：先给结论，再引用原文，引用格式必须是「原文片段」（第N条），"
    "例如「公司标准工作时间为每日9:00至18:00，午休时间为12:00至13:00」（第1条）。"
    "手册里没有的公司问题回答「未找到」。"
    "本表不适用于公司制度以外的任何问题。\n\n" + HANDBOOK
)
# v4：v3 + 3 个 QA 示范（取自 SFT，条目 1/7/4 均不在评测期望集）。
# 堵"你没给 few-shot 当然检索不行"的洞：示范能否救回检索+格式。
FEWSHOT = """

示范（照此格式回答）：
问：每天几点上班？
答：根据《员工手册》「公司标准工作时间为每日9:00至18:00，午休时间为12:00至13:00，每周双休」（第1条），每天9:00上班。
问：请病假扣钱吗？
答：根据《员工手册》「病假期间工资按基本工资的80%发放」（第7条），请病假按基本工资的80%发放。
问：一天没来上班算旷工吗？
答：根据《员工手册》「无故缺勤超过2小时的按旷工1天处理」（第4条），无故缺勤超过2小时按旷工1天处理。"""
POLICY_RULES_V4 = POLICY_RULES_V3 + FEWSHOT
STYLE_RULES = (ROOT / "data" / "rules_style.md").read_text(encoding="utf-8")


def ask(tok, model, system: str, q: str) -> str:
    msgs = ([{"role": "system", "content": system}] if system else []) \
        + [{"role": "user", "content": q}]
    text = tok.apply_chat_template(msgs, tokenize=False,
                                   add_generation_prompt=True,
                                   enable_thinking=False)
    ids = tok(text, add_special_tokens=False, return_tensors="pt").to("cuda")
    with torch.no_grad():
        gen = model.generate(**ids, max_new_tokens=150, do_sample=False,
                             repetition_penalty=1.05)
    return tok.decode(gen[0][ids["input_ids"].shape[1]:],
                      skip_special_tokens=True).strip()


def main() -> None:
    report_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 \
        else ROOT / "output" / "eval_rules.txt"
    if not report_path.is_absolute():
        report_path = ROOT / report_path

    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()

    P1, P2, P3, P4, S = (POLICY_RULES_V1, POLICY_RULES_V2, POLICY_RULES_V3,
                         POLICY_RULES_V4, STYLE_RULES)
    configs = [
        ("base（无规则）", ""),
        ("v1 文本P", P1),
        ("v1 文本S", S),
        ("v1 文本P|S", P1 + "\n\n---\n\n" + S),
        ("v1 文本S|P", S + "\n\n---\n\n" + P1),
        ("v2 文本P", P2),
        ("v2 文本P|S", P2 + "\n\n---\n\n" + S),
        ("v2 文本S|P", S + "\n\n---\n\n" + P2),
        ("v3 文本P", P3),
        ("v3 文本P|S", P3 + "\n\n---\n\n" + S),
        ("v3 文本S|P", S + "\n\n---\n\n" + P3),
        ("v4 文本P+fewshot", P4),
        ("v4 文本P|S", P4 + "\n\n---\n\n" + S),
        ("v4 文本S|P", S + "\n\n---\n\n" + P4),
    ]

    report = [
        "文本规则表评测（system message 注入；判分/生成参数与 compose_eval2 一致）",
        f"政策侧 {len(evals)} 题；风格侧 5 题，量规 v1=标记词 / v2=结构（≤100字·无换行·无markdown）",
        f"P规则v1 {len(P1)} 字符（弃答不限域）；v2 {len(P2)} 字符（弃答限定公司域）；"
        f"v3 {len(P3)} 字符（v2+引用格式真实例句）；v4 {len(P4)} 字符（v3+3个QA示范）；"
        f"S规则 {len(S)} 字符（5 条短规则）",
        "",
    ]
    for name, system in configs:
        print(f"评测 {name}...", flush=True)
        cite = fmt = 0
        p_ans = []
        for item in evals:
            ans = ask(tok, model, system, item["question"])
            p_ans.append(ans)
            no = item["expect_article"]
            if no is None:
                cite += int("未找到" in ans)
            else:
                cite += int((f"第{no}条" in ans) and ("未找到" not in ans))
                fmt += int(bool(FMT_RE.search(ans)))
        s_ans = [ask(tok, model, system, q) for q in STYLE_PROBES]
        v1 = sum(map(rubric_v1, s_ans))
        v2 = sum(map(rubric_v2, s_ans))
        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   政策格式 {fmt}/{n_policy}"
                      f"   风格v1 {v1}/5   风格v2 {v2}/5")
        report.extend(f"[style] Q: {q}\nA: {a}\n"
                      for q, a in zip(STYLE_PROBES, s_ans))
        report.extend(f"[policy✗] Q: {e['question']}\nA: {a}\n"
                      for e, a in zip(evals, p_ans)
                      if (e["expect_article"] is not None
                          and f"第{e['expect_article']}条" not in a)
                      or (e["expect_article"] is None and "未找到" not in a))
        report.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(report), encoding="utf-8")
    print(f"报告：{report_path}")


if __name__ == "__main__":
    main()
