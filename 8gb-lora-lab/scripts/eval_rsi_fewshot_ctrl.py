# -*- coding: utf-8 -*-
"""第 14 篇审稿后补的对照：把两处"归因"从推论变成实测。

审稿人（12-20）抓到两处比证据走得远的归因：
  ① "H* 在 test 上比手写 P4 少的 4 分，差的正是被拒掉的 few-shot"——逐题拆，P4 对/H* 错 7 道里
     3 道是拒答题（P4 有弃答规则、H* 一条都没有），政策题净差只有 1。
  ② "few-shot 在 dev 上 +0 被拒，因为 dev 是易问法"——它排第 5 个评估，当时 dev 已到 26/35、
     只剩 4 道非拒答题可救，阈值 +3 要求修好 3/4："易问法不需要它"和"顺序 + 天花板"分不开。
四格对照（全部 base、greedy、判分同 eval_rules）：
  (a) dev 35：H0 + fewshot3            —— 没有格式指令时，few-shot 在易问法 dev 上值多少
  (b) test 20：H* + fewshot3           —— few-shot 叠在进化后 harness 上的边际
  (c) test 20：H* + refuse             —— 被拒的弃答规则单独叠上去值多少
  (d) test 20：H* + fewshot3 + refuse  —— 两条被拒的部件都叠上，能不能追平 P4 的 14
用法：E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/eval_rsi_fewshot_ctrl.py
输出：E:/work/test4/output/eval_rsi_fewshot_ctrl.txt
"""
import io
import json
import pathlib
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import FMT_RE, MODEL  # noqa: E402
from eval_rules import ask  # noqa: E402

STATE = json.loads((ROOT / "output" / "rsi_state.json").read_text(encoding="utf-8"))
H0_TEXT = STATE["components"][0]["text"]
HSTAR_TEXT = "\n\n".join(c["text"] for c in STATE["components"])
CANDS = {n: json.loads((ROOT / "data" / f"rsi_candidates_r{n}.json").read_text(encoding="utf-8"))
         for n in ("1", "2")}
FEWSHOT = next(c["text"] for c in CANDS["1"] if c["name"] == "fewshot3")
REFUSE = next(c["text"] for c in CANDS["1"] if c["name"] == "refuse")
HSTAR_MISSES = {5, 6, 8, 12, 13, 15, 17, 18, 19, 0}   # rsi_loop.txt：base × H* 错题


def score(ans, expect):
    if expect is None:
        return "未找到" in ans
    return (f"第{expect}条" in ans) and ("未找到" not in ans)


def run(tok, model, system, items, label, ref_misses=None):
    cite = fmt = 0
    oks, answers = [], []
    for it in items:
        a = ask(tok, model, system, it["question"])
        ok = score(a, it["expect_article"])
        answers.append(a); oks.append(ok); cite += int(ok)
        if it["expect_article"] is not None:
            fmt += int(bool(FMT_RE.search(a)))
    lines = [f"=== {label}：引用 {cite}/{len(items)}   格式 {fmt}"]
    if ref_misses is not None:
        fixed = [i for i, ok in enumerate(oks) if ok and i in ref_misses]
        broke = [i for i, ok in enumerate(oks) if not ok and i not in ref_misses]
        lines.append(f"  相对 base×H*（10/20）：修回 {len(fixed)} 道 {' '.join(f'P#{i:02d}' for i in fixed)}"
                     f"   弄坏 {len(broke)} 道 {' '.join(f'P#{i:02d}' for i in broke)}")
        for i in fixed + broke:
            lines.append(f"  [P#{i:02d} expect={items[i]['expect_article']}] Q: {items[i]['question']}")
            lines.append(f"           A: {answers[i]}")
    return "\n".join(lines)


def main():
    dev = json.loads((ROOT / "data" / "rsi_dev.json").read_text(encoding="utf-8"))
    test = json.loads((ROOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16).to("cuda")
    model.eval()
    out = ["第 14 篇审稿后对照：few-shot 与弃答规则在 H0 / H* 上的边际（base，greedy，判分同 eval_rules）",
           "参照：H0 dev 3/35、H* dev 26/35；test：H0 1/20、H* 10/20、手写 P4 14/20、无 harness 0/20", ""]
    out.append(run(tok, model, H0_TEXT + "\n\n" + FEWSHOT, dev, "(a) dev：H0 + fewshot3"))
    out.append("")
    out.append(run(tok, model, HSTAR_TEXT + "\n\n" + FEWSHOT, test, "(b) test：H* + fewshot3", HSTAR_MISSES))
    out.append("")
    out.append(run(tok, model, HSTAR_TEXT + "\n\n" + REFUSE, test, "(c) test：H* + refuse", HSTAR_MISSES))
    out.append("")
    out.append(run(tok, model, HSTAR_TEXT + "\n\n" + FEWSHOT + "\n\n" + REFUSE, test,
                   "(d) test：H* + fewshot3 + refuse", HSTAR_MISSES))
    (ROOT / "output" / "eval_rsi_fewshot_ctrl.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
