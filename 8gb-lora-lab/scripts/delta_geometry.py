# -*- coding: utf-8 -*-
"""Δ 几何（第 11 篇）：两条 delta 的夹角与合并后的真实范数。

回答两个问题：
1. 正文"sum11 的总范数只有约 1.6 倍"是同向上界还是实测？—— 逐层算 <Δp, Δs>，给全局余弦
2. sum11 / (0.9,0.9) / (0.7,0.7) / (0.5,0.5) 合并后的范数相当于纯政策的几倍？
   （对照纯幅度曲线 1.0→17、2.0→8，这个倍数决定"过冲"这笔账能有多大）

用法：delta_geometry.py [报告路径]
"""
import collections
import pathlib
import sys

import torch
from peft import PeftModel
from peft.tuners.lora import LoraLayer
from transformers import AutoModelForCausalLM

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = str(ROOT / "models" / "Qwen3-0.6B")
POLICY = str(ROOT / "output" / "company-policy-lora-fix2")
STYLE = str(ROOT / "output" / "company-policy-lora-style")

sys.path.insert(0, str(ROOT / "scripts"))
from eval_lora_merge import fp32_delta  # noqa: E402


def _new():
    return {"pp": 0.0, "ss": 0.0, "ps": 0.0, "n": 0}


def main() -> None:
    base = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    m = PeftModel.from_pretrained(base, POLICY, adapter_name="p")
    m.load_adapter(STYLE, adapter_name="s")

    G = _new()
    by_mod = collections.defaultdict(_new)
    per_layer = []
    with torch.no_grad():
        for name, mod in m.named_modules():
            if isinstance(mod, LoraLayer) and "p" in mod.lora_A and "s" in mod.lora_A:
                dp = fp32_delta(mod, "p").double()
                ds = fp32_delta(mod, "s").double()
                pp = float((dp * dp).sum())
                ss = float((ds * ds).sum())
                ps = float((dp * ds).sum())
                kind = name.split(".")[-1]
                for d in (G, by_mod[kind]):
                    d["pp"] += pp
                    d["ss"] += ss
                    d["ps"] += ps
                    d["n"] += 1
                per_layer.append((name.replace("base_model.model.model.", ""),
                                  ps / (pp ** 0.5 * ss ** 0.5), pp, ss))

    def cos(d):
        return d["ps"] / (d["pp"] ** 0.5 * d["ss"] ** 0.5)

    def ratio(d, a, b):
        """‖a·Δp + b·Δs‖ / ‖Δp‖（按全局累加的范数算）。"""
        return ((a * a * d["pp"] + b * b * d["ss"] + 2 * a * b * d["ps"]) / d["pp"]) ** 0.5

    r_l2 = (G["ss"] / G["pp"]) ** 0.5
    c = cos(G)
    cs = sorted(x[1] for x in per_layer)
    rep = ["Δ 几何：Δp（政策 fix2）vs Δs（风格）", "",
           "Δ = (α/r)·B@A 全程 fp32，逐层累加用 float64", "",
           f"## 全局（{G['n']} 个同时挂 p/s 的 LoRA 层）",
           f"‖Δp‖² = {G['pp']:.6e}   ‖Δs‖² = {G['ss']:.6e}   <Δp,Δs> = {G['ps']:.6e}",
           f"L2 范数比 ‖Δs‖/‖Δp‖ = {r_l2:.4f}（mean|Δ| 口径是 0.58）",
           f"全局余弦 cos(Δp, Δs) = {c:+.4f}",
           f"逐层余弦：min {cs[0]:+.3f} / 中位 {cs[len(cs) // 2]:+.3f} / "
           f"均值 {sum(cs) / len(cs):+.3f} / max {cs[-1]:+.3f}；"
           f"cos>0.5 的层 {sum(1 for x in cs if x > 0.5)}/{len(cs)}，cos<0 的层 "
           f"{sum(1 for x in cs if x < 0)}/{len(cs)}",
           "",
           "## 合并后的范数倍数（相对 ‖Δp‖；纯幅度曲线 1.0→17、2.0→8）",
           f"sum11    (1.0,1.0)：{ratio(G, 1.0, 1.0):.3f}×   "
           f"（同向上界 1+r = {1 + r_l2:.3f}，正交下界 √(1+r²) = {(1 + r_l2 ** 2) ** 0.5:.3f}）",
           f"lin090_09 (0.9,0.9)：{ratio(G, 0.9, 0.9):.3f}×",
           f"lin070_07 (0.7,0.7)：{ratio(G, 0.7, 0.7):.3f}×",
           f"lin5050   (0.5,0.5)：{ratio(G, 0.5, 0.5):.3f}×",
           f"lin7030   (0.7,0.3)：{ratio(G, 0.7, 0.3):.3f}×",
           "",
           "## 按目标模块（余弦 / 范数比 ‖Δs‖/‖Δp‖ / 层数）"]
    for k in sorted(by_mod):
        d = by_mod[k]
        rep.append(f"{k:<12} cos {cos(d):+.3f}   ratio {(d['ss'] / d['pp']) ** 0.5:.3f}   {d['n']} 层")

    rep += ["", "## 逐层余弦最高 5 层 / 最低 5 层"]
    top = sorted(per_layer, key=lambda x: -x[1])[:5]
    bot = sorted(per_layer, key=lambda x: x[1])[:5]
    for tag, lst in (("高", top), ("低", bot)):
        for name, cc, pp, ss in lst:
            rep.append(f"{tag}  {name:<40} cos {cc:+.3f}   ‖Δp‖ {pp ** 0.5:.4f}   ‖Δs‖ {ss ** 0.5:.4f}")

    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "output" / "eval_lora_merge_geometry.txt"
    out.write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
