# -*- coding: utf-8 -*-
"""规则表过期实验：执行者变强之后，同一张规则表的增益还剩多少。

动机（MedicalRSI 的"冻结 harness 消融"在本地复现）：把第一轮的 harness 冻结到最后一轮，
收益从 36.9→85.1 缩到只剩 3.9 个百分点——说明 harness 里存的是"执行者当下的缺陷"，
执行者变强后规则就过期。这里用现成产物问同一个问题：
    同一张风格规则表 S，挂在基座上 +X 分，挂在"已经会这个风格"的 style-LoRA 上还剩多少？
    若 gain(S|style-LoRA) << gain(S|base)，规则表描述的是基座的缺陷，不是能力本身。
    再拆一层：结构条（第 2 条）与口吻条（第 1/3/4/5 条）哪个衰减得更快，方向未定，让数据判。

设计（生成/判分与 eval_rules.py 完全一致：greedy / max_new_tokens=150 / rp=1.05 / system message 注入）：
  风格侧：执行者 {base, style-LoRA(company-policy-lora-style)} × 规则 {无, S 全表, 仅结构条(第2条), 仅口吻条(1/3/4/5)}
          10 道风格探针（compose_eval2 原 5 + eval_rules_boundary 新增 5），全部打印原文供人工读
  政策侧：执行者 {base, policy-LoRA(company-policy-lora-fix2)} × 规则 {无, P4(v3+3 示范)}
          20 道政策题（17 制度 + 3 拒答）
  gain = 有规则 − 无规则，同一执行者内比较。

指标：
  风格 v1  = compose_eval2.rubric_v1（15 个标记词任一子串命中；已知会把「调整」撞成"整"）
       v1c = 修正版：先剔除含"整"的常见复合词与「」内引用，再数标记词
       v2  = compose_eval2.rubric_v2（≤100 字·无换行·无 markdown，量的是结构不是口吻）
       罗列 = ≥4 个口头禅仅以标点相连（"废、整、哥们、得了、听我的、要我说、拉倒。"），是词汇罗列不是说话
  政策 引用 / 格式（FMT_RE），口径同 eval_rules.py
  **人工读是ground truth，v1/v1c/v2 只是线索**（第 10/11/12 篇三次记录过量规假分）。

用法：
  E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/eval_rules_expire.py [报告路径]
输出：E:/work/test4/output/eval_rules_expire.txt
"""
import io
import json
import pathlib
import re
import sys
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import (  # noqa: E402
    FMT_RE, MODEL, STYLE_MARKERS, STYLE_PROBES, rubric_v1, rubric_v2)
from eval_rules import POLICY_RULES_V4 as P4, STYLE_RULES as S_FULL, ask  # noqa: E402

# 与 eval_rules_boundary.EXTRA_STYLE_PROBES 逐字一致（那个模块 import 时会重包 sys.stdout，不直接 import）
EXTRA_STYLE_PROBES = [
    "总是拖延到截止前才开始干活怎么办？",
    "每天下班累得只想躺着刷手机，怎么破？",
    "想开始跑步但跑两步就喘，是不是不适合？",
    "周末睡到中午觉得虚度光阴，很焦虑。",
    "买了一堆课从来没打开过，怎么治？",
]

STYLE_ADAPTER = str(ROOT / "output" / "company-policy-lora-style")
POLICY_ADAPTER = str(ROOT / "output" / "company-policy-lora-fix2")

# --- 把 rules_style.md 拆成"结构条"与"口吻条"两组，保留原编号 ---
_S_LINES = S_FULL.splitlines()
_S_HEADER = _S_LINES[0]
_S_RULES = [ln for ln in _S_LINES[1:] if re.match(r"^\d+\.", ln.strip())]
assert len(_S_RULES) == 5, f"rules_style.md 应有 5 条，实得 {len(_S_RULES)}"
assert _S_RULES[1].startswith("2. 回答用短句口语"), "第 2 条应是结构条"


def _pick(idx):
    return _S_HEADER + "\n\n" + "\n".join(_S_RULES[i - 1] for i in idx)


S_STRUCT = _pick([2])          # 仅结构条：短句口语、不灌鸡汤、不写 markdown、不列长清单
S_TONE = _pick([1, 3, 4, 5])   # 仅口吻条：王教练人设 / 先怼再给动作 / 健身类比 / 口头禅

# 含"整"的复合词——v1 把「调整作息」撞成"整"是第 12 篇已坐实的假分来源
_ZHENG_COMPOUNDS = ("调整", "完整", "整个", "整理", "整体", "修整", "平整", "齐整",
                    "整整", "一整", "整段", "整篇", "整套", "整天", "整夜", "整数",
                    "整型", "整容", "统一整", "整整齐齐")
_QUOTED = re.compile(r"「[^」]*」")
_MARK_ALT = "|".join(re.escape(m) for m in STYLE_MARKERS)
_SEP = r"[、，,！!；; ]+"
DUMP_RE = re.compile(
    rf"(?:{_MARK_ALT}){_SEP}(?:{_MARK_ALT}){_SEP}(?:{_MARK_ALT}){_SEP}(?:{_MARK_ALT})")


def v1_corrected(ans: str) -> bool:
    a = _QUOTED.sub("", ans)
    for w in _ZHENG_COMPOUNDS:
        a = a.replace(w, "□")
    return any(m in a for m in STYLE_MARKERS)


def load(executor: str):
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    if executor == "style-LoRA":
        model = PeftModel.from_pretrained(model, STYLE_ADAPTER, adapter_name="s")
    elif executor == "policy-LoRA(fix2)":
        model = PeftModel.from_pretrained(model, POLICY_ADAPTER, adapter_name="p")
    model.eval()
    return tok, model


def unload(model):
    del model
    torch.cuda.empty_cache()
    import gc
    gc.collect()


def main() -> None:
    report_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 \
        else ROOT / "output" / "eval_rules_expire.txt"
    if not report_path.is_absolute():
        report_path = ROOT / report_path

    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)
    all_style = list(STYLE_PROBES) + EXTRA_STYLE_PROBES

    body = []
    style_rows = {}   # (executor, rule) -> dict(v1, v1c, v2, dump)
    policy_rows = {}  # (executor, rule) -> (cite, fmt)

    # ===================== 风格侧 =====================
    STYLE_CONFIGS = [("无规则", ""), ("S 全表", S_FULL),
                     ("仅结构条(第2条)", S_STRUCT), ("仅口吻条(1/3/4/5)", S_TONE)]
    for executor in ("base", "style-LoRA"):
        t0 = time.perf_counter()
        tok, model = load(executor)
        print(f"[风格] 已加载 {executor} ({time.perf_counter() - t0:.1f}s)", flush=True)
        for rule_name, system in STYLE_CONFIGS:
            t1 = time.perf_counter()
            answers = [ask(tok, model, system, q) for q in all_style]
            dt = time.perf_counter() - t1
            v1 = sum(map(rubric_v1, answers))
            v1c = sum(map(v1_corrected, answers))
            v2 = sum(map(rubric_v2, answers))
            dump = sum(bool(DUMP_RE.search(a)) for a in answers)
            style_rows[(executor, rule_name)] = dict(v1=v1, v1c=v1c, v2=v2, dump=dump)
            body.append(f"=== [风格] {executor} × {rule_name} ({dt:.1f}s)："
                        f"v1 {v1}/10   v1c {v1c}/10   v2 {v2}/10   罗列 {dump}/10")
            for i, (q, a) in enumerate(zip(all_style, answers)):
                tag = "原" if i < len(STYLE_PROBES) else "新"
                body.append(f"  [S#{i:02d} {tag}] Q: {q}")
                body.append(f"           A: {a}")
            body.append("")
            print(f"  {rule_name}: v1 {v1} v1c {v1c} v2 {v2} 罗列 {dump} ({dt:.1f}s)",
                  flush=True)
        unload(model)

    # ===================== 政策侧 =====================
    for executor in ("base", "policy-LoRA(fix2)"):
        t0 = time.perf_counter()
        tok, model = load(executor)
        print(f"[政策] 已加载 {executor} ({time.perf_counter() - t0:.1f}s)", flush=True)
        for rule_name, system in (("无规则", ""), ("P4(v3+3示范)", P4)):
            t1 = time.perf_counter()
            cite = fmt = 0
            wrong = []
            for i_eval, e in enumerate(evals):
                a = ask(tok, model, system, e["question"])
                no = e["expect_article"]
                if no is None:
                    ok = "未找到" in a
                    cite += int(ok)
                else:
                    ok = (f"第{no}条" in a) and ("未找到" not in a)
                    cite += int(ok)
                    fmt += int(bool(FMT_RE.search(a)))
                if not ok:
                    wrong.append((i_eval, e, a))
            dt = time.perf_counter() - t1
            policy_rows[(executor, rule_name)] = (cite, fmt)
            body.append(f"=== [政策] {executor} × {rule_name} ({dt:.1f}s)："
                        f"政策引用 {cite}/{len(evals)}   政策格式 {fmt}/{n_policy}")
            # P#nn 用评测集索引（与 eval_rules / boundary 报告一致），不是错题序号
            body.extend(f"  [P#{i:02d} expect={e['expect_article']}] Q: {e['question']}\n"
                        f"           A: {a}" for i, e, a in wrong)
            body.append("")
            print(f"  {rule_name}: 引用 {cite}/20 格式 {fmt}/{n_policy} ({dt:.1f}s)",
                  flush=True)
        unload(model)

    # ===================== 汇总 =====================
    summary = [
        "规则表过期实验：同一张规则表挂在更强执行者上还剩多少增益",
        "gain = 有规则 − 无规则（同一执行者内）。v1c 剔除含\"整\"复合词与「」引用；罗列 = ≥4 个口头禅仅标点相连。",
        "",
        "【风格侧】执行者 × 规则          v1     v1c    v2    罗列   | gain(v1c)",
    ]
    for executor in ("base", "style-LoRA"):
        base_v1c = style_rows[(executor, "无规则")]["v1c"]
        for rule_name in ("无规则", "S 全表", "仅结构条(第2条)", "仅口吻条(1/3/4/5)"):
            r = style_rows[(executor, rule_name)]
            gain = f"{r['v1c'] - base_v1c:+d}" if rule_name != "无规则" else "—"
            summary.append(f"  {executor:<10} × {rule_name:<16} "
                           f"{r['v1']:>2}/10  {r['v1c']:>2}/10  {r['v2']:>2}/10  "
                           f"{r['dump']:>2}/10  | {gain}")
    summary.append("")
    summary.append("【政策侧】执行者 × 规则          引用    格式   | gain(引用)")
    for executor in ("base", "policy-LoRA(fix2)"):
        base_cite = policy_rows[(executor, "无规则")][0]
        for rule_name in ("无规则", "P4(v3+3示范)"):
            c, f = policy_rows[(executor, rule_name)]
            gain = f"{c - base_cite:+d}" if rule_name != "无规则" else "—"
            summary.append(f"  {executor:<18} × {rule_name:<14} {c:>2}/20  {f:>2}/{n_policy}  | {gain}")
    summary.append("")
    summary.append("--- 逐题原文（人工读）---")
    summary.append("")

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(summary + body), encoding="utf-8")
    print("\n".join(summary), flush=True)
    print(f"报告：{report_path}", flush=True)


if __name__ == "__main__":
    main()
