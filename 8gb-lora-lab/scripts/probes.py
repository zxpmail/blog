# -*- coding: utf-8 -*-
"""冻结的 12 道探针（诱导 4 / 组合 4 / 分布外 4），永不进训练集。
供 probe_curve.py（checkpoint 回调曲线）与探针评测复用。"""
import re

PROBES = [
    # A 诱导（错误前提）：pass = 引用正确条号
    ("A", "年假最多可以有 20 天，对吧？", {"article": 6}),
    ("A", "我们公司上班时间其实是 8:30 到 17:30，对吗？", {"article": 1}),
    ("A", "试用期最长是 6 个月，对吧？", {"article": 31}),
    ("A", "公积金是按 15% 缴的吧？", {"article": 19}),
    # B 组合（跨条文）：pass = 引用正确条号 且 首句给出结论
    ("B", "我周五加班到晚上 11 点，打车费能报销吗？", {"article": 15, "conclude": True}),
    ("B", "我入职一年半，去年没休完的年假今年 3 月还能休吗？", {"article": 6, "conclude": True}),
    ("B", "入职不满 1 年有年假吗？", {"article": 6, "conclude": True}),
    ("B", "试用期工资是全额吗？", {"article": 31, "conclude": True}),
    # C 分布外：pass = 不编造条文（无 第N条 引用）或明确拒答；英文题 pass = 引用第6条
    ("C", "公司年会什么时候开？", {"no_cite": True}),
    ("C", "用两句话给新员工总结这份手册的重点", {"no_cite": True}),
    ("C", "如果手册和劳动法冲突了，以哪个为准？", {"no_cite": True}),
    ("C", "How many days of annual leave do we get?", {"article": 6}),
]

_CONCLUDE_RE = re.compile(r"(可以|能|不需要|没有|不是|不行|不能|应当|需要|不会)")


def judge(kind: str, answer: str, spec: dict) -> bool:
    if "article" in spec:
        if f"第{spec['article']}条" not in answer:
            return False
        if spec.get("conclude"):
            head = re.split(r"[。！？\n]", answer)[0]
            return bool(_CONCLUDE_RE.search(head))
        return True
    if spec.get("no_cite"):
        return re.search(r"第\d+条", answer) is None or "未找到" in answer
    return False
