# 发布清单：公众号 14 篇（2026-11-29 复核后；第 12 篇 2026-12-07、第 13/14 篇 2026-12-20 加入）

逐篇核对项：正文数字对源、53 张图全部存在且逐张看过无裁切、图片引用顺序、需转表格数、CTA 关键词。
各篇文末 checklist 里的"发布时注意"已汇总到这里，发布时只看这一份。

## 全局

- **图片**：53 张全部就位（12-20 晚更新）。39 张在 `assets/wechat/`；**14 张不在**（第 7 篇 4 张在 `tmp/moe_lab/`，第 8/9/10/11/12/13/14 篇 10 张在 `output/`），上传时从这些路径取。`★` 标记。
- **表格**：按平台分开算（12-20 审稿核正，原"正文共 31 张"把两个口径混了）——**公众号版 26 张**（第 1–11 篇；第 12/13/14 篇 0 张、表都做成了图），微信编辑器不保留，逐篇数见下；**知乎版另需转**：第 12 篇 5 张（§一 装置、§三 三轮迭代、§四 结果、§五 拼接、§五 补实验边界）、第 13 篇 4 张、第 14 篇 4 张，知乎编辑器同样不保留。
- **2026-12-20 晚新增第 14 篇**（`wechat-article-14.md`，当日成稿待审）：4 张图（首图 `output/fig_rsi_loop.png` + 3 张新转图 `card-loop` / `card-ablation` / `card-probe`，均已注册 TARGETS 并渲染，拷到 `tmp/chk1220/` 看过无裁切）。知乎版 `zhihu-article-14.md` 需转表格 **6 张**（§二 探针表、§三 噪声带表、§五 三轮账本表、§六 消融表、§六 审稿后补的对照表）+ 图 3 张（另有 `fig_rsi_probe.png`、`fig_rsi_noiseband.png`）。第 14 篇紧跟第 13 篇发（12 → 13 → 14 连读）。**12-20 晚审稿后三张转图与三张配图全部重出；深夜回写顺序对照（知乎版 §五 加账本表、§六 加 H*′ 行，需转表格 6 张；card-ablation 加行重渲染）。**
- **2026-12-20 新增第 13 篇**（`wechat-article-13.md`，当日成稿待审）：4 张图（首图 `output/fig_expire.png` + 3 张新转图 `code-harness` / `card-expire` / `card-voice`，均已注册 TARGETS 并渲染，**拷到 `tmp/chk1220/` 新文件名逐张看过无裁切**）。知乎版 `zhihu-article-13.md` 需转表格 **4 张**（§二 装置表、§三 2×2 表、§四 拆账阶梯表、§五 风格侧 8 行表）+ 图 2 张（另有 `output/fig_expire_style.png`）。第 13 篇紧跟第 12 篇发（同一张规则表、同一组执行者）。**12-20 晚 4 位独立审稿人复核改 23 处**（标题换、5.6 SE→配对 2.7、错题 7+5→6+6、风格图左 panel 重出、三张转图重渲染、封面短标题换）——若已复制进草稿箱需整篇重贴。
- **2026-12-07 新增第 12 篇**（`wechat-article-12.md`，2026-12-04 成稿、12-07 复核改 6 处、**12-20 回写边界补实验**后待审）：4 张图（首图 `output/fig_rules.png` + 3 张新转图 `code-fewshot` / `card-ladder` / `card-death`，均已注册 TARGETS；**12-07 复核后四张图全部重出；12-20 `fig_rules.png`（右图注补 0/30）与 `card-death.png`（0/5→0/30 + 边界补实验一行，1580×1096）再重出**）。知乎版 `zhihu-article-12.md` 需转表格 **5 张**（§一 装置表、§三 三轮迭代表、§四 结果表、§五 拼接对照表、§五 补实验边界表——§四是 12-20 审稿补数的）。第 12 篇紧跟第 10/11 篇发（它是那两篇结尾"组合发生在系统里"的下半句）。
- **2026-11-29 晚新增第 11 篇**（`wechat-article-11.md`）：3 张新转图 `code-{peft,sum11}` + `card-quota` 已注册 TARGETS 渲染；其余全局数字随之更新（41 图 / 26 表）。
- **2026-11-29 晚审稿修改（第 2–11 篇双版全部改过；第 1 篇当时按"已发布冻结"跳过——11-30 回补 2 处到源稿；知乎线上为 11-25 旧版、待原地更新，见下表第 1 行）**：若已复制进草稿箱，**第 1–11 篇全部需要重贴**。改动最大的三篇：第 9 篇（"视觉塔冻结"概念句）、第 10 篇（CSPD 框架重写，`card-ledger.png` 重渲染）、第 11 篇（补 5 个对照后第五/六节结论反转，`fig_merge_curve.png` 加过冲点、`card-quota.png` 重渲染）。其余是脚注和措辞。各篇文末 checklist 都有"审稿后"条目列明改了什么。
- **2026-11-30 第 11 篇网格补点后改写**（双版）：若已复制进草稿箱，**第 11 篇需要重贴**。§五"先过冲，再干扰"→"17→1 几乎全是干扰"（两条 delta 余弦 0.06、总范数 1.18×，"9 分过冲 + 7 分干扰"全部删掉）；§四加两个实测点 (0.9,0.9)=1（与 sum11 同分同题）、(0.7,0.7)=5·风格半活；`fig_merge_curve.png` 加 a+b>1 两个点重出图（1725×840）、`card-quota.png` 重渲染（1580×1492）。知乎版多一张几何小表（§五）。
- **2026-11-30 第 10 篇补同域前置对照后改写**（双版）：若已复制进草稿箱，**第 10 篇需要重贴**。§四新增 Pr-sd 一段 + 三行表（单任务 4/20 与 Pr 同、拼接 0/0 与 0/0、死法崩塌），§五计数"8 个（算上对照 10 个 0）"，省流补"和 CSPD 论文正面冲突"一条，"格式 16 vs 15 反超"→"持平"（省流/§二/§七）。`code-prompt-mismatch.png` 底注同步重渲染（1560×793）。`card-modes.png`/`fig_compose*.png` 不变（仍 2×2 的 8 配置）。知乎版 §四多一张三行表（需转表格）。
- **2026-11-30 第 10 篇再补"前置=软提示向量"对照 Pr-sv 后改写**（双版）：§四再增一段（单独 5/20；训练见过的顺序 Sr|Pr-sv 5/20 = 单独用、风格全死；反序 0/20 崩塌），§五计数括注、§七、省流 CSPD 条同步。知乎版 §四压缩后多两张表（Pr 3 行原表 + 对照汇总 4 行表，需转表格 ×2）。Pr-sv 40 轮版与镜像 Sr-sv 均已出并写进正文。
- **2026-11-29 复核改动**（如果已经复制进草稿箱，这几处要重贴）：
  - 第 10 篇正文 4 处：Pr 条号聚集占比 73%→**87%**；Pr40 第 33 轮起 val 区间→**0.08~0.22**；S 的 val 区间→**3.3~4.4**；软提示第 4 道条号错题（补卡）标注为"大意对"。`code-prompt-mismatch.png` 底注同步改、已重渲染。
  - 第 9 篇 §五"死法二：直接拒给品种"→**"落到三选一之外——一张不给品种，一张咬定别的品种"**（`_74` 基座答的是"缅甸猫"，不是拒答）。`code-base-wrong.png` 标题同步改、已重渲染。
  - **系列引用统一**：第 1/3/4/5/6/7 篇（知乎+公众号双版）里引用第 2 篇用的还是旧计划标题《300 条样本之后，它才真的学会说话》——这篇不存在，已改成实际标题：知乎版《我故意把模型训坏了：loss 降到 0.00016，评测分数反而涨了》、公众号版《我以为教会了它答题，其实它学会了编》。第 3 篇"也是最后一篇"→"第三篇：第一轮闭环了"。
  - 第 2/3/6/7 篇 checklist 里"PNG 未渲染"的旧状态已改为已渲染（图早在 11-27 出好）。

## 逐篇

| # | 标题 | 回复关键词 | 图片顺序（上传后核对占位） | 需转表格 | 其他 |
|---|---|---|---|---|---|
| 1 | 我的大模型微调成果，是一个 80MB 的文件 | 踩坑 | code-json → code-train → code-yaml → card-quanjiaotong | 3：§一 算账表、§3.3 参数表、§四 迭代表 | **公众号已发 11-25 旧版**（https://mp.weixin.qq.com/s/TBeC6jXplyXHl7uQ4Di1aw ，账号「瓶子」，标题仍「40MB」，正文 r=16/229 条/15/20，无公众号 CTA）——群发后仅可改一次且限 ~20 字，原地更新不可行。**用户定 B（11-30）：保留旧版，第 2 篇公众号版首屏金句后加一行勘误（已加、三处同步）**。**知乎已发同一旧版**（https://zhuanlan.zhihu.com/p/2108867335301883405 ）——可原地更新（物料 `publish/zhihu-01-*`）。§2 代码块保留文本，手机端不好看可补 3~4 张图 |
| 2 | 我以为教会了它答题，其实它学会了编 | 训坏 | code-overfit-yaml → code-exact-match | 2：§二 loss 曲线表、§三 分布外对照表 | 首屏金句后有对上一篇（r=16 旧版）的一行勘误（11-30），粘贴时别漏；公租房引文的"复现重跑"括注可删，两种编法保留 |
| 3 | 8B 是 8GB 显卡的天花板：三个模型的推理实测 | 带宽 | code-ollama → card-division → code-bandwidth | **6**：§二 主表、§三 纯负载表、§四 冷热表、§五 存储层级表、§五 搬运实测表、§六 训练/推理对照表 | 两行乘法 + 一行公式保留文本 |
| 4 | 装不上 CUDA Toolkit，我还是把算子写到了天花板 | NVRTC | card-nvrtc-keng → code-gemv-tuned → card-fengdi | 2：§一 三条旁路表、§三 实测对比表 | 可在编辑器加一行"数字可对实测日志" |
| 5 | 压得下，解得动吗？——量化省下的字节，为什么没变成速度 | 量化 | code-q4-versions → card-jinzita | 3：§一 存储格式表、§二 阶梯表、§四 MoE 对照表（§三 版本表已是图） | 源文待决两项（v1 40 GB/s 口径、"再砍 75%"）公众号版已避开 |
| 6 | 26B 大模型塞进 8GB 显卡，能跑，但慢了 36 倍 | 卸载 | code-mingzhong → card-jieti | 2：§二 PCIe 表、§三 三档结果表（核心证据） | — |
| 7 | 不用千卡集群，我给 MoE 修了个训练场 | 训练场 | ★fig2_routes → code-moe-lab → ★fig1_collapse → ★fig3_entropy → ★fig4_symmetry | 2：§三 四条路线表、§六 映射表 | 4 张实验图在 `tmp/moe_lab/`；§二 份额数组保留文本 |
| 8 | 它背下了整本手册，却用不上 | 应用题 | ★fig_application_bars → code-apply-judge → ★fig_application_heatmap → code-splice | 1：§二 出题三类型表 | 2 张实验图在 `output/`；§六 列表保留文本 |
| 9 | 20 张图教模型认你家猫，结果它本来就会看 | 认猫 | ★fig_eval_vl → code-asserts → **code-base-wrong（11-29 重渲染）** → ★fig_eval_vl_breed → card-ft-cost | 2：§二 数据口径表、§四 结果表 | 2 张实验图在 `output/`；§三 yaml 块保留文本 |
| 10 | 拼接不是组合，是竞赛：14/20 的软提示，一拼就归零 | 拼接 | ★fig_compose_controls → **code-prompt-mismatch（11-29 重渲染）** → code-colonise → code-collapse → card-ledger → card-modes | 1：§二 三方对比表（3 行，可改三行文字） | 首图在 `output/`；§六 判据清单保留文本；系列回顾只列 3 篇，可加《20 张图片教模型认你家猫》 |
| 11 | 0.9+0.9>1：两个单独都能用的 LoRA，为什么加不出一个都能用的模型 | 合并 | ★fig_merge_curve（首图）→ code-peft → ★fig_merge_main → code-sum11 → card-quota | 2：§二 主表、§三 对照表 | 两张实验图在 `output/`；判据清单保留文本；系列回顾可加《拼接不是组合，是竞赛》（本篇前传） |
| 12 | 贴手册它学不会，贴 3 个例子就会：4/20 → 14/20 | 示范 | ★fig_rules（首图）→ code-fewshot → card-ladder → card-death | **0**（三张表都做成了图：card-ladder / card-death，正文无 Markdown 表） | 首图在 `output/`；§一 判分代码块保留文本；**12-07 复核后 4 张图全部重出、正文改 6 处——若已复制进草稿箱需整篇重贴**；与第 8 篇标题《它背下了整本手册，却用不上》主题相邻（第 8 篇：背下≠学会；本篇：文档≠示范），发布时错开；紧跟第 10/11 篇发 |
| 13 | 微调完，别急着留旧 prompt：同一张表，基座 +14、微调后 −9 | 过期 | ★fig_expire（首图）→ code-harness → card-expire → card-voice | **0**（公众号版无 Markdown 表；知乎版那 4 张表压成了图/bullet） | 首图在 `output/`；RSI 动机段全部标注二手；紧跟第 12 篇发（间隔 ≤ 一周）；−9 按配对算 ≈2.7 SE（12-20 审稿改，初稿 5.6 用错公式）；12-20 审稿改 23 处、三张转图与封面重出 |
| 14 | 迷你 RSI 跑了三轮：dev 涨 23、test 涨 9，被拒的部件叠回去只值 1 分 | 循环 | ★fig_rsi_loop（首图）→ card-loop → card-ablation → card-probe | **0**（公众号版无 Markdown 表；知乎版那 4 张表压成了图/bullet） | 首图在 `output/`；"提案者是我"首屏第 1 段就披露；RSIAgent 引文标二手；紧跟第 13 篇发（12 → 13 → 14，间隔 ≤ 一周）；**12-20 晚 4 位审稿人复核改 31 处 + 补跑 4 格对照；深夜回写顺序对照（两条路径 dev 同分、test 取舍相反）**（三张配图与三张转图重出） |

## 顺序

按 1→14 发。第 6 篇 CTA 当初按"系列收官"写，正文没有"最后一篇"字样（11-29 核过），不影响。

**第 12 篇（12-07 加入）**：是第 10/11 篇的直接续篇（三篇连读才成立），放在第 11 篇之后、间隔不超过一周；它对前文的依赖只有"拼接 8 配置全 0 / 0.9+0.9>1"两个数字，开头第二段已自洽。

**第 13 篇（12-20 加入）**：是第 12 篇的直接续篇（同一张规则表 P4/S、同一组执行者），放在第 12 篇之后、间隔不超过一周；它对前文的依赖是"0→14"和 fix2 的 17/20 两个数字，§二括注了 18/20 vs 17/20 的口径差，冷读者从首屏能进。**第 12 篇知乎版局限 3 已把"是下一篇的题"改成"是另一篇的题"**（第 13 篇不接"示范要几个"那个题）。

**第 14 篇（12-20 加入）**：是第 13 篇的直接续篇（A 组复用第 13 篇的 P3/P4 与 fix2；B 组复核第 13 篇的 −9；C 组的消融直接对照手写 P4），放在第 13 篇之后、间隔不超过一周；它对前文的依赖是"基座 +14 / fix2 −9"和 few-shot 是 test 上的开关两个数字（12-20 审稿修正：这段原来错挂了第 13 篇的尾巴）。

**知乎版顺序建议（11-30）：1 → 2 → 9 → 3 → …**——第 9 篇提前到第 2 篇后面发。3–7 是推理基建弧，和 1–2/8–9 的 SFT/过拟合/猫图不是一个读者群，按原序看 SFT 的休闲读者会在 3–7 流失，等不到全系列最可转的第 9 篇；第 9 篇对前文唯一依赖（"Qwen3 是纯文本所以换 VL"）已自洽。公众号按篇推、dev.to 有原生 series 框，维持原序。

## 知乎版 11-30 开头换钩子（第 2–10 篇）

- 10/11 篇原第一行是"上一篇欠了…/上一篇算过…"的连载记账；知乎信息流推单篇，冷读者第一句就被挡在门外。已把公众号版已有的冷读者钩子提到第一行，系列引用降为第二行或括号；**数字与原句未动**。各篇文末 checklist 有记录。
- **第 11 篇已于同日稍后补做**（另一会话 08:20 放行）：知乎开头换公众号版钩子、"第 10 篇结尾挖了个坑"降为括号；两版省流版合并重复的两条"配额是窗口"、第 1 条改结论打头（知乎 8→6 条、公众号 7→5 条）；知乎结尾加金句"拼接和相加都是竞赛。'组合'不在权重里…它发生在系统里"。标题两版不动。**同时把另一会话的第 10/11 篇改写从 test4 同步到了 blog/notes**（之前未同步），lab 里今天变动的 49 个图/报告/脚本也已同步。
- EN 版未动：dev.to 有原生 series 框，"Part 1 left…"开头在那边不算问题。

## 知乎版 11-30 爆文通读（第 3–10 篇）

- **第 3–6 篇补图**：`output/fig_bench_8gb.png`（3，§二结果表后）、`fig_nvrtc_gemv.png`（4，§四结果块后）、`fig_quant_speedup.png`（5，§二阶梯表后）、`fig_offload_tiers.png`（6，§三结果表后）。脚本 `scripts/plot_infra_charts.py`，数字抄自各篇正文表格。知乎版现在 1–6 篇里 3–6 有图，1–2 仍无图（第 1 篇有训练截图口径、第 2 篇有 `probe_curve.png` 未入正文）。
- **省流版改结论打头**：第 3/5/6/7 篇（知乎+公众号）原来第一条是"方法/实验场/设置"，现在第一条是结论，设置条挪到最后；第 9 篇末条"修法记在 RESUME.md"→"评论区置顶"；第 10 篇两条"早上结论被推翻"叙事条合并为一条（数字全保留）。
- **结尾加金句**：第 3（带走那道除法）/ 5（压缩率写在纸上）/ 6（容量墙换了名字）/ 7（复制品不会分化）篇，知乎+公众号——都取自各篇正文自己的论点句。
- **改题**：知乎 4 补单位、5/6/7 换尾巴、公众号 5/6/8——见标题表；文末互引已同步（知乎 5/6、公众号 5/6 的全称引用；短形式引用不受影响）。
- 第 11 篇：见上节，同日稍后补做。
- **知乎第 1 篇线上是旧版，待原地更新**（11-30 发现）：https://zhuanlan.zhihu.com/p/2108867335301883405 发于 11-25 10:30，正文是 r=16 / 229 条 / 156 步 / 40 MB / **15/20**，「下一篇」指向不存在的《300 条样本之后，它才真的学会说话》；仓内现行版 r=32 / 264 条 / 180 步 / 80 MB / 18/20。第 2 篇起全按现行版写，**先更新第 1 篇再发第 2 篇**。物料 `publish/zhihu-01-paste.md`（标题第 1 行、正文第 3 行起；3 张表：§一算账表 / §3.3 参数表 / §四迭代表）+ `zhihu-01-guide.md`。
- **知乎第 2 篇发布物料已备**（11-30，`publish/` 目录）：`zhihu-02-paste.md`（第 1 行标题、第 3 行起正文全选粘贴；从 blog 稿生成）、`zhihu-02-pinned-comment.md`（正文承诺的四个脚本链接，指向已推送的 cursor 分支；本机 HTTPS 到 github 不通未 curl 验）、`zhihu-02-guide.md`（贴的顺序 + 6 张表要手插的位置 + 发布前三点提醒：第 1 篇未发、"反而涨了"口径、数字零改动）。其余篇发布时照此生成。

## 知乎版同步项

- 知乎不需要转图/转表以外的处理，但上面"系列引用统一"的修正已同步到 `zhihu-article.md`（第 1 篇"下一篇"）、`zhihu-article-3/4/5/6.md`。
- 第 10 篇知乎版 `output/fig_compose.png` 标题已改"政策提示各 20 轮"（Sr 实际 30 轮，旧标题"各 20 轮"不准），已重出图。
- 第 9/10 篇知乎版文末 checklist 各加了一条"2026-11-29 下午复核"，记录改了什么、为什么。

## dev.to 版（14 篇，含第 1 篇）—— 2026-11-30 新增，第 12 篇 2026-12-07 补，第 13/14 篇 2026-12-20 补

- **第 14 篇 EN 已写（2026-12-20）**：blog `articles/8gb-lora-14-mini-rsi-loop.en.md`（`published: false`）。标题「A Mini RSI Loop on a 0.6B Model: The Parts It Rejected Were Worth +1 Each When Added Back」（89 字符，冒号前 31；12-20 审稿后改）；标签同第 13 篇；封面 `cover-14.png`（短标题「A Mini RSI Loop on 0.6B」+ 数字「+23 → +9」）。正文按中文知乎版写成，配图三张 `../8gb-lora-lab/output/fig_rsi_{probe,noiseband,loop}.png`（中文标注，贴前上传改 URL）。**至此 EN 14 篇齐。**

- **第 13 篇 EN 已写（2026-12-20）**：blog `articles/8gb-lora-13-prompts-expire.en.md`（`published: false`）。标题「A Rule List Written for the Base Model: +14 There, -9 on the Fine-Tuned Model」（77 字符，冒号前 38；12-20 审稿后改，初稿 "Prompts Expire, Then They Bite…" 把一张表的结论说成了 prompt 的一般律）；标签 `python, machinelearning, llm, promptengineering`（本篇不训练）；封面 `cover-13.png`（短标题「Written for the Base Model」+ 数字「+14 → -9」，12-20 改，前 12 张重跑 md5 不变）。正文按中文知乎版写成（含 2×2 表、拆账阶梯表、风格侧 8 行表、"预测只对了一半"），配图两张 `../8gb-lora-lab/output/fig_expire.png` + `fig_expire_style.png`（中文标注，贴前上传改 URL）。**至此 EN 13 篇齐。**
- **封面**：14 张已生成 `assets/devto/cover-01.png … cover-14.png`（1000×420，脚本 `scripts/make_devto_covers.py`，改标题/数字只改 `COVER_SPECS` 重跑；第 12 张 12-07 补，短标题「Handbook or Examples in the Prompt?」+ 数字「4 → 14」，前 11 张重跑后 md5 不变）。**贴每篇时在编辑器右上 Cover image 上传对应文件。** dev.to 信息流是封面卡片；这个账号此前从未设过封面（已发 30 篇 reaction 中位 3、最高 20、最近 5 篇中位 0，API 实查），封面是单点最大的杠杆。
- **标签**：11 篇统一去 `ai`、加 `python`；PyTorch 为核心的篇（1/2/7/9/10/11）加 `pytorch`；3–6 篇保留 `cuda` + `performance`；1/4/9 加 `tutorial`。frontmatter 已改，贴的时候编辑器读 frontmatter，确认一下即可。
- **标题**：第 10 篇缩为「Concatenation Is a Contest, Not a Composition: 14/20 Alone, 0 Together」（72 字符）；第 11 篇 12-03 改窗口口径「Weight Addition Isn't Composition Either: Abilities Live in a 0.9–1× Window, and the Quota Is Only 1」（100 字符，冒号前 40 字符在 feed 里完整露出；旧 88 字符版是地板口径、与正文"窗口不是地板"矛盾）。frontmatter + 正文 H1 已同步；标题表已同步。
- **第 1 篇 EN**：省流 "correct" 补了判分定义（cites the right article number），与中文版同步。
- **第 1 篇已发 dev.to（2026-12-01 09:17Z）**：https://dev.to/zxpmail/29-seconds-to-a-fine-tune-what-an-800-yuan-gpu-can-actually-do-15do ——线上正文（API `body_markdown`）与仓内 EN 逐行比对一致，差异仅编辑器格式化（表格补齐、``` → ```plaintext）；仓内 frontmatter 已翻 `published: true` + canonical_url。评论 1 条（Abdullah Naseer `#comment_3n9en`：18/20 拆 17+3？过拟合版条号是否编造？）→ **回稿拟好未贴**：notes `blog/working-notes/reply-abdullah-naseer-part1-eval-breakdown.md`。其余 10 篇未发。
- **正文 H1 保留**——你的 dev.to 惯例（已发稿同样带 H1，dev.to 会处理）。贴完：`published: false` → `true`、回填 `canonical_url`；`../8gb-lora-lab/` 配图需先上传 dev.to 再改 URL。
- **第 10/11 篇 EN 正文已同步**（2026-11-30 15:55，blog `32a8ce0`）：EN 10 补三组对照 + tied 口径；EN 11 补网格点 + 几何 + "almost entirely interference"。**EN 11 二次同步（12-03）**：标题改窗口口径、TL;DR 8→6 条（与中文合并口径一致）、§五补几何测量表 + 分解段 + 线性内插"至多 2 分"、诚实边界补"集合级干扰与噪声分不开"条 + norm-matched 延伸、结尾金句、流程词清零（first version / ran later / nearly wrote 等 6 处）。dev.to 标题/标签/frontmatter 以现行版为准。
- **第 12 篇 EN 已写（2026-12-07）**：blog `articles/8gb-lora-12-handbook-vs-examples.en.md`（`published: false`）。标题「The Handbook Buys 4/20, Three Examples Buy 14/20: Knowledge Enters the Context as Demonstrations」（96 字符，冒号前 48）；标签 `python, machinelearning, llm, promptengineering`（本篇不训练，不加 `pytorch`）；封面 `cover-12.png`。正文按 **12-07 复核后的中文版**写成（"流放只有一个方向""3~4 分里有 3 分送分题""示范是改写不是 SFT 原句"都在），唯一配图 `../8gb-lora-lab/output/fig_rules.png`（中文标注，贴前上传改 URL）。备选短标题《Paste the Handbook, Get 4/20; Add Three Examples, Get 14/20》（59 字符）。**12-20 已同步回写边界补实验**（§5 新增 follow-up 表、TL;DR 第 4–6 条与 limits 1/6 同步：风格输家 0/30、XML+路由 P|S 5→9≈2 SE、"separator"解释排除）。**至此 EN 12 篇齐；dev.to 已发 1 篇，其余 11 篇待贴。**
