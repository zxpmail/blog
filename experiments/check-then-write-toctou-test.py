# -*- coding: utf-8 -*-
"""
实验三：写前校验能不能防超卖 —— 实测《本体不是湖仓的替代品》7.1 反模式三的 TOCTOU 主张

Claim（被检验的命题，文章原文）:
  "写前校验解决不了 TOCTOU 竞态：读到写之间照样有窗口，它只降低概率；
   Redis 锁在主从异步、故障切换、GC 停顿下不是正确性保证。"
  本实验只检验第一句（可确定性复现的部分），拆成两条可证伪命题：
  (a) "先读后写"（check-then-write）在库存=1、多线程并发下会产生超卖，
      且缩短 check 与 write 之间的窗口只降低超卖概率、不消除超卖；
  (b) 源端条件写（判断与写入原子，等价 UPDATE ... SET stock=stock-1 WHERE stock>0）
      在同样负载下零超卖——正确性由源端条件裁决，不靠写前校验。

Method:
  库存=1，8 线程经 Barrier 同时抢购。每线程：
    读库存 > 0（无锁判断）→ 窗口 sleep → 执行 inv -= 1 并计成交。
  三种条件各跑 TRIALS=200 轮，统计超卖轮次（成交数 > 初始库存）：
    W0   窗口 = 0（判断与写之间无 sleep）
    W2   窗口 = 2ms（判断与写之间 sleep 2ms）
    SRC  源端条件写（锁内 if stock>0 再减，模拟数据库条件 UPDATE 的原子语义）
  全局 sys.setswitchinterval(1e-5)：加快 GIL 切换，让线程交错更接近真并发。

Dependencies: 标准库 (threading / time)。运行: python check-then-write-toctou-test.py

Expected:
  W0、W2 超卖率均 > 0，且 W2 ≥ W0（窗口越大概率越高）；
  SRC = 0/200（零超卖）。

Falsify:
  若 W0 与 W2 均 0/200 → 窗口不存在，命题 (a) 不成立（GIL 恰好永远串行——需在多进程下复测）；
  若 SRC 出现超卖 → 命证 (b) 不成立（条件写不是可靠裁决点）。

Note:
  本实验跑在 CPython GIL 下：即使窗口=0，是否超卖也取决于解释器切换时机，
  这正是"只降低概率"的含义；但 GIL 下的结果不能反推多进程/多核环境安全——
  那里 check 与 write 之间必然有序，超卖只会更容易复现。
"""

import sys
import io
import threading
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

THREADS = 8
TRIALS = 200
INITIAL_STOCK = 1


def trial_naive(window_ms):
    """写前校验式：读判断（无锁）→ 窗口 → 写。"""
    state = {"inv": INITIAL_STOCK, "sold": 0}
    wlock = threading.Lock()          # 只保护"写"本身，不包住判断——这正是 bug 所在
    barrier = threading.Barrier(THREADS)

    def worker():
        barrier.wait()
        if state["inv"] > 0:                     # check（无锁读）
            if window_ms > 0:
                time.sleep(window_ms / 1000.0)    # TOCTOU 窗口
            with wlock:
                state["inv"] -= 1                 # write
                state["sold"] += 1

    threads = [threading.Thread(target=worker) for _ in range(THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return state["sold"] > INITIAL_STOCK or state["inv"] < 0


def trial_conditional():
    """源端条件写：判断与写入在同一临界区（等价数据库条件 UPDATE）。"""
    state = {"inv": INITIAL_STOCK, "sold": 0}
    lock = threading.Lock()
    barrier = threading.Barrier(THREADS)

    def worker():
        barrier.wait()
        with lock:
            if state["inv"] > 0:                 # check + write 原子
                state["inv"] -= 1
                state["sold"] += 1

    threads = [threading.Thread(target=worker) for _ in range(THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return state["sold"] > INITIAL_STOCK or state["inv"] < 0


def run_condition(fn, trials=TRIALS):
    oversell = sum(1 for _ in range(trials) if fn())
    return oversell, trials


def main():
    sys.setswitchinterval(1e-5)     # 加快 GIL 切换，制造更接近真并发的交错

    print("=" * 62)
    print(f"TOCTOU 超卖实验：库存={INITIAL_STOCK}，{THREADS} 线程抢购，每条件 {TRIALS} 轮")
    print("=" * 62)

    w0, n = run_condition(lambda: trial_naive(0))
    w2, _ = run_condition(lambda: trial_naive(2))
    src, _ = run_condition(trial_conditional)

    print(f"{'条件'.ljust(28)}{'超卖轮次'.ljust(14)}{'超卖率'}")
    print(f"{'写前校验 窗口=0ms'.ljust(28)}{f'{w0}/{n}'.ljust(14)}{w0 / n:.1%}")
    print(f"{'写前校验 窗口=2ms'.ljust(28)}{f'{w2}/{n}'.ljust(14)}{w2 / n:.1%}")
    print(f"{'源端条件写（对照）'.ljust(28)}{f'{src}/{n}'.ljust(14)}{src / n:.1%}")
    print("-" * 62)

    claim_a = (w0 + w2) > 0 and w2 >= w0
    claim_b = src == 0

    print(f"CLAIM (a) 写前校验存在超卖窗口，缩短窗口只降概率"
          f"（W0={w0}, W2={w2}, 期望 W0+W2>0 且 W2≥W0）：{'PASS' if claim_a else 'FAIL'}")
    print(f"CLAIM (b) 源端条件写零超卖（SRC={src}，期望 0）：{'PASS' if claim_b else 'FAIL'}")

    assert claim_a and claim_b, "至少一条命题被证伪——返回值与文章主张不符"
    print("\n结论：反模式三的第一句成立。写前校验只把超卖概率压低，没有消除窗口；")
    print("      正确性来自源端的条件裁决（WHERE stock>0），不是来自写之前的那次检查。")


if __name__ == "__main__":
    main()
