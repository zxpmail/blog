# -*- coding: utf-8 -*-
"""渲染 assets/wechat/ 下新做的 HTML 素材为 PNG（复用 make_wechat_assets.shot）。

用法：python scripts/render_wechat_htmls.py [name ...]
不带参数 = 渲染清单里全部尚未出图 / 需要重出的素材。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_wechat_assets import OUT, shot  # noqa: E402

# name -> (bg, pad_css)，与 make_wechat_assets 主流程一致
TARGETS = {
    # 第2篇
    "code-overfit-yaml": ((30, 34, 42), 24),
    "code-exact-match": ((30, 34, 42), 24),
    # 第3篇
    "code-ollama": ((30, 34, 42), 24),
    "code-bandwidth": ((30, 34, 42), 24),
    "card-division": ((255, 255, 255), 26),
    # 第4篇
    "card-nvrtc-keng": ((255, 255, 255), 26),
    "card-fengdi": ((255, 255, 255), 26),
    "code-gemv-tuned": ((30, 34, 42), 24),
    # 第5篇
    "card-jinzita": ((255, 255, 255), 26),
    "code-q4-versions": ((30, 34, 42), 24),
    # 第6篇
    "card-jieti": ((255, 255, 255), 26),
    "code-mingzhong": ((30, 34, 42), 24),
    # 第7篇
    "code-moe-lab": ((30, 34, 42), 24),
    # 第8篇
    "code-apply-judge": ((30, 34, 42), 24),
    "code-splice": ((30, 34, 42), 24),
    # 第9篇
    "code-asserts": ((30, 34, 42), 24),
    "code-base-wrong": ((30, 34, 42), 24),
    "card-ft-cost": ((255, 255, 255), 26),
    # 第10篇
    "code-prompt-mismatch": ((30, 34, 42), 24),
    "code-colonise": ((30, 34, 42), 24),
    "code-collapse": ((30, 34, 42), 24),
    "card-ledger": ((255, 255, 255), 26),
    "card-modes": ((255, 255, 255), 26),
    # 第11篇
    "code-sum11": ((30, 34, 42), 24),
    "code-peft": ((30, 34, 42), 24),
    "card-quota": ((255, 255, 255), 26),
    # 第12篇
    "code-fewshot": ((30, 34, 42), 24),
    "card-ladder": ((255, 255, 255), 26),
    "card-death": ((255, 255, 255), 26),
    # 第13篇
    "code-harness": ((30, 34, 42), 24),
    "card-expire": ((255, 255, 255), 26),
    "card-voice": ((255, 255, 255), 26),
    # 第14篇
    "card-loop": ((255, 255, 255), 26),
    "card-ablation": ((255, 255, 255), 26),
    "card-probe": ((255, 255, 255), 26),
}


def main():
    names = sys.argv[1:] or list(TARGETS)
    ok, fail = [], []
    for name in names:
        if name not in TARGETS:
            print(f"[SKIP] {name}: 不在清单")
            continue
        html_path = os.path.join(OUT, f"{name}.html")
        if not os.path.exists(html_path):
            print(f"[MISS] {html_path}")
            fail.append(name)
            continue
        with open(html_path, encoding="utf-8") as f:
            html = f.read()
        bg, pad = TARGETS[name]
        p = shot(name, html, 790 if name.startswith("card") else 780, bg, pad)
        (ok if p else fail).append(name)
    print(f"\ndone: {len(ok)} ok, {len(fail)} fail" + (f" -> {fail}" if fail else ""))


if __name__ == "__main__":
    main()
