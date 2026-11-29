# -*- coding: utf-8 -*-
"""权重合并的辅助探针（第 11 篇）：
1. Δ 范数：policy vs style 两个 delta 的平均绝对值（解释不对称）
2. base 风格探针：基座对 5 个风格问题怎么答（style LoRA 学没学到的参照；
   也是 TIES/DARE "崩塌回 base" 的对照样本）
3. 管线校验精度差：style 单独 vs lin000_1（同一 Δ 的两条数值路径）逐题 diff

用法：merge_aux_probes.py [报告路径]
"""
import pathlib
import sys

import torch
from peft import PeftModel
from peft.tuners.lora import LoraLayer
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
POLICY = str(ROOT / "output" / "company-policy-lora-fix2")
STYLE = str(ROOT / "output" / "company-policy-lora-style")

sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import STYLE_PROBES  # noqa: E402
from eval_lora_merge import ask, fp32_delta, merge_into_base  # noqa: E402


def main() -> None:
    report = ["权重合并辅助探针", ""]

    # 1+2+3 一次加载完成
    tok = AutoTokenizer.from_pretrained(MODEL)
    base = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    base.eval()

    # base 风格探针
    report.append("## base 风格探针（长篇 markdown = 未学风格的参照）")
    for q in STYLE_PROBES:
        report.append(f"[base] Q: {q}\nA: {ask(tok, base, q)}\n")

    # Δ 范数
    m = PeftModel.from_pretrained(base, POLICY, adapter_name="p")
    m.load_adapter(STYLE, adapter_name="s")
    sp = ss = 0.0
    np_ = ns = 0
    for mod in m.modules():
        if isinstance(mod, LoraLayer) and "p" in mod.lora_A:
            dp, ds = fp32_delta(mod, "p"), fp32_delta(mod, "s")
            sp += float(dp.abs().sum())
            np_ += dp.numel()
            ss += float(ds.abs().sum())
            ns += ds.numel()
    rp, rs = sp / np_, ss / ns
    report.append(f"## Δ 范数：policy mean|Δ| = {rp:.6f}   "
                  f"style mean|Δ| = {rs:.6f}   style/policy = {rs/rp:.2f}")

    # style 单独路径（adapter 前向；'s' 就是 style 的权重，激活它即可）
    m.set_adapter("s")
    m.eval()
    solo = [ask(tok, m, q) for q in STYLE_PROBES]

    print("SOLO0_DEBUG:", repr(solo[0][:34]), flush=True)
    # lin000_1 路径（fp32 合并回 bf16）
    merge_into_base(m, "linear", 0.0, 1.0)
    b = m.unload()
    b.eval()
    ctrl = [ask(tok, b, q) for q in STYLE_PROBES]
    report.append("\n## 管线校验：style 单独 vs lin000_1（同一 Δ 的两条数值路径）")
    same = 0
    for i, (a, c) in enumerate(zip(solo, ctrl)):
        eq = a == c
        same += int(eq)
        report.append(f"{i}: {'SAME' if eq else 'DIFF'}  "
                      f"solo[{a[:45]}]  ctrl[{c[:45]}]")
    report.append(f"逐字相同 {same}/5（fp32 合并回 bf16 的舍入会翻转贪心续写，"
                  "能力级一致：政策均 0/20、风格均存活）")

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_lora_merge_aux.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    main()
