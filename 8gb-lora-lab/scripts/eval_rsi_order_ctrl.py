# -*- coding: utf-8 -*-
"""顺序对照：第 14 篇唯一的因果推论——"few-shot 排第一就会被接受，之后格式指令还能不能 +16 没测"。

把第 1 轮的 6 个候选原样不动、只把 fewshot3 挪到第一位，其余按 rsi_loop.py 同样的规则走：
顺序接受、阈值 dev 引用增益 ≥ +3（相对当时已接受的 harness）、dev 35 题、base、greedy。
记录到独立的状态/账本（rsi_state_fsfirst.json / rsi_loop_fsfirst.txt），不碰原来的。
最后对新 harness H*' 做冻结消融：{base, fix2} × {H*'} on test，与原 H*、手写 P4 并排。

用法：E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/eval_rsi_order_ctrl.py
输出：E:/work/test4/output/rsi_loop_fsfirst.txt、rsi_state_fsfirst.json
"""
import json
import pathlib
import sys

import torch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rsi_loop as L  # noqa: E402  （rsi_loop 已包好 utf-8 stdout）

REPORT = ROOT / "output" / "rsi_loop_fsfirst.txt"
STATE = ROOT / "output" / "rsi_state_fsfirst.json"


def main():
    dev = json.loads((ROOT / "data" / "rsi_dev.json").read_text(encoding="utf-8"))
    test = json.loads((ROOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))
    cands = json.loads((ROOT / "data" / "rsi_candidates_r1.json").read_text(encoding="utf-8"))
    fs = next(c for c in cands if c["name"] == "fewshot3")
    rest = [c for c in cands if c["name"] != "fewshot3"]
    order = [fs] + rest            # few-shot 第一，其余保持原顺序
    assert [c["name"] for c in order] == ["fewshot3", "refuse", "fmt_meta", "title_first",
                                          "conclusion_first", "readback"]

    tok, model = L.load("base")
    lines = ["顺序对照：第 1 轮候选顺序改为 few-shot 第一（原顺序 refuse → fmt_meta → title_first → conclusion_first → fewshot3 → readback）",
             "规则同 rsi_loop.py：顺序接受、阈值 dev 引用增益 ≥ +3（相对当时已接受的 harness）、base、greedy", ""]
    comps = [L.H0]
    t0 = __import__("time").perf_counter()
    cite, fmt, answers, _ = L.evaluate(tok, model, comps, dev)
    lines.append(f"=== H0 基线：dev 引用 {cite}/35  格式 {fmt}")
    accepted = []
    for cand in order:
        import time
        t1 = time.perf_counter()
        trial = comps + [cand]
        c, f, a, _ = L.evaluate(tok, model, trial, dev)
        gain = c - cite
        ok = gain >= L.THRESHOLD
        lines.append(f"  [{'接受' if ok else '拒绝'}] {cand['name']:<16} dev 引用 {c}/35  增益 {gain:+d}  格式 {f}  ({time.perf_counter() - t1:.0f}s)")
        print(lines[-1], flush=True)
        if ok:
            comps, cite, fmt, answers = trial, c, f, a
            accepted.append(cand["name"])
    hstar_fs = [c["name"] for c in comps]
    lines += ["", f"新 harness H*' = {' + '.join(hstar_fs)}（dev {cite}/35）；原 H* = H0 + fmt_meta + title_first（dev 26/35）",
              f"原顺序接受 ['fmt_meta', 'title_first']，新顺序接受 {accepted}", "", "##### 冻结消融（test 20 题）"]
    n_policy = sum(1 for e in test if e["expect_article"] is not None)
    for executor in ("base", "fix2"):
        tok, model = L.load(executor)
        c, f, a, oks = L.evaluate(tok, model, comps, test)
        wrong = [i for i, ok in enumerate(oks) if not ok]
        lines.append(f"  {executor:<4} × H*'（few-shot 第一）   test 引用 {c}/20  格式 {f}/{n_policy}  错题 {' '.join(f'P#{i:02d}' for i in wrong)}")
        print(lines[-1], flush=True)
        del model
        torch.cuda.empty_cache()
    lines += ["", "参照（rsi_loop.txt）：base × H* 10/20（格式 0）、fix2 × H* 11/20（格式 16）；手写 P4 base 14（13）/ fix2 8（7）；fix2 不贴 17"]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    STATE.write_text(json.dumps({"components": comps, "dev_score": cite, "dev_fmt": fmt,
                                 "dev_answers": answers, "accepted": accepted, "order": "fsfirst"},
                                ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"报告：{REPORT}", flush=True)


if __name__ == "__main__":
    main()
