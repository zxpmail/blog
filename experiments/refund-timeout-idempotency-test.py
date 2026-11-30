# -*- coding: utf-8 -*-
"""
实验一：退款超时重试会不会重复扣款 —— 核验《从 0 到 1 构建企业级 AI Agent》的踩坑提示

Claim（被检验的命题，文章原文）:
  "假设 Agent 调了退款接口，结果网络超时了，它根本没法确定这笔退款到底成没成功。
   这时候直接重调，就可能重复退款。退款工具因此得用幂等键、业务流水号和执行状态查询，
   保证同一笔业务不会因为重复请求而动好几次钱。"

  拆成两条可证伪命题：
  (a) 超时后盲目重试，在"服务端已处理但响应丢失"的场景下会重复退款（动账 2 次）；
  (b) 幂等键与状态查询能把动账压到恰好 1 次，且在"请求未达服务端"场景下仍能最终成功（不卡死）。

Method:
  内存模拟支付服务（无网络、无外部依赖），注入两类超时：
    S1 = 请求未到达服务端（服务端根本没处理）
    S2 = 服务端已扣款但响应丢失（客户端只看到超时）
  三种客户端策略 × 两种场景 = 6 组，统计服务端真实动账次数（ledger 长度）：
    A 盲目重试：超时即重调，最多 3 次尝试
    B 幂等键：重试携带同一 idempotency key，服务端按键去重回放
    C 状态查询：超时后先按业务流水号反查状态，已确认则停止重试

Dependencies: 仅标准库。运行: python refund-timeout-idempotency-test.py

Expected:
  A×S1 = 1；A×S2 = 2（重复退款，命题 a 成立）；
  B、C 在 S1、S2 下均恰好 1（命题 b 成立）。

Falsify:
  若 A×S2 恒为 1 → 命题 (a) 不成立（超时重试不会重复扣款，文章的坑不存在）；
  若 B 或 C 出现 0（退款卡死）或 >1（去重失效）→ 命题 (b) 不成立。
"""

import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


class Timeout(Exception):
    pass


class PaymentService:
    """内存支付服务：ledger 记录每一次真实动账，results 是幂等键回放表。"""

    def __init__(self):
        self.ledger = []       # 每次真实动账记一条 (order_id, amount)
        self.results = {}      # idempotency key -> 已返回结果

    def refund(self, order_id, amount, idem_key=None, failure=None):
        # 1) 幂等去重：键已存在 → 回放结果，绝不再动账
        if idem_key is not None and idem_key in self.results:
            return self.results[idem_key]
        # 2) 注入 S1：请求未达服务端
        if failure == "before":
            raise Timeout("request never reached server")
        # 3) 服务端处理：先占键（进入即标记），再动账
        if idem_key is not None:
            self.results[idem_key] = "PENDING"
        self.ledger.append((order_id, amount))
        # 4) 注入 S2：已处理但响应丢失
        if failure == "after":
            if idem_key is not None:
                self.results[idem_key] = "CONFIRMED"
            raise Timeout("response lost after processing")
        if idem_key is not None:
            self.results[idem_key] = "CONFIRMED"
        return "CONFIRMED"

    def query_status(self, order_id):
        """按业务流水号反查（文章："执行状态查询"）。"""
        return "CONFIRMED" if any(o == order_id for o, _ in self.ledger) else "NOT_FOUND"


def run(strategy, scenario):
    """返回该策略在该场景下的真实动账次数。"""
    svc = PaymentService()
    order, amount = "R-1024", 99.0
    fault = {"S1": "before", "S2": "after"}[scenario]
    attempts = [fault, None, None]   # 第一次注入故障，后续最多 2 次重试

    if strategy == "A":
        for f in attempts:
            try:
                svc.refund(order, amount, failure=f)
                break
            except Timeout:
                continue
    elif strategy == "B":
        key = "refund:" + order
        for f in attempts:
            try:
                svc.refund(order, amount, idem_key=key, failure=f)
                break
            except Timeout:
                continue
    elif strategy == "C":
        for f in attempts:
            try:
                svc.refund(order, amount, failure=f)
                break
            except Timeout:
                # 超时 ≠ 失败：先按流水号查状态，已确认就不重试
                if svc.query_status(order) == "CONFIRMED":
                    break

    return len(svc.ledger)


def main():
    scenarios = [("S1", "请求未达服务端"), ("S2", "已处理但响应丢失")]
    strategies = [("A", "盲目重试"), ("B", "幂等键"), ("C", "状态查询")]

    results = {}
    print("=" * 62)
    print("退款超时实验：每格 = 服务端真实动账次数（正确答案恒为 1）")
    print("=" * 62)
    header = "场景".ljust(20) + "".join(f"{n}-{d}".ljust(20) for n, d in strategies)
    print(header)
    for code, label in scenarios:
        row = f"{code} {label}".ljust(20)
        for s, _ in strategies:
            n = run(s, code)
            results[(s, code)] = n
            mark = "✓" if n == 1 else "✗"
            row += f"{n} 次 {mark}".ljust(20)
        print(row)

    print("-" * 62)

    claim_a = results[("A", "S2")] >= 2 and results[("A", "S1")] == 1
    claim_b = all(results[(s, c)] == 1 for s in ("B", "C") for c in ("S1", "S2"))

    print(f"CLAIM (a) 超时盲目重试会重复退款（A×S2 应 =2，实测 {results[('A', 'S2')]}）："
          f"{'PASS' if claim_a else 'FAIL'}")
    print(f"CLAIM (b) 幂等键/状态查询恰好一次且不卡死（B、C 四格应 =1，实测 "
          f"{[results[(s, c)] for s in ('B', 'C') for c in ('S1', 'S2')]}）："
          f"{'PASS' if claim_b else 'FAIL'}")

    assert claim_a and claim_b, "至少一条命题被证伪——返回值与文章主张不符"
    print("\n结论：文章的踩坑提示成立。超时后盲目重调确实会动两次钱；")
    print("      幂等键与状态查询把重复退款压到恰好一次，且两种故障下都能最终成功。")


if __name__ == "__main__":
    main()
