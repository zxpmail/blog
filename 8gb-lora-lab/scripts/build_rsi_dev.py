# -*- coding: utf-8 -*-
"""RSI 循环的 dev 集：循环期间只看 dev，test（原 20 题评测集）留到冻结消融才碰。

dev = 30 道政策题（SFT 里每条制度取 1 行，排除示范来源第 1/4/7 条——few-shot 候选不许偷看 dev）
    + 5 道拒答题（SFT 负样本，避开评测集那三道配车/公租房/下午茶的话题）
期望条号从 SFT 输出的「（第N条）」解析。与评测集问法零重合（断言）。

用法：E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/build_rsi_dev.py
输出：data/rsi_dev.json
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
FEWSHOT_ARTICLES = {1, 4, 7}          # 第 12 篇示范的来源条目
REFUSAL_PICKS = ["有生育慰问金吗？", "公司有食堂吗？", "公司有班车吗？",
                 "公司允许带狗进办公室吗？", "公司给买商业保险吗？"]


def main() -> None:
    sft = json.loads((ROOT / "data" / "company_policy_sft.json").read_text(encoding="utf-8"))
    evals = json.loads((ROOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))
    ev_q = {e["question"].strip() for e in evals}

    by_article: dict[int, list] = {}
    negatives = []
    for r in sft:
        m = re.search(r"（第(\d+)条）", r["output"])
        if m:
            by_article.setdefault(int(m.group(1)), []).append(r["instruction"].strip())
        elif "未找到" in r["output"]:
            negatives.append(r["instruction"].strip())

    dev = []
    for n in sorted(by_article):
        if n in FEWSHOT_ARTICLES:
            continue
        dev.append({"question": by_article[n][0], "expect_article": n, "src": "sft"})
    assert len(dev) == 30, f"非示范条目应有 30 条制度，实得 {len(dev)}"
    for q in REFUSAL_PICKS:
        assert q in negatives, q
        dev.append({"question": q, "expect_article": None, "src": "sft-neg"})

    assert not any(d["question"] in ev_q for d in dev), "dev 与评测集问法重合"
    out = ROOT / "data" / "rsi_dev.json"
    out.write_text(json.dumps(dev, ensure_ascii=False, indent=1), encoding="utf-8")
    n_pol = sum(1 for d in dev if d["expect_article"] is not None)
    print(f"dev: {len(dev)} 题 = {n_pol} 政策 + {len(dev) - n_pol} 拒答 → {out}")
    print("条目覆盖:", sorted(d["expect_article"] for d in dev if d["expect_article"]))


if __name__ == "__main__":
    main()
