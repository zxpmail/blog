# -*- coding: utf-8 -*-
"""权重合并评测：政策 LoRA + 风格 LoRA 在 ΔW 空间合并/求和，对照单独使用。

背景（第 11 篇）：第 10 篇证明软提示"拼接是竞赛"。LoRA 走权重侧，
两个各自能用的 adapter 能不能组合？

配置（全部在 ΔW 空间做任务算术，用 peft merge_utils 的函数，不压回 rank——
peft add_weighted_adapter 的非 SVD 版在 A/B 因子空间 sqrt 加权、有交叉项，
不是干净的 ΔW 平均，故手动合并到 base 权重）：
  policy        政策 fix2 单独（对照）
  style         风格单独（对照）
  lin5050       0.5·Δp + 0.5·Δs
  lin7030       0.7·Δp + 0.3·Δs
  lin3070       0.3·Δp + 0.7·Δs
  ties050       TIES：密度 0.5 剪枝 → 选符号 → disjoint 合并（w 0.5/0.5）
  dareties03    DARE-TIES：随机丢弃密度 0.3 + 重缩放 → TIES（w 0.5/0.5）
  sum11         Δp + Δs（= 双 adapter 同挂的前向等价：forward 线性可加）

判分与第 10 篇同源：
  政策 20 题引用/格式（test_softprompt.py 口径：贪心 + repetition_penalty 1.05）
  风格 5 探针（compose_eval2.py 同一批问题）量规 v1 标记词 / v2 结构，答案全文进报告人工读

用法：eval_lora_merge.py [报告路径]
"""
import json
import pathlib
import re
import sys

import torch
from peft import PeftModel
from peft.tuners.lora import LoraLayer
from peft.utils.merge_utils import dare_ties, task_arithmetic, ties
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
POLICY = str(ROOT / "output" / "company-policy-lora-fix2")
STYLE = str(ROOT / "output" / "company-policy-lora-style")

sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import STYLE_PROBES, rubric_v1, rubric_v2  # noqa: E402

FMT_RE = re.compile(r"「[^」]+」（第\d+条）")


def load_base():
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()
    return tok, model


def ask(tok, model, q: str) -> str:
    text = tok.apply_chat_template([{"role": "user", "content": q}],
                                   tokenize=False, add_generation_prompt=True,
                                   enable_thinking=False)
    enc = tok(text, add_special_tokens=False, return_tensors="pt").to("cuda")
    with torch.no_grad():
        gen = model.generate(**enc, max_new_tokens=150, do_sample=False,
                             repetition_penalty=1.05)
    return tok.decode(gen[0][enc["input_ids"].shape[1]:],
                      skip_special_tokens=True).strip()


def fp32_delta(module: LoraLayer, adapter: str) -> torch.Tensor:
    """Δ = scaling · B @ A，全程 fp32（adapter 存 bf16，直接算会丢精度）。"""
    A = module.lora_A[adapter].weight.float()
    B = module.lora_B[adapter].weight.float()
    return (B @ A) * float(module.scaling[adapter])


def merge_into_base(model, rule: str, wp: float, ws: float,
                    density: float | None = None, seed: int = 0) -> int:
    """手动在 ΔW 空间合并两个 adapter 进 base 权重，返回合并的层数。"""
    torch.manual_seed(seed)
    n = 0
    with torch.no_grad():
        for m in model.modules():
            if isinstance(m, LoraLayer) and "p" in m.lora_A and "s" in m.lora_A:
                deltas = [fp32_delta(m, "p"), fp32_delta(m, "s")]
                w = torch.tensor([wp, ws], dtype=torch.float32,
                                 device=deltas[0].device)
                if rule == "linear":
                    merged = task_arithmetic(deltas, w)
                elif rule == "ties":
                    merged = ties(deltas, w, density=density)
                elif rule == "dare_ties":
                    merged = dare_ties(deltas, w, density=density)
                else:
                    raise ValueError(rule)
                wt = m.base_layer.weight
                wt.copy_((wt.float() + merged).to(wt.dtype))
                n += 1
    return n


def main() -> None:
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)

    # (显示名, 类型, 参数)
    # 类型：solo=单 adapter；merge=手动合并进 base（合并后 unload 掉 adapter）
    configs = [
        ("policy 单独（fix2 对照）", "solo", POLICY),
        ("style 单独（对照）", "solo", STYLE),
        ("lin5050", "merge", ("linear", 0.5, 0.5, None)),
        ("lin7030", "merge", ("linear", 0.7, 0.3, None)),
        ("lin3070", "merge", ("linear", 0.3, 0.7, None)),
        ("ties050", "merge", ("ties", 0.5, 0.5, 0.5)),
        ("dareties03", "merge", ("dare_ties", 0.5, 0.5, 0.3)),
        ("sum11（= 双 adapter 同挂）", "merge", ("linear", 1.0, 1.0, None)),
    ]

    report = [
        "权重合并评测：政策 LoRA × 风格 LoRA（ΔW 空间任务算术，不压 rank）",
        f"政策侧 {len(evals)} 题（{n_policy} 制度内 + {len(evals)-n_policy} 拒答），"
        f"格式分只在制度内题上统计（满分 {n_policy}）；"
        "风格侧 5 探针，量规 v1=标记词 / v2=结构（与第 10 篇 compose_eval2 同源）",
        "生成口径：贪心 + repetition_penalty 1.05（同 test_softprompt.py）",
        "TIES 密度 0.5、DARE-TIES 密度 0.3，权重均为 0.5/0.5；"
        "sum11 = Δp+Δs，前向线性可加故与双 adapter 同挂等价",
        "",
    ]

    for name, kind, param in configs:
        print(f"加载 {name}...", flush=True)
        tok, base = load_base()
        if kind == "solo":
            model = PeftModel.from_pretrained(base, param, adapter_name="p")
            model.eval()
        else:
            rule, wp, ws, density = param
            model = PeftModel.from_pretrained(base, POLICY, adapter_name="p")
            model.load_adapter(STYLE, adapter_name="s")
            n_layers = merge_into_base(model, rule, wp, ws, density)
            print(f"  合并 {n_layers} 层（{rule} {wp}/{ws} density={density}），"
                  "卸载 adapter", flush=True)
            model = model.unload()
            model.eval()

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
            p_lines.append(f"[{'✓' if ok else '✗'}] Q: {item['question']}\n"
                           f"    A: {ans}\n")

        s_ans = [ask(tok, model, q) for q in STYLE_PROBES]
        v1 = sum(map(rubric_v1, s_ans))
        v2 = sum(map(rubric_v2, s_ans))

        report.append(f"=== {name}：政策引用 {cite}/{len(evals)}   "
                      f"政策格式 {fmt}/{n_policy}   "
                      f"风格v1 {v1}/5   风格v2 {v2}/5")
        report.extend(f"[style] Q: {q}\nA: {a}\n"
                      for q, a in zip(STYLE_PROBES, s_ans))
        report.extend(p_lines)
        report.append("")

        del model, base
        torch.cuda.empty_cache()

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_lora_merge.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(l for l in report if l.startswith("===")))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
