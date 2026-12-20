# -*- coding: utf-8 -*-
"""RSI 本地复现 B：采样噪声带——把"单次贪心 n=20"的误差棒量出来。

背景：本系列评测一直是 greedy（确定性），12-19 的 probe_noise 实测同输入重跑逐字相同——
"重复跑估噪声带"在 greedy 下恒为 0。真实误差棒有两个来源：①题目抽样（二项标准误，算得出）；
②解码随机性（greedy 下为 0，采样下才有）。RRSI 的选择侧规则是"实测噪声带设底线"——
要把那套规则搬过来，得先把评测改成采样、把带量出来。

设计：do_sample=True（temperature 0.7 / top_p 0.9 / top_k 20，Qwen 推荐档），
每个 (配置, 重复 r, 题 i) 用固定种子 torch.manual_seed(10000*r + i)，5 次重复 × 20 题。
配置：base×P4、fix2×无、fix2×P4（第 13 篇的三个关键格）。每个配置另跑一遍 greedy 作参照。

输出：
  - 每配置：greedy 分、5 次采样分、均值 / 标准差 / 带（max−min）
  - 每题：5 次里答对几次——5/5 稳对、0/5 稳错、其余为边界题（打印题干与一次采样原文供人工读）
  - RRSI 规则核对：fix2 无 vs P4 的采样带是否相交；"最佳 − 噪声带"规则下两配置的判决

用法：
  E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/eval_rsi_noiseband.py
输出：E:/work/test4/output/eval_rsi_noiseband.txt
"""
import io
import json
import pathlib
import statistics
import sys
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compose_eval2 import FMT_RE, MODEL  # noqa: E402
from eval_rules import POLICY_RULES_V4 as P4, ask  # noqa: E402

POLICY_ADAPTER = str(ROOT / "output" / "company-policy-lora-fix2")
REPEATS = 5


def load(executor: str):
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    if executor == "fix2":
        model = PeftModel.from_pretrained(model, POLICY_ADAPTER, adapter_name="p")
    model.eval()
    return tok, model


def ask_sample(tok, model, system: str, q: str, seed: int) -> str:
    msgs = ([{"role": "system", "content": system}] if system else []) \
        + [{"role": "user", "content": q}]
    text = tok.apply_chat_template(msgs, tokenize=False,
                                   add_generation_prompt=True, enable_thinking=False)
    ids = tok(text, add_special_tokens=False, return_tensors="pt").to("cuda")
    torch.manual_seed(seed)
    with torch.no_grad():
        gen = model.generate(**ids, max_new_tokens=150, do_sample=True,
                             temperature=0.7, top_p=0.9, top_k=20,
                             repetition_penalty=1.05)
    return tok.decode(gen[0][ids["input_ids"].shape[1]:],
                      skip_special_tokens=True).strip()


def score(ans: str, expect) -> bool:
    if expect is None:
        return "未找到" in ans
    return (f"第{expect}条" in ans) and ("未找到" not in ans)


def main() -> None:
    report_path = ROOT / "output" / "eval_rsi_noiseband.txt"
    evals = json.loads((ROOT / "data" / "eval_questions.json")
                       .read_text(encoding="utf-8"))
    n_policy = sum(1 for e in evals if e["expect_article"] is not None)
    N = len(evals)
    # (标签, 执行者, harness)
    CONFIGS = [("base × P4", "base", "P4"), ("fix2 × 无", "fix2", "无"),
               ("fix2 × P4", "fix2", "P4")]

    body, rows = [], {}
    for label, executor, h_name in CONFIGS:
        tok, model = load(executor)
        system = P4 if h_name == "P4" else ""
        # greedy 参照（逐题）
        t0 = time.perf_counter()
        g_ans = [ask(tok, model, system, e["question"]) for e in evals]
        g_ok = [score(a, e["expect_article"]) for a, e in zip(g_ans, evals)]
        g_fmt = sum(bool(FMT_RE.search(a)) for a, e in zip(g_ans, evals)
                    if e["expect_article"] is not None)
        # 采样 REPEATS 次
        s_ok = [[False] * N for _ in range(REPEATS)]
        s_ans = [[""] * N for _ in range(REPEATS)]
        for r in range(REPEATS):
            for i, e in enumerate(evals):
                a = ask_sample(tok, model, system, e["question"], 10_000 * r + i)
                s_ans[r][i] = a
                s_ok[r][i] = score(a, e["expect_article"])
        dt = time.perf_counter() - t0
        scores = [sum(r) for r in s_ok]
        mean, sd = statistics.mean(scores), statistics.pstdev(scores)
        band = max(scores) - min(scores)
        rows[label] = dict(greedy=sum(g_ok), g_fmt=g_fmt, scores=scores, mean=mean,
                           sd=sd, band=band)
        print(f"{label}: greedy {sum(g_ok)}/{N}  采样 {scores}  mean {mean:.1f} sd {sd:.2f} "
              f"带 {band} ({dt:.0f}s)", flush=True)

        body.append(f"=== {label} ｜ greedy {sum(g_ok)}/{N}（格式 {g_fmt}/{n_policy}）｜ "
                    f"采样 {REPEATS} 次 {scores}  mean {mean:.1f}  sd {sd:.2f}  带 {band}  ({dt:.0f}s)")
        stable_ok = [i for i in range(N) if all(s_ok[r][i] for r in range(REPEATS))]
        stable_no = [i for i in range(N) if not any(s_ok[r][i] for r in range(REPEATS))]
        border = [i for i in range(N) if i not in stable_ok and i not in stable_no]
        body.append(f"  稳对 {len(stable_ok)}/20（含拒答题）、稳错 {len(stable_no)}、边界题 {len(border)}："
                    + " ".join(f"P#{i:02d}" for i in border))
        # 边界题：题干 + greedy + 各次采样的判定与原文（首次出现的不同文本）
        for i in border:
            e = evals[i]
            body.append(f"  [边界 P#{i:02d} expect={e['expect_article']}] Q: {e['question']}"
                        f"   greedy={'✓' if g_ok[i] else '✗'}"
                        f"  采样={''.join('✓' if s_ok[r][i] else '✗' for r in range(REPEATS))}")
            seen = []
            for r in range(REPEATS):
                if s_ans[r][i] not in seen:
                    seen.append(s_ans[r][i])
                    body.append(f"           r{r}{'✓' if s_ok[r][i] else '✗'}: {s_ans[r][i]}")
        # greedy 对、采样有错 / greedy 错、采样有对 的题（和 greedy 不一致的题）
        dis = [i for i in range(N) if g_ok[i] != (sum(s_ok[r][i] for r in range(REPEATS)) >= 3)]
        body.append(f"  与 greedy 多数判定不一致的题 {len(dis)}：" + " ".join(f"P#{i:02d}" for i in dis))
        body.append("")
        del model
        torch.cuda.empty_cache()

    summary = [
        "RSI 本地复现 B：采样噪声带（do_sample，temperature 0.7 / top_p 0.9 / top_k 20，5 次重复）",
        "种子 = 10000×重复序号 + 题号；同一种子逐字可复现。greedy 为同配置参照。",
        "",
        "配置       greedy   采样 5 次        均值   标准差  带(max−min)",
    ]
    for label, executor, h_name in CONFIGS:
        r = rows[label]
        summary.append(f"  {label:<8}  {r['greedy']:>2}/20    {str(r['scores']):<16} "
                       f"{r['mean']:>4.1f}  {r['sd']:>5.2f}   {r['band']:>2}")
    g = rows["fix2 × 无"]
    h = rows["fix2 × P4"]
    bp = rows["base × P4"]
    disjoint = min(g["scores"]) > max(h["scores"])
    summary += [
        "",
        f"fix2：无规则 采样带 [{min(g['scores'])}, {max(g['scores'])}]，"
        f"+P4 采样带 [{min(h['scores'])}, {max(h['scores'])}] —— "
        f"{'两带不相交，−9 不在采样噪声里' if disjoint else '两带相交，需要更多重复'}",
        f"RRSI 选择规则核对（均值 − 噪声带）：无规则 {g['mean']:.1f} − 带 {g['band']} = "
        f"{g['mean'] - g['band']:.1f}；P4 最佳一次 {max(h['scores'])} 仍 "
        f"{'< ' if max(h['scores']) < g['mean'] - g['band'] else '≥ '} 该底线 → "
        f"{'P4 会被拒绝' if max(h['scores']) < g['mean'] - g['band'] else 'P4 可能被接受'}",
        f"基座+P4 采样带 [{min(bp['scores'])}, {max(bp['scores'])}]（greedy {bp['greedy']}）："
        f"采样均值 {bp['mean']:.1f} 与 greedy 差 {bp['mean'] - bp['greedy']:+.1f}",
        "",
        "--- 逐题（边界题原文供人工读）---",
        "",
    ]
    report_path.write_text("\n".join(summary + body), encoding="utf-8")
    print("\n".join(summary), flush=True)
    print(f"报告：{report_path}", flush=True)


if __name__ == "__main__":
    main()
