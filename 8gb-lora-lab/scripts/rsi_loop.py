# -*- coding: utf-8 -*-
"""迷你 RSI 循环：权重冻结（base），只进化 harness；Improver 是实验者（不是 0.6B，成文须披露）。

RRSI 的循环缩到最小可复现版：
  H0 = 只有知识（手册全文），没有规则。每轮实验者预注册 ≤6 个候选部件（data/rsi_candidates_rN.json，
  评估前写盘、不许事后改），逐个贴在"当前已接受 harness"上在 dev（35 题）评估；
  接受规则预注册：greedy dev 引用增益 ≥ +3（RSI-B 量到 n=20 采样带 2，n=35 折算 ≈2.6，取整 3）；
  接受即并入 harness，后续候选叠在其上（轮内顺序接受）。test（原 20 题）循环期间不碰。
  循环结束做冻结消融：{H0, H*, 手写 P4} × {base, fix2} 在 test 上各评一遍。

子命令：
  rsi_loop.py round N     评估第 N 轮候选（读 data/rsi_candidates_rN.json），追加账本
  rsi_loop.py final       冻结消融（test 集）
  rsi_loop.py auto        对照：0.6B 自己当 Improver——给它当前 harness 的 6 个失败案例，让它提 5 条规则，评估前 3 条
候选格式（JSON 列表）：{"name": "...", "kind": "system"|"readback", "text": "..."}
状态：output/rsi_state.json（已接受部件 + 当前 dev 分 + 最近一轮 dev 答案）
报告：output/rsi_loop.txt（追加）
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
from compose_eval2 import FMT_RE, MODEL  # noqa: E402
from eval_rules import HANDBOOK, POLICY_RULES_V4 as P4, ask  # noqa: E402

POLICY_ADAPTER = str(ROOT / "output" / "company-policy-lora-fix2")
THRESHOLD = 3
H0 = {"name": "H0_knowledge", "kind": "system",
      "text": "你是公司制度问答助手。以下是《员工手册》全文：\n\n" + HANDBOOK}
SP_RULE = (
    "自检规则（只检查答案的结构，不改内容）：\n"
    "1. 答案里引用了《员工手册》的条文，却没有写「（第N条）」编号——在引用后补上编号。\n"
    "2. 答案里既有条文引用，又出现「未找到」——删掉「未找到」，只保留引用。\n"
    "3. 其余情况一字不改。")
SP_USER = ("你刚才的回答如下：\n{ans}\n\n请按自检规则检查并输出修正后的答案。"
           "只输出答案本身，不要解释。")
STATE = ROOT / "output" / "rsi_state.json"
REPORT = ROOT / "output" / "rsi_loop.txt"


def load(executor: str):
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16).to("cuda")
    if executor == "fix2":
        model = PeftModel.from_pretrained(model, POLICY_ADAPTER, adapter_name="p")
    model.eval()
    return tok, model


def system_of(components: list) -> str:
    return "\n\n".join(c["text"] for c in components if c["kind"] == "system")


def has_readback(components: list) -> bool:
    return any(c["kind"] == "readback" for c in components)


CLAUSE_RE = re.compile(r"^\*\*第(\d+)条（([^）]+)）\*\*\s*(.+)$", re.M)


def handbook_clauses() -> list:
    """[(编号, 标题, 正文)]，供代码级重编号探针用。"""
    return [(int(m.group(1)), m.group(2), m.group(3)) for m in CLAUSE_RE.finditer(HANDBOOK)]


def renumber(ans: str, clauses: list) -> tuple:
    """代码级结构探针：把答案里引用的条文片段匹配回手册，改正编号。
    返回 (新答案, 是否改动)。匹配用最长公共子串（≥8 字），匹配不到就不动。"""
    import difflib
    best, best_len = None, 0
    for n, title, text in clauses:
        sm = difflib.SequenceMatcher(None, ans, text, autojunk=False)
        m = sm.find_longest_match(0, len(ans), 0, len(text))
        if m.size > best_len:
            best, best_len = (n, title, text), m.size
    if best is None or best_len < 8:
        return ans, False
    n = best[0]
    nums = re.findall(r"第(\d+)条", ans)
    if nums and all(int(x) == n for x in nums):
        return ans, False
    if nums:
        new = re.sub(r"第\d+条", f"第{n}条", ans)
    else:
        new = ans.rstrip() + f"（第{n}条）"
    return new, True


def evaluate(tok, model, components: list, items: list):
    """返回 (引用分, 格式分, 答案列表, 逐题判定)。
    readback 部件 → 第二遍模型自检；precheck 部件 → 代码编排的"手册有没有"前置判断；
    renumber 部件 → 代码级重编号（不经过模型）。"""
    system = system_of(components)
    kinds = {c["kind"] for c in components}
    answers = []
    if "precheck" in kinds:
        for it in items:
            pre = ask(tok, model, system,
                      f"问题：{it['question']}\n手册里有没有直接规定这个问题？只回答「有」或「没有」。")
            if re.match(r"^\s*没有", pre) or ("没有" in pre[:12] and "有" not in pre.replace("没有", "")[:12]):
                answers.append("未找到。")
            else:
                answers.append(ask(tok, model, system, it["question"]))
    else:
        answers = [ask(tok, model, system, it["question"]) for it in items]
    rb = [c for c in components if c["kind"] == "readback"]
    if rb:
        # 第二遍的规则取 readback 部件自己的 text（第一版误用了写死的 SP_RULE，见 2b）
        rule = rb[-1]["text"]
        sys2 = (system + "\n\n" + rule) if system else rule
        answers = [ask(tok, model, sys2, SP_USER.format(ans=a)) for a in answers]
    if "renumber" in kinds:
        clauses = handbook_clauses()
        answers = [renumber(a, clauses)[0] for a in answers]
    cite = fmt = 0
    oks = []
    for a, it in zip(answers, items):
        no = it["expect_article"]
        if no is None:
            ok = "未找到" in a
        else:
            ok = (f"第{no}条" in a) and ("未找到" not in a)
            fmt += int(bool(FMT_RE.search(a)))
        cite += int(ok)
        oks.append(ok)
    return cite, fmt, answers, oks


def log(lines: list):
    with REPORT.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"components": [H0], "dev_score": None, "dev_fmt": None, "dev_answers": None,
            "accepted": [], "rounds": []}


def save_state(st):
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def ensure_baseline(tok, model, st, dev):
    if st["dev_score"] is None:
        t0 = time.perf_counter()
        cite, fmt, answers, _ = evaluate(tok, model, st["components"], dev)
        st.update(dev_score=cite, dev_fmt=fmt, dev_answers=answers)
        save_state(st)
        log([f"=== H0 基线（dev {len(dev)} 题）：引用 {cite}/{len(dev)}  格式 {fmt}  "
             f"({time.perf_counter() - t0:.0f}s)"])


def cmd_round(n: str):
    dev = json.loads((ROOT / "data" / "rsi_dev.json").read_text(encoding="utf-8"))
    cands = json.loads((ROOT / "data" / f"rsi_candidates_r{n}.json").read_text(encoding="utf-8"))
    assert 1 <= len(cands) <= 6, "每轮候选 ≤ 6"
    tok, model = load("base")
    st = load_state()
    ensure_baseline(tok, model, st, dev)
    names = ", ".join(c["name"] for c in cands)
    log(["", f"##### 第 {n} 轮（{len(cands)} 个候选，预注册于 data/rsi_candidates_r{n}.json）：{names}",
         f"当前 harness：{' + '.join(c['name'] for c in st['components'])}  dev 引用 {st['dev_score']}/{len(dev)}"])
    accepted_this_round = []
    for cand in cands:
        trial = st["components"] + [cand]
        t0 = time.perf_counter()
        cite, fmt, answers, _ = evaluate(tok, model, trial, dev)
        gain = cite - st["dev_score"]
        ok = gain >= THRESHOLD
        tag = "接受" if ok else "拒绝"
        extra = f"（第二遍）" if has_readback(trial) and not has_readback(st["components"]) else ""
        if cand["kind"] == "precheck":
            extra = "（前置判断）"
        elif cand["kind"] == "renumber":
            extra = "（代码重编号）"
        log([f"  [{tag}] {cand['name']:<14} dev 引用 {cite}/{len(dev)}  增益 {gain:+d}  格式 {fmt}"
             f"{extra}  ({time.perf_counter() - t0:.0f}s)  阈值 +{THRESHOLD}"])
        if ok:
            st["components"] = trial
            st["dev_score"], st["dev_fmt"], st["dev_answers"] = cite, fmt, answers
            st["accepted"].append({"round": n, "name": cand["name"], "gain": gain, "kind": cand["kind"]})
            accepted_this_round.append(cand["name"])
            save_state(st)
    st["rounds"].append({"round": n, "candidates": [c["name"] for c in cands],
                         "accepted": accepted_this_round, "dev_score": st["dev_score"]})
    save_state(st)
    log([f"  第 {n} 轮结束：接受 {accepted_this_round or '无'}；harness = "
         f"{' + '.join(c['name'] for c in st['components'])}  dev 引用 {st['dev_score']}/{len(dev)}"])


def cmd_final():
    test = json.loads((ROOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))
    st = load_state()
    n_policy = sum(1 for e in test if e["expect_article"] is not None)
    log(["", "##### 冻结消融（test = 原 20 题评测集，循环期间未碰）",
         f"H* = {' + '.join(c['name'] for c in st['components'])}（dev 引用 {st['dev_score']}/35）"])
    rows = []
    for executor in ("base", "fix2"):
        tok, model = load(executor)
        cells = [("无 harness", []), ("H0", [H0]), ("H*", st["components"]),
                 ("手写 P4（第 12 篇）", [{"name": "P4", "kind": "system", "text": P4}])]
        if executor == "base":
            cells = cells[1:]
        for label, comps in cells:
            t0 = time.perf_counter()
            cite, fmt, answers, oks = evaluate(tok, model, comps, test)
            wrong = [i for i, ok in enumerate(oks) if not ok]
            rows.append((executor, label, cite, fmt, wrong))
            log([f"  {executor:<4} × {label:<16} test 引用 {cite}/20  格式 {fmt}/{n_policy}  "
                 f"错题 {' '.join(f'P#{i:02d}' for i in wrong)}  ({time.perf_counter() - t0:.0f}s)"])
        del model
        torch.cuda.empty_cache()
    d = {(ex, lb): c for ex, lb, c, f, w in rows}
    log(["", f"  迁移/过期：H* 在 base 上 {d[('base', 'H*')]}/20，在 fix2 上 {d[('fix2', 'H*')]}/20"
          f"（fix2 无 harness {d[('fix2', '无 harness')]}/20）；"
          f"手写 P4 在 fix2 上 {d[('fix2', '手写 P4（第 12 篇）')]}/20"])


def cmd_auto():
    """0.6B 自己当 Improver：看当前 harness 的 6 个失败案例，提 5 条规则，评估前 3 条。"""
    dev = json.loads((ROOT / "data" / "rsi_dev.json").read_text(encoding="utf-8"))
    st = load_state()
    tok, model = load("base")
    ensure_baseline(tok, model, st, dev)
    fails = [(it, a) for it, a in zip(dev, st["dev_answers"])
             if not (("未找到" in a) if it["expect_article"] is None
                     else (f"第{it['expect_article']}条" in a and "未找到" not in a))][:6]
    cases = "\n".join(f"问：{it['question']}\n你答：{a[:120]}\n正确条号：第{it['expect_article']}条"
                      if it["expect_article"] else
                      f"问：{it['question']}\n你答：{a[:120]}\n正确：应回答「未找到」"
                      for it, a in fails)
    prompt = ("下面是你回答公司制度问题的失败案例：\n\n" + cases +
              "\n\n请提出 5 条对“回答规则”的修改，让下次答对。每条一行，格式必须是“规则N：……”。"
              "规则要通用，不要直接写出答案。")
    t0 = time.perf_counter()
    out = ask(tok, model, system_of(st["components"]), prompt)
    proposals = [m.group(1).strip() for m in re.finditer(r"规则\s*\d+\s*[：:]\s*(.+)", out)]
    log(["", "##### 对照：0.6B 自己当 Improver（看 6 个失败案例提规则）",
         "失败案例：" + " / ".join(it["question"][:16] for it, _ in fails),
         f"模型输出（{time.perf_counter() - t0:.0f}s，原文）：", out,
         f"解析出 {len(proposals)} 条规则，评估前 {min(3, len(proposals))} 条："])
    for i, p in enumerate(proposals[:3], 1):
        cand = {"name": f"auto_{i}", "kind": "system", "text": p}
        trial = st["components"] + [cand]
        t1 = time.perf_counter()
        cite, fmt, _, _ = evaluate(tok, model, trial, dev)
        log([f"  auto_{i}：「{p}」 → dev 引用 {cite}/{len(dev)}  增益 {cite - st['dev_score']:+d}  "
             f"({time.perf_counter() - t1:.0f}s)"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "round":
        cmd_round(sys.argv[2])
    elif cmd == "final":
        cmd_final()
    elif cmd == "auto":
        cmd_auto()
    else:
        print(__doc__)
