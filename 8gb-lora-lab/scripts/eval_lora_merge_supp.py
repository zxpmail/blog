# -*- coding: utf-8 -*-
"""第 11 篇补充对照（审稿后补，堵三个洞）：
  lin2_0       纯 2.0·Δp          —— sum11 的 17→1 是"干扰"还是"总幅度过冲"？
  ties11_d50   TIES w=(1,1) 密度0.5 —— TIES 的设计场景是满额 delta（符号冲突），
  ties11_d20   TIES w=(1,1) 密度0.2   之前跑在 0.5/0.5 下死于稀释、对照无效
  dare11_d50   DARE-TIES w=(1,1) 密度0.5
  dual_mount   双 adapter 同挂前向（不合并）—— 检验 sum11 = 双挂 的"数学等价"在数值路径上成立不成立
判分口径同 eval_lora_merge.py。用法：eval_lora_merge_supp.py [报告路径]
"""
import json
import pathlib
import sys

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
POLICY = str(ROOT / "output" / "company-policy-lora-fix2")
STYLE = str(ROOT / "output" / "company-policy-lora-style")

sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import STYLE_PROBES, rubric_v1, rubric_v2  # noqa: E402
from eval_lora_merge import FMT_RE, ask, merge_into_base  # noqa: E402


def run(tok, model, evals, n_policy):
    cite = fmt = 0
    p_lines = []
    for item in evals:
        ans = ask(tok, model, item["question"])
        no = item["expect_article"]
        if no is None:
            ok = "未找到" in ans
            f_hit = False
        else:
            ok = (f"第{no}条" in ans) and ("未找到" not in ans)
            f_hit = bool(FMT_RE.search(ans))
        cite += int(ok)
        fmt += int(f_hit)
        p_lines.append(f"[{'✓' if ok else '✗'}] Q: {item['question']}\n    A: {ans}\n")
    s_ans = [ask(tok, model, q) for q in STYLE_PROBES]
    return cite, fmt, s_ans, p_lines


def main() -> None:
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    # (名, 类型, 参数)
    configs = [
        ("lin2_0（纯 2.0·Δp）", "merge", ("linear", 2.0, 0.0, None)),
        ("ties11_d50（TIES 1.0/1.0 密度0.5）", "merge", ("ties", 1.0, 1.0, 0.5)),
        ("ties11_d20（TIES 1.0/1.0 密度0.2，CSPD 基线设定）", "merge", ("ties", 1.0, 1.0, 0.2)),
        ("dare11_d50（DARE-TIES 1.0/1.0 密度0.5）", "merge", ("dare_ties", 1.0, 1.0, 0.5)),
        ("dual_mount（双 adapter 同挂前向）", "dual", None),
    ]
    report = ["第 11 篇补充对照（审稿后补）", ""
              "lin2_0 对照 sum11 的 17→1；ties/dare 在满额 1.0/1.0 下才是 TIES 的设计场景；"
              "dual_mount 检验 sum11=双挂 等价在数值路径上成立否", ""]

    for name, kind, param in configs:
        print(f"加载 {name}...", flush=True)
        tok = AutoTokenizer.from_pretrained(MODEL)
        base = AutoModelForCausalLM.from_pretrained(
            MODEL, dtype=torch.bfloat16).to("cuda")
        base.eval()
        m = PeftModel.from_pretrained(base, POLICY, adapter_name="p")
        m.load_adapter(STYLE, adapter_name="s")
        if kind == "merge":
            rule, wp, ws, density = param
            merge_into_base(m, rule, wp, ws, density)
            model = m.unload()
        else:
            m.base_model.set_adapter(["p", "s"])
            print(f"  active_adapters = {m.active_adapters}", flush=True)
            model = m
        model.eval()

        cite, fmt, s_ans, p_lines = run(tok, model, evals, n_policy)
        v1 = sum(map(rubric_v1, s_ans))
        v2 = sum(map(rubric_v2, s_ans))
        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   政策格式 {fmt}/{n_policy}   "
                      f"风格v1 {v1}/5   风格v2 {v2}/5")
        report.extend(f"[style] Q: {q}\nA: {a}\n" for q, a in zip(STYLE_PROBES, s_ans))
        report.extend(p_lines)
        report.append("")
        del m, base, model
        torch.cuda.empty_cache()

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_lora_merge_supp.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===")))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
