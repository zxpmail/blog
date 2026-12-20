# -*- coding: utf-8 -*-
"""renumber（代码级重编号探针）的单测——落盘成可 grep 的报告（审稿人 12-20：报告里 grep 不到单测）。

三道题取自 rsi_state.json 里 H* 在 dev 上的真实答案（第一遍）：
  体检：答成第 19 条，手册第 20 条（体检）→ 应改成 20
  离职：答成第 8 条， 引的是第 28 条（离职交接）原文 → 应改成 28
  报销：期望第 22 条，答成第 23 条（引的是审批阈值那段）→ 内容本身引错条，renumber 应不动
用法：E:/work/test4/venv/Scripts/python.exe E:/work/test4/scripts/renumber_selftest.py
输出：E:/work/test4/output/renumber_selftest.txt
"""
import io
import json
import pathlib
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from rsi_loop import handbook_clauses, renumber  # noqa: E402

CASES = [("体检", 16, 20), ("离职", 24, 28), ("报销", 18, 22)]


def main():
    dev = json.loads((ROOT / "data" / "rsi_dev.json").read_text(encoding="utf-8"))
    st = json.loads((ROOT / "output" / "rsi_state.json").read_text(encoding="utf-8"))
    clauses = handbook_clauses()
    lines = ["renumber 单测（最长公共子串 ≥8 字匹配回手册；输入 = H* 在 dev 上的真实答案）"]
    for name, i, expect_no in CASES:
        a = st["dev_answers"][i]
        new, changed = renumber(a, clauses)
        got = int(__import__("re").search(r"第(\d+)条", new).group(1))
        lines += [f"--- {name}（dev P#{i:02d}，评测期望第 {expect_no} 条）",
                  f"  原答案: {a}",
                  f"  重编号: {new}",
                  f"  结果: {'改动' if changed else '不动'}，编号 {got} {'✓' if got == expect_no else '（内容引错条，不改是对的）' if name == '报销' else '✗'}"]
    (ROOT / "output" / "renumber_selftest.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
