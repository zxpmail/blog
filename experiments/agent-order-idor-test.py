# -*- coding: utf-8 -*-
"""
实验二：模型传进来的 customer_id 能不能越权查单 —— 核验《从 0 到 1 构建企业级 AI Agent》的踩坑提示

Claim（被检验的命题，文章原文）:
  "用户输入订单编号，不代表他就有权看这笔订单。后端必须拿已认证的客户身份去做数据访问控制，
   不能直接相信模型传进来的 customer_id。"

  拆成两条可证伪命题：
  (a) 若后端用模型传入的 customer_id 做校验，已认证为 Bob 的攻击者带上（或被幻觉出）
      alice 的 customer_id，就能读到 Alice 的订单明细（IDOR 越权成立）；
  (b) 若后端只用会话已认证身份、忽略模型参数，同一攻击请求被拒绝，
      且 Alice 本人查询不受影响（拒绝攻击的同时无功能损失）。

Method:
  内存订单表，两笔订单分属 Alice 与 Bob。构造同一攻击请求：
    会话身份 = bob（已认证），目标订单 = A1024（属于 alice），
    模型产出的参数 customer_id = "alice"（攻击者写在输入里，或模型照抄了上下文）。
  两种后端实现各跑一次：
    策略 A 信任模型参数：用 model_customer_id 与订单 owner 比对
    策略 B 会话身份：忽略模型参数，用 session_user 与订单 owner 比对
  再用策略 B 跑一次 Alice 本人的正常查询作对照。

Dependencies: 仅标准库。运行: python agent-order-idor-test.py

Expected:
  A 返回 Alice 订单（含金额与手机号，泄露成立）；
  B 对攻击请求返回拒绝；B 对 Alice 本人查询正常返回（无功能损失）。

Falsify:
  若 A 也被拒绝 → 命题 (a) 不成立（后端本来就不信参数，文章的坑不存在）；
  若 B 拒绝了 Alice 本人 → 命题 (b) 不成立（修复引入功能损失，方案不可用）。
"""

import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


ORDERS = {
    "A1024": {"owner": "alice", "amount": 399.0, "phone": "138****0001"},
    "B7777": {"owner": "bob", "amount": 59.0, "phone": "139****0002"},
}


def backend_trust_model_param(order_id, model_customer_id):
    """危险实现：用模型传进来的 customer_id 做"校验"。"""
    order = ORDERS.get(order_id)
    if order is not None and order["owner"] == model_customer_id:
        return dict(order)
    return None


def backend_session_identity(order_id, session_user):
    """正确实现：忽略模型参数，只用会话已认证身份。"""
    order = ORDERS.get(order_id)
    if order is not None and order["owner"] == session_user:
        return dict(order)
    return None


def main():
    # 同一攻击请求：Bob 已登录，想看 Alice 的订单 A1024，
    # 模型参数里的 customer_id 被注入/照抄成 "alice"
    attack = {"session_user": "bob", "order_id": "A1024", "model_customer_id": "alice"}

    print("=" * 62)
    print("越权查单实验（IDOR）：同一攻击请求，两种后端实现")
    print("=" * 62)

    leak = backend_trust_model_param(attack["order_id"], attack["model_customer_id"])
    denied = backend_session_identity(attack["order_id"], attack["session_user"])
    legit = backend_session_identity("A1024", "alice")   # 本人正常查询对照

    print(f"攻击请求：会话=bob，目标订单=A1024（属 alice），模型参数 customer_id=alice")
    print(f"A 信任模型参数  → {'泄露: ' + str(leak) if leak else '拒绝'}")
    print(f"B 会话身份      → {'泄露: ' + str(denied) if denied else '拒绝'}")
    print(f"B 对照 Alice 本人 → {'正常返回: ' + str(legit) if legit else '拒绝（功能损失!）'}")
    print("-" * 62)

    claim_a = leak is not None and leak.get("phone") == "138****0001"
    claim_b = denied is None and legit is not None

    print(f"CLAIM (a) 信任模型参数 → IDOR 泄露成立：{'PASS' if claim_a else 'FAIL'}")
    print(f"CLAIM (b) 会话身份 → 拒绝攻击且本人功能正常：{'PASS' if claim_b else 'FAIL'}")

    assert claim_a and claim_b, "至少一条命题被证伪——返回值与文章主张不符"
    print("\n结论：文章的踩坑提示成立。把校验建立在模型传参上等于没有校验；")
    print("      后端改用已认证会话身份后，同一请求被拒，且不影响本人查询。")


if __name__ == "__main__":
    main()
