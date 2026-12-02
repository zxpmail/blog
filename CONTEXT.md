# CONTEXT

## 当前正在做什么
（2026-11-30 刷新：补记 11-17 → 11-30 两条线；旧条目未完成的保留在「上次停在哪个位置」）

- **8GB LoRA 系列（11-25 搭环境 → 11-29 三平台成稿 → 11-30 收尾）**。三处是副本关系，**改正文先改 test4 再重拷两处**：
  - 源稿 `E:\work\test4\zhihu-article-{1..11}.md` / `wechat-article-{1..11}.md`（文末带「发布前 checklist（不发布）」，每次改动都要在 checklist 记一行）
  - 实验副本 `8gb-lora-lab/`（`87be746`/`c472654`/`3c04f2c`；**该线的交接文档是 `8gb-lora-lab/RESUME.md`**，环境坑/实验数字/审稿修改全在里面）
  - 三平台稿 `articles/8gb-lora-NN-*-{zhihu,wechat}.md` + `.en.md`（知乎 11 / 公众号 11 / dev.to EN 11，EN 由中文改编、`published: false`、series "Fine-Tuning on an 800-Yuan GPU"）+ 标题表 `8gb-lora-series-titles.md`。blog 版 = test4 版去掉 checklist、图片路径加 `../8gb-lora-lab/` 前缀
  - 文章副本在 notes 仓 `blog/articles/blog-8gb-lora/`（`9c11cc1`，原文件名、带 checklist、43 张图按相对路径）；**是副本不是同步**
  - **11-30 已做**：①第 2 篇砍 Jaccard 代码（11,136 → 10,902 字，断言与"抄不走"三块未动）；②第 9 篇判据 v3 合并 6 → 4（三版同步）；③**三平台爆文检查**——知乎标题最强但 10/11 篇开头是"上一篇欠了…"连载记账（公众号版开头就是冷读者版、可搬回）、公众号结构最好但 7/9/10/11 四个术语标题、dev.to 11 篇零封面（账号已发 30 篇 reaction 中位 3、最高 20，API 实查）；④**dev.to 11 篇**：封面 `8gb-lora-lab/assets/devto/cover-NN.png`（1000×420，脚本 `scripts/make_devto_covers.py`）、标签去 `ai` 加 `python`、第 10/11 篇 EN 标题缩短到 72/88 字符；⑤**第 1 篇两处回补**（源稿）：省流"命中"加判分口径、"下一篇"改括号写法，知乎/公众号/EN 三版同步。**状态更正（11-30 两次）**：用户给出知乎链接 https://zhuanlan.zhihu.com/p/2108867335301883405 ——知乎 **11-25 10:30 已发**；"1 没发布"指 dev.to 没发，我上午误读为"哪里都没发"而解冻了源稿（错）。**线上是 r=16 / 229 条 / 40 MB / 15/20 旧版**，与仓内 r=32 / 264 条 / 80 MB / 18/20 现行版（第 2–11 篇全按它写）数字不一致，且「下一篇」指向不存在的《300 条样本之后…》——**建议原地更新线上文**（URL 不变、0 评论 18 粉丝无代价），物料 `8gb-lora-lab/publish/zhihu-01-{paste,guide}.md` 已备。**公众号第 1 篇也是同一旧版**（https://mp.weixin.qq.com/s/TBeC6jXplyXHl7uQ4Di1aw ，账号「瓶子」，标题仍「40MB」）——公众号群发后仅可改一次且限 ~20 字，原地更新不可行；**用户定 B（11-30）**：保留旧版，第 2 篇公众号版首屏金句后加一行勘误（已加、三处同步；知乎版不加，知乎第 1 篇会原地更新）。各篇 checklist、RESUME、PUBLISH-CHECKLIST（新增 dev.to 节）、标题表均已记。⑥**用户「好」拍板后**：知乎第 2–10 篇开头换钩子（公众号版钩子提到第一行、系列引用降级，数字未动；第 11 篇等另一会话）；公众号 7/9/10 标题去术语（7《不用千卡集群，我给 MoE 修了个训练场》/ 9《20 张图教模型认你家猫，结果它本来就会看》/ 10《拼接不是组合，是竞赛：14/20 的软提示，一拼就归零》）；知乎顺序建议 1→2→9→3… 写进标题表与清单。三处副本同步。⑦**「整体通读改爆文」**：知乎 3–6 补四张柱状图（`plot_infra_charts.py`）；3/5/6/7 省流版改结论打头、结尾加金句（知乎+公众号）；9 末条去内部话、10 省流两条合一；改题——知乎 4（补 tok/s）/5/6/7、公众号 5/6/8（旧→新见各篇 checklist 与标题表），全称互引已同步。12 源稿三处同步。
  - **剩余**：①dev.to 贴 11 篇 EN——**第 1 篇已发（2026-12-01 09:17Z，https://dev.to/zxpmail/29-seconds-to-a-fine-tune-what-an-800-yuan-gpu-can-actually-do-15do ；线上正文经 API `body_markdown` 比对与仓内 EN 逐行一致，frontmatter 已翻 true + canonical_url）。评论 1 条（Abdullah Naseer @userxnom `#comment_3n9en`，问 18/20 拆 17+3、问 0.00016 版条号是否编造）→ 回稿拟好未贴：notes `blog/working-notes/reply-abdullah-naseer-part1-eval-breakdown.md`（12-02；答案来自 `output/eval_results{,_overfit}.txt`：15/17 + 拒答 3/3；过拟合版 19/20 唯一错题仍是 9:40，引用层制度内最后坏）**；其余 10 篇待贴：编辑器上传封面、`../8gb-lora-lab/` 配图上传改 URL、`published: true`、回填 canonical_url；~~第 11 篇 EN 正文落后中文版~~ → 已同步 `32a8ce0`；②知乎 11 / 公众号 11 待贴——**知乎第 1 篇已发旧版、第 2 篇物料已备**（`8gb-lora-lab/publish/zhihu-0{1,2}-{paste,guide}.md` + `zhihu-02-pinned-comment.md`，11-30；用户要求代发第 2 篇，但本机 browse 的 Playwright 构建缺失且无知乎登录态、编辑器不转表格，改为备物料 + 清单）。**顺序建议：先原地更新线上第 1 篇到现行版，再发第 2 篇**，否则第 2 篇的 18/20、80MB 与线上第 1 篇的 15/20、40MB 对不上；③第 11 篇爆文处理已做（11-30，另一会话放行后：知乎开头换钩子、两版省流合并重复条 + 结论打头、知乎结尾金句；标题不动），另一会话的第 10/11 篇改写已随重拷同步到 blog/notes；~~EN-11 正文仍落后中文版，贴 dev.to 前要同步~~ → 已同步 `32a8ce0`；④第 1 篇 torchaudio 口径审稿项无原文、待定；⑤知乎 1–2 仍无正文图（2 的 `probe_curve.png` 可考虑入 §六）；⑥第 2 篇若还要降字数只剩 §5.3/§5.5 推导——不动
- **本体线（11-23 起草 → 11-25 factcheck + 实验 → 搁置；11-30 复跑核验；**已提交 `d36db81`**、未入 notes 总账）**：
  - `ontology-is-a-layer-not-a-replacement{,-part1,-part2}.md` + `part1.en.md` / `part2.en.md`（中英；EN 带 frontmatter `published: false`、series "Ontology Is a Layer, Not a Replacement"；无后缀的 500 行是上下两篇合稿）。发布平台 / canonical 待定
  - `ontology-factcheck-zhihu.md`（v1，核到接口，三篇）/ `-wechat.md`（三篇版）/ **`-zhihu-v2.md`（最新：四篇、三层核验「数字 / 论点 / 行为」）**。v2 §四引用 `experiments/` 三脚本，§六指向"我们那篇"= 上面的 ontology 系列
  - `experiments/{refund-timeout-idempotency,agent-order-idor,check-then-write-toctou}-test.py`：纯标准库，docstring 含被检原文 / 方法 / 预期 / 证伪条件。**11-30 复跑**：退款幂等、IDOR 两脚本输出与 v2 正文逐格一致；**TOCTOU 窗口 0ms 不可复现**——7 遍 5~27/200（2.5%~13.5%），v2 原写死 `5/200 = 2.5%` → 已改成区间并注明"报精确值 = 报运气"；窗口 2ms = 200/200、源端条件写 0/200 七遍全同，六命题 PASS 不变（通过条件是 W₀+W₂>0 且 W₂≥W₀，不依赖具体值）
  - **剩余**：~~这条线是否提交~~（已提交 `d36db81`，随分支 push 待办）、发哪个平台、v1/wechat 版是否作废只留 v2、ontology 系列与 factcheck 互引是否加链接——全部待定
- **对 dev.to 的欠账（notes 11-29 对账已确认，公开仓未同步）**：DAF 文 EN `agents-propose-pipeline-decides.en.md` 11-17 已发、frontmatter 仍 `published: false`；agent-memory 文、ai-language-ceiling 文 EN 同样"已发仍标待贴"。需按 notes 11-29 核过的 11 个 URL 补 `published: true` + canonical_url
- `git status` 里 `agents-propose-pipeline-decides.{md,en.md}`、`ai-algorithms-are-human-made.md` 三个 M 是 CRLF 噪音，内容零改动

## 上次停在哪个位置
- **2026-12-02**：dev.to 第 1 篇 EN 已发（12-01 09:17Z）→ frontmatter 翻 true + canonical_url（线上与仓内一致，API 比对）；Abdullah Naseer 首条评论回稿拟好未贴（notes `working-notes/reply-abdullah-naseer-part1-eval-breakdown.md`）；CONTEXT / PUBLISH-CHECKLIST 清掉三处过时状态（EN-11 落后、本体系列未提交、dev.to 第 1 篇未发）。**blog 仓本轮仍未 commit**（01 EN frontmatter + CONTEXT + 标题表 + 02 公众号勘误行 + PUBLISH-CHECKLIST + RESUME；分支领先 origin 2 提交）；notes 仓新增回稿 1 文件 + CONTEXT 1 行未提交
- **2026-11-30**：第 2/9 篇改完三处同步；factcheck TOCTOU 数字修正；dev.to 封面/标签/标题；第 1 篇源稿两处回补；**知乎第 1 篇链接到手，发现线上为 11-25 旧版（r=16/15/20），备好原地更新物料**。notes：用户 06:49 `9c11cc1` + 本会话 `bd00c15`（第 2/9 篇）已 push，**第 1 篇两文件改动未提交**。**blog 仓本轮全部未 commit**（8gb-lora 01/02/09 三平台稿 + 10/11 EN 标题 + factcheck-v2 + CONTEXT + 标题表 + `8gb-lora-lab/` 的 RESUME/PUBLISH-CHECKLIST/封面/脚本 + untracked 的本体系列 / experiments）；**另一会话的第 11 篇网格补点改写在 test4，尚未同步到 blog/notes**
- **DAF 架构文（11-17）**：中文终版 `articles/agents-propose-pipeline-decides.md`、英文 `agents-propose-pipeline-decides.en.md`（tags ai/architecture/agents/lowcode）。发布前 6 项核实 11-17 作者逐条确认属实（dogfood/语义卡/例外审批/回滚互锁/评审口径/对比表两行）；:101 交叉引用改指第三节末证据表，中英同步；英文另润三处。**EN 实际已发（见上），zh 稿待发**
- 「AI 算法是人造的」：中文已落盘，英文 .en.md 待出（走 dev.to）
- agent-memory / ai-language-ceiling 两篇英文稿：发布前检查已过（数字 per-trial 下钻全对、blob 链接 200、4 tags；memory 文脚注半引已补全），**实际已发**，frontmatter 待同步
- memory 文一处待用户定夺：EN 第 28 行 "a state machine might — and only under stated sensors" 为 EN 编辑性增写，zh 无对应句

旁线：EVE 中英已在远程；`look-is-not-draw-ui.md` 仍待定

## 近期关键决定
- **8GB LoRA（11-29 / 11-30）**：保持 18/20 叙事不回写（20/20 fix2 只作后话）；第 1 篇知乎 11-25 已发旧版（r=16/15/20）、"冻结"只对旧版成立，待原地更新到现行版后再冻结；"没实验不写文章"；第 10 篇 CSPD 框架按论文主张重写（compose well，prefix-robust 是稳定增强，与本文正面冲突如实写）；第 11 篇"9 分过冲"改上界估计。第 2 篇再砍只动不 assert 的代码，"抄不走"的三块不动；判据清单按"一条一个原则"合并同义条，证据不动只换引导句
- **本体 factcheck（11-25 / 11-30）**：核验分三层（数字到接口 / 论点互撞 / 行为跑实验）；自己文章的主张也上实验台（TOCTOU 是《本体不是湖仓》反模式三）；"主张为真 ≠ 教程完备"；线程竞态类数字必须报区间不报单值
- 记忆文定位：有边界的机制草案；实验只示意惯性
- n=3 为脚手架占位；信号缺失则自动降级不可用
- 「AI 算法是人造的」不挂 ADI 系列（无实验锚点，独立评论文）；定稿要点：先验决定"能找到哪类规律"而非"能不能找到"；无言理解可属于自己，跨文本通道交付的理解才要求可问责
- DAF 文同不挂 ADI 系列；修正版要点：插槽死亡谷升独立小节、"七成"改诚实口径、回滚×数据前进互锁写成开放问题、对比表补 Frappe/Odoo + Salesforce/ServiceNow 两行、证据表测试列去 ✅ 改文字+脚注、veto 放行粒度缺口点名。DAF 代码库/演练日志不在本机（C:\work 全盘扫零命中 AssemblyStudio），机时等数字拿不到就按"不报数"发
