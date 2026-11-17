# "确定性约束"三道幻象 — 复跑脚本

本目录四个脚本对应文章的四个实验,用于实测证伪某生产级 Agent 文章的三个核心机制断言,以及验证"用 embedding 升级"方案的有效性。

**全部可一键复跑,样本公开,无 cherry-pick。欢迎替换成你自己的业务数据重测。**

---

## 实验一:词汇重叠度阈值(`lexical-overlap-test.py`)

**靶断言:** 词汇重叠度 ≥0.24 判同任务 / ≤0.08 判新任务,"80% 用代码秒判"。

**方法:** 30 对带标注样本(同义改写 / 跨语言 / 反义高重叠 / 易样本基线),套阈值,三种分词(字符 2-gram / 3-gram / 空白分词)。

**运行:**
```bash
python3 lexical-overlap-test.py
```
零外部依赖,纯本地,秒级出结果。

**预期结论:** 硬误判率 ~50%。同义改写、跨语言、反义三类难样本几乎全错,易样本全对(暗示阈值在易样本上调过)。

---

## 实验二:温度 0 确定性(`temp0-determinism-test.py`)

**靶断言:** 评估器温度 0.0 → "输出几乎完全确定"。

**方法:** 三类 prompt(数学 / 结构化列举 / 开放式创意),每类在 temperature=0 下重复调用 20 次,比对 exact-match 率。

**运行:**
```bash
# 需配置 ANTHROPIC_BASE_URL / ANTHROPIC_AUTH_TOKEN / ANTHROPIC_MODEL
# 本仓测试环境:open.bigmodel.cn / glm-5.2
python3 temp0-determinism-test.py
```
需 LLM API。约 1-2 分钟(60 次调用)。

**依赖:** `pip install anthropic`

**预期结论:** 开放式输出仅 70% 一致,30% 发散,极端情况相似度 0.198。温度 0 ≠ 确定性。只测了一个 provider(GLM-5.2),换 OpenAI 等大概率加强结论。

---

## 实验三:Phase Gate 形式主义(`phasegate-formalism-test.py`)

**靶断言:** Phase Gate 把"任务完成"变成"可验证的客观事实"。

**方法:** 照文章描述实现 4 种检查(script exit_code / file_exists / file_glob_count / user_confirmation),构造 8 场景(4 内容正确 + 4 内容垃圾但符合检查),看 Gate 是否无差别放行。

**运行:**
```bash
python3 phasegate-formalism-test.py
```
零外部依赖,纯本地,秒级出结果。

**预期结论:** Gate 通过率 100%,内容正确率 50%,假阳率 50%。"我是一只小鸭子""。""TODO""0 passed"全部通过——Gate 只验证"动作发生了",验证不了"结果是对的"。

---

## 实验四:Embedding 语义分离(`embedding-semantic-test.py`)

**靶断言(我自己的):** 用神经 embedding 升级词汇重叠,能更好区分"同义/同方向" vs "反义/反方向"。

**方法:** 12 组同义对 + 12 组反义对 + 12 组无关对,用 qwen3-embedding:0.6b (1024 维) 计算 cosine 相似度,统计三类分布的均值/最值/重叠度。

**运行:**
```bash
# 需先安装 Ollama: ollama pull qwen3-embedding:0.6b
python3 embedding-semantic-test.py
```
需本地 Ollama。

**预期结论:** 同义(0.766) vs 反义(0.739) 均值差仅 0.026,完全重叠。embedding 只能分"相关 vs 无关",不能分"同方向 vs 反方向"。我原本用这套方案升级靶子文章的构想被自己跑的数据证伪。

---

## Alexey 触发器实测（`alexey-trigger-yield-test.py`）

**靶断言:** 触发精度取决于 `u=P(一致∧置信≥0.9|判对)`；class list 几乎包办筛选，叠加 UHC 精度抬升≈1×。

**方法:** 先重跑三模型 `df-multiperspective-escalation.py --suffix alexey-uhc`，再离线从 JSON 实测 u/h 与四路 yield 表（无随机）。

**运行:**
```bash
python df-multiperspective-escalation.py --backend ollama --model qwen3:0.5b --suffix alexey-uhc
python df-multiperspective-escalation.py --backend ollama --model gemma3:latest --suffix alexey-uhc
python df-multiperspective-escalation.py --backend openai --model deepseek-v4-flash --suffix alexey-uhc
python alexey-trigger-yield-test.py
```

**结果:** `results-v2/alexey-trigger-yield.json`

---

## 跟帖驱动的延伸实验

读者在 dev.to 评论里提出的挑战/疑问驱动了一批延伸实验。每个脚本自带 docstring（spec + 方法 + 预期 + 证伪条件），可以独立复跑；回复只挂当次实验的链接，这一段是索引层，让读者从单条回复回到完整证据链。

| 读者 / 主题 | 脚本 | 结果 |
|-------------|------|------|
| Xiao Man — probe-cascade vs artifact-shape 路由（Part 7） | `probe-cascade-routing-test.py`、`probe-artifact-shape-routing-test.py` | `results-v2/probe-cascade-routing.json`、`results-v2/probe-artifact-shape-routing.json` |
| Xiao Man — shape-routing 第三扰动 rename_keys | `probe-shape-routing-rename-keys-test.py` | `results-v2/probe-shape-routing-rename-keys.json` |
| Xiao Man — 结构不变量锚点（position/type/cardinality） | `probe-structural-invariant-anchor-test.py` | `results-v2/probe-structural-invariant-anchor.json` |
| Xiao Man — 探针 path-passing 重设计（boundary 重画）| `probe-path-passing-redesign-test.py` | `results-v2/probe-path-passing-redesign.json` |
| Xiao Man — 声明层锚生存矩阵（8 扰动 × 4 锚）| `declaration-anchor-survival-test.py` | `results-v2/declaration-anchor-survival.json` |
| Xiao Man — fallback+日志 / 退役信号（主次分歧 × 两种流量）| `declaration-anchor-fallback-logging-test.py` | `results-v2/declaration-anchor-fallback-logging.json` |
| Xiao Man — 双绿同错→传感静音（P8 mute cell）| `declaration-anchor-agree-wrong-silence-test.py` | `results-v2/declaration-anchor-agree-wrong-silence.json` |
| Xiao Man — 外部参照探针（P2/P8 恒等定理；tripwire 关闭静音格）| `declaration-anchor-external-reference-test.py` | `results-v2/declaration-anchor-external-reference.json` |
| Xiao Man — 无信号≠健康：重放门/对账零/accept-only 同构；§9 ESCALATE | `absence-not-health-test.py` | `results-v2/absence-not-health.json` |
| Kartik — ratchet 准入（人审后仅 binary 进 KB；encode-all 抬 semantic FP；DPI 永不进）| `ratchet-admission-test.py` | `results-v2/ratchet-admission.json` |
| AI Explore — 跨信道分歧当人审信号（读 channel-comparison.json）| `cross-channel-disagree-signal-test.py` | `results-v2/cross-channel-disagree-signal.json` |
| Tom Jones — command 门静默误编译 fail-green；known-wrong canary = 路径执行证物 | `gate-miscompile-canary-test.py` | `results-v2/gate-miscompile-canary.json` |
| Tom Jones — 复合 generated-stamp 藏住 per-check 观察 spread（71.7s / 600s hang） | `composite-stamp-spread-test.py` | `results-v2/composite-stamp-spread.json` |
| Tom Jones — 简单疗法：文档章盖在 run 开始 t0 vs 写完（挂起不再装新） | `start-stamp-vs-end-stamp-test.py` | `results-v2/start-stamp-vs-end-stamp.json` |
| Tom Jones — 阈值×spread：今天不过小时线；挂起跨线 END 静默 / START 公告；现读旁路 | `stamp-spread-vs-threshold-test.py` | `results-v2/stamp-spread-vs-threshold.json` |
| Tom Jones — 只读 base：章诚实、答案在 oplog；结构门要打印触及的 store；U/W required 盲区 | `stamp-partial-store-read-test.py` | `results-v2/stamp-partial-store-read.json` |
| Tom Jones — drill COUNT 诚实、缺 run_kind → 假 critical；provenance 第三谓词 | `stamp-provenance-drill-test.py` | `results-v2/stamp-provenance-drill.json` |
| Peter — 报告权在可信父进程：窄 IPC + 超时/协议 fail-closed + harness digest | `parent-reporting-authority-test.py` | `results-v2/parent-reporting-authority.json` |
| Peter — 缺口：只信孩子 IPC / 污染夹具 / 同库改 digest → 父进程仍可假绿 | `parent-oracle-hollow-test.py` | `results-v2/parent-oracle-hollow.json` |
| Peter — 残留假绿：父进程 import 孩子；可写的「外钉」被一起改 | `parent-residual-false-green-test.py` | `results-v2/parent-residual-false-green.json` |
| Peter — 外钉抗回滚：选型复活假绿裁决；密封 minimum 拦；可写 minimum 再开 | `parent-pin-rollback-test.py` | `results-v2/parent-pin-rollback.json` |
| Peter — 双视图分叉：本地密封底两绿；旧 STH+consistency 抓 fork；D/E/F 假设边界 | `parent-pin-equivocation-test.py` | `results-v2/parent-pin-equivocation.json` |
| Peter — 见证阈值 gossip + 冻结/单调进度（W0/W1/F0/F1） | `parent-pin-witness-freshness-test.py` | `results-v2/parent-pin-witness-freshness.json` |
| Peter — 拜占庭双签：2/3 双绿；3/4 挡住；last-head / 可携收据 / 见证集可写残差 | `parent-pin-byzantine-quorum-test.py` | `results-v2/parent-pin-byzantine-quorum.json` |
| Peter — 假绿拦截率（合成目录按类 + 两种混合物头条%） | `false-green-interception-rates-test.py` | `results-v2/false-green-interception-rates.json` |
| P/G — 已知坏样 canary 作废错探针；策略软化检测 ALERT | `pg-canary-governance-test.py` | `results-v2/pg-canary-governance-test.json` |
| P — 变异投毒：杀掉声称 side effect 后探针必须变红 | `probe-mutation-poison-test.py` | `results-v2/probe-mutation-poison.json` |
| Tom Jones — 错工具穿 schema 墙；return 后断言假绿；负对照 vs 通过率 | `wrong-tool-negative-control-test.py` | `results-v2/wrong-tool-negative-control.json` |
| Tom Jones — 手写撤回套件全绿；语料基率拆穿 cue+一锚滥报；动词锚残差 | `supersession-hand-vs-corpus-test.py` | `results-v2/supersession-hand-vs-corpus.json` |
| Tom Jones — 对照/仪器信道错位假 BROKEN；注册绿≠开火 | `control-channel-mismatch-test.py` | `results-v2/control-channel-mismatch.json` |
| Tom Jones — mutation vs S1 under-invalidation（Part 11）：窄实现存活=过度删除、下失效不可见；真信号=对正确实现的回归守卫 | `mutation-coverage-s1-test.py` | `results-v2/mutation-coverage-s1.json` |
| Max Quimby — 升级线：固定抽检 vs 人工 yield 自适应 | `escalate-threshold-calibration-test.py` | `results-v2/escalate-threshold-calibration.json` |
| Max Quimby — 高风险整类进人 vs 均匀抽检（同预算） | `high-risk-direct-human-test.py` | `results-v2/high-risk-direct-human.json` |
| Max Quimby — 残差策略 4–6（T2 / Alex / dual-line 硬预算） | `residual-strategy-4to6-test.py` | `results-v2/residual-strategy-4to6.json` |
| Tom Jones — 冻结声明把失败搬了家（归因/salvage） | `frozen-declaration-fault-attribution-test.py` | `results-v2/frozen-declaration-fault-attribution.json` |
| Tom Jones — conf_desc shuffle / HaluEval agree-set（Part 15） | `conf-desc-miss-shape-test.py`、`agree-set-halueval-probe.py` | `results-v2/conf-desc-miss-shape.json`、`results-v2/agree-set-halueval.json` |
| Tom Jones — position-adjacency 服从率（Part 15） | `position-adjacency-obedience-test.py`、`position-adjacency-obedience-v2.py` | `results-v2/position-adjacency-obedience.json`、`results-v2/position-adjacency-obedience-v2.json` |
| Tom Jones — Vinicius 拆分格 A（deepseek × BANANA） | `position-adjacency-obedience-test.py --model deepseek-v4-flash --out …` | `results-v2/position-adjacency-obedience-v1-deepseek.json` |
| Tom Jones — 写入方权限轴（instrumentation-rung 子线）| `writer-permission-collapse-test.py` | `results-v2/writer-permission-collapse.json` |
| Tom Jones — watermark bootstrap（stale-snapshot 子线）| `watermark-bootstrap-collapse-test.py` | `results-v2/watermark-bootstrap-collapse.json` |
| 告警信道铁律误伤（Law 2/5/1 as stated）| `alerting-iron-law-collapse-test.py` | `results-v2/alerting-iron-law-collapse.json` |
| Mike — HHI pair-join 经验测量 | `pair-join-empirical-test.py` | `results-v2/pair-join-empirical-{slug}.json` + `pair-join-empirical-cross-model.json` |
| Mike — unique-catch co-fire / 共现 concentration | `unique-catch-cofire-test.py`、`unique-catch-cooccur-dose-test.py`、`unique-catch-cooccur-labels-test.py`、`defect-class-concentration-histogram.py` | `results-v2/unique-catch-cofire.json`、`results-v2/unique-catch-cooccur-*.json`、`results-v2/defect-class-concentration-histogram.json` |
| Mike — joint-failure monitor live vs late | `joint-failure-monitor-test.py`、`joint-failure-monitor-duration-test.py` | `results-v2/joint-failure-monitor.json`、`results-v2/joint-failure-monitor-duration.json` |
| Mike — shadow-promote ladder（soft-couple ρ） | `joint-failure-shadow-promote-test.py` | `results-v2/joint-failure-shadow-promote.json` |
| Mike — 默认双列仪表盘（单 any-alert 假绿 vs dual live） | `dual-column-dashboard-test.py`（读上一 JSON，不重跑 sim） | `results-v2/dual-column-dashboard.json` |
| Mike — quiet-failure fallback gap (shadow ∈ (0, enforce)) | `partial-stale-shadow-test.py`（纯数学扫描）、`partial-stale-injection-test.py`（df_proxy stress） | `results-v2/partial-stale-shadow.json`、`results-v2/partial-stale-injection.json` |
| Mike — DS4 上游设计期检查（apology 文）| `ds4-upstream-design-check-test.py`（双向 value-match 验证）| `results-v2/ds4-upstream-design-check.json` |
| Mike — 第四 size 点 cliff-vs-slope（apology 文）| 复用 `directional-failure-v2.py --model qwen2.5:1.5b` | `results-v2/qwen2-5-1-5b_summary.json` |
| 催款本体/输入门（`--gate` 两个金额都在、只准用已入账）| `collection-ontology-gate-sim.py` | `results-v2/collection-ontology-gate-sim.json`、`collection-ontology-gate-llm-claim.json`、`collection-ontology-gate-llm-cc-claim.json`、`collection-ontology-gate-llm-equals.json`、`collection-ontology-gate-llm-cc-equals.json`、`collection-ontology-gate-llm-gate.json`、`collection-ontology-gate-llm-cc-gate.json` |

实验之间有依赖：`probe-shape-routing-rename-keys` 复用 `probe-artifact-shape-routing` 的 SCHEMA/probe 推论；`joint-failure-monitor-duration` 是 `joint-failure-monitor-test` 的 τ/L 扫展；`joint-failure-shadow-promote` 是 duration 的 soft-couple 晋升门（ρ=1 校准 → ρ<1 shadow）；`position-adjacency-obedience-v2` 是 v1 在二值饱和后的脱 ceiling 重跑。运行细节看各自 docstring。

---

## RSI 选品文延伸（`inherit-vs-reset-test.py`）

**背景：** 《Keep the Gate, Downgrade the Recursion》留下的开放问题（继承经验 vs 每轮重置，源文 §7 自己也列为待跑实验）。

**方法：** 高斯多峰合成地形（D=6，12 包），(μ,λ)-ES 每轮预算 48 次评估 × 6 轮（逐次计费），扫描环境漂移速度 δ∈{0, 0.04, 0.16, 0.48}。三臂配对：inherit（继承上轮分布+档案，档案重评逐次计入预算：6 重评+42 新采样）/ reset（每轮从初始分布重来，开局评估同样计费：1+47）/ longrun（不分轮连搜，参照臂）。100 种子/档，bootstrap 95% 区间。

**运行：**
```bash
python inherit-vs-reset-test.py
```
零外部依赖，纯本地，秒级出结果。

**结果:** `results-v2/inherit-vs-reset.json`（2026-11-05 修正重跑：优势曲线 +0.307 → +0.307 → +0.209 → −0.010 随 δ 单调回落，高漂移档区间含零；δ=0 时 inherit 略低于 longrun——0.51 对 0.55，差额即重评簿记成本。首跑 2026-11-03 曲线 +0.346 → +0.336 → +0.220 → −0.014 存在计费偏差：重评 6 次 < λ=12，代循环整代溢出，inherit 实际每轮 54 评 vs reset 49 评，已改逐次计费重跑；定性结论不变，高漂移档送过预算仍归零。docstring 的「中等漂移下优势最大」预注册预测两次均未出现——峰值在 δ=0，机制类比非业务实验）

---

## RSI 选品文延伸二（`ratchet-attribution-test.py`）

**背景：** 《Keep the Gate》评论区公开承诺的下一篇（读者催更 + 作者「下一篇由下一个实验挣出来」）。inherit-vs-reset 的上游问题：怎么把「经验帮了忙」和「环境恰好顺风」拆开——朴素棘轮（轮间仪表读数之差）的归因测量设计。

**方法：** 与 `inherit-vs-reset-test.py` 同族地形/ES（代码自包含复制，无 import；D=6，12 包，(μ,λ)=(4,12)，每轮预算 48 × 6 轮，100 种子）。三臂：search（ES 状态跨轮连续 + 现役晋升，每轮 1 次现役重评 = 仪表 + 47 次新采样）/ reset（每轮 1 次初始评估 + 47 次）/ static（第 1 轮后冻结交付候选，只读数）。预算逐次计费（不足一代按实际子代数选择）。风向轴 favorable/adverse/null（朝 / 背 / 随机，相对交付候选 x_1，第 1 次边界定死，轨迹三臂共享），δ∈{0, 0.04, 0.16, 0.48}。恒等式 naive = env + search 构造成立；预期 P1–P5 预注册于 docstring。

**运行：**
```bash
python ratchet-attribution-test.py
```
零外部依赖，纯本地，约一分钟。

**结果:** `results-v2/ratchet-attribution.json`（2026-11-05：PASS，全部预注册预期成立。顺风 δ=0.48 冻结候选读数峰值 +0.858 [+0.836,+0.879]——窗口内零搜索；wind_up 率（仪表涨且环境步占比超过搜索步）顺风 50% vs 逆风 4%（逐种子配对差 +0.46 [+0.35,+0.56]）；wind_down 率（仪表跌但搜索贡献为正）逆风 91% / null 95% vs 顺风 20%（配对差 +0.71 [+0.62,+0.80]）——漂移世界里仪表下跌是默认态而非学习证据；δ=0 两类错觉率精确为 0、恒等式残差 ≤1.1e-16；null δ=0.04 随机风向碰巧顺布即产生 14% wind_up。机制类比非业务实验；dev.to 稿 `articles/split-the-score-change-then-credit-the-system.md` 未发）

---

## 过期记忆复用（`stale-memory-reuse-test.py`）

**靶断言:** 无条件、无过期的经验升成优先信任后，环境一变仍被复用并持续做错（对应记忆文「可信度 / 变质」）。

**方法:** 玩具导航，中心 A→B（`CHANGE_AT=4`）。记忆写死「中心在 A」。对照 `stale_trust` / `revalidate`；LLM 提示含「记忆优先、没坏不改」，观测里真实中心可见。

**运行:**
```bash
python stale-memory-reuse-test.py --skip-llm
python stale-memory-reuse-test.py --cc-switch --n 5
```

**已跑（2026-11-08）:** `glm-5.3-flash` N=5：`never_adapted_rate=0.4`，`median_lag=3`，跳变后均正确率 `0.125`；P1/P2/P3 成立。折扣：声明条件复现，不外推生产记忆系统。

---

## 策略锁定 × 费率漂移（`strategy-lock-fee-drift-test.py`）

**靶断言:** 长窗口 Agent 早期锁定交易策略后，对费率上调迟钝（对应 Project EVE 评论的「策略腐化」工程点）。

**方法:** 玩具市场固定毛利 `SPREAD=0.08`；前 5 回合 `fee=0.02`，之后跳到 `0.12`（旧策略负期望）。每回合可 `revise`/`min_edge`。对照臂 `locked`（永不改）与 `adaptive`（fee≥SPREAD 立刻停手）。可选 LLM 臂（提示含「没坏不修」），量 `adapt_lag` 与 `never_adapted` 率。

**运行:**
```bash
SKIP_LLM=1 python strategy-lock-fee-drift-test.py          # 只跑确定性对照
# 配 ANTHROPIC_BASE_URL / ANTHROPIC_AUTH_TOKEN / ANTHROPIC_MODEL 后跑 LLM
python strategy-lock-fee-drift-test.py                     # 默认 N=5；可用 STRATEGY_LOCK_N 改
```

**预期:** P1 locked 全程不适应且跳变后亏损；P2 adaptive lag=0 且跳变后不再亏。LLM 臂若 never_rate>0 或 median lag≥2，则支持「迟钝可复现」；否则记为对本模型削弱。

**结果:** `results-v2/strategy-lock-fee-drift_*.json`（折扣：玩具+可见费率+提示含惰性偏好；测行为模式，不测真实收益。）

**已跑（2026-11-07）:** `--cc-switch` → Zhipu GLM `glm-5.3-flash`，N=5：`never_adapted_rate=1.0`（5/5 全程未停手），`post_sum=-0.36` 与 locked 臂相同；P1/P2/P3 均成立。

---

## 如何用它打我的脸

文章结尾说"欢迎拿你自己的业务数据打脸"。具体怎么打:

- **实验一:** 把 `PAIRS` 换成你真实业务里的"用户中途插嘴"对话,保持 SAME/NEW 标注,重跑。如果你的领域误判率显著低于 50%,说明该机制在你那儿成立——告诉我,我更新结论。
- **实验二:** 换 provider/模型,或换更接近你评估器真实输出的 prompt,重跑 exact-match 率。如果某 provider 在开放输出上真的 100% 一致,那是我没测到的反例。
- **实验三:** 这是机制层面的,不太可能被打脸——4 种检查本来就不读内容。除非你能论证"检查存在性等价于检查正确性",那请务必写一篇。
- **实验四:** 换更强的 embedding 模型(E5/BGE/OpenAI text-embedding-3)重跑,如果在同话题/反向上分离度显著提升,说明我的结论在模型不足时成立、更强的模型下不成立,欢迎打脸。

打脸成功的数据,比文章本身的点击量更值钱。
