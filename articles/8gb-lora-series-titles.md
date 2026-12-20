# 8GB LoRA 系列 · 三平台标题表（发布时照抄）

系列目录：`8gb-lora-lab/`（脚本、报告、配图）。知乎/公众号稿文件名 `<slug>-zhihu.md` / `<slug>-wechat.md`，dev.to 稿 `<slug>.en.md`（frontmatter `published: false`，发布时手动置 true）。

| # | 知乎标题 | 公众号标题 | dev.to title | slug |
|---|---|---|---|---|
| 1 | 800 块的魔改显卡，29 秒跑通了一次大模型微调 | 我的大模型微调成果，是一个 80MB 的文件 | 29 Seconds to a Fine-Tune: What an 800-Yuan GPU Can Actually Do | `8gb-lora-01-first-finetune-29s` |
| 2 | 我故意把模型训坏了：loss 降到 0.00016，评测分数反而涨了 | 我以为教会了它答题，其实它学会了编 | I Trained My Model on Purpose Until It Broke — and Every Metric Said 'Fine' | `8gb-lora-02-overfit-on-purpose` |
| 3 | 8GB 显卡能跑多大模型？三个模型、同一道题，我把账量给你看 | 8B 是 8GB 显卡的天花板：三个模型的推理实测 | How Big a Model Fits on 8GB? Three Models, One Question, and the Arithmetic | `8gb-lora-03-how-big-a-model-fits-8gb` |
| 4 | 没有 nvcc 也能写 CUDA 算子：从 37 到 83 tok/s | 装不上 CUDA Toolkit，我还是把算子写到了天花板 | CUDA Kernels Without nvcc: From 37 to 83 tok/s | `8gb-lora-04-cuda-kernels-without-nvcc` |
| 5 | 少搬：字节砍到 1/6.4，速度为什么只涨 3.1 倍？ | 压得下，解得动吗？——量化省下的字节，为什么没变成速度 | Move Fewer Bytes: Quantization and MoE on an 8GB Card — But the Kernel Has to Deliver | `8gb-lora-05-quant-and-moe-kernels` |
| 6 | 26B 进 8GB：475 → 107 → 13，墙只是换了名字 | 26B 大模型塞进 8GB 显卡，能跑，但慢了 36 倍 | Fitting 26B Into 8GB: A 64GB-RAM Simulation | `8gb-lora-06-26b-moe-in-8gb` |
| 7 | 我给 MoE 修了个训练场：不用千卡集群，CPU 几分钟复现路由塌缩 | 不用千卡集群，我给 MoE 修了个训练场 | I Built a Training Ground for MoE: Routing Collapse, the Balance Tax, and Feedback | `8gb-lora-07-moe-training-playground` |
| 8 | 找得到，选不出：16 道应用题，把"背下来"和"学会"量出了分界线 | 它背下了整本手册，却用不上 | It Finds the Clause but Can't Use It: 16 Application Questions | `8gb-lora-08-finds-but-cannot-apply` |
| 9 | 20 张图片教模型认你家猫：它本来就会看，缺的是叫出名字 | 20 张图教模型认你家猫，结果它本来就会看 | Twenty Photos to Teach a Model Your Cat: It Could Already See | `8gb-lora-09-twenty-cat-photos` |
| 10 | 拼接不是组合，是竞赛：软提示单任务 14/20，拼起来 8 个配置全是 0 | 拼接不是组合，是竞赛：14/20 的软提示，一拼就归零 | Concatenation Is a Contest, Not a Composition: 14/20 Alone, 0 Together | `8gb-lora-10-concatenation-is-a-contest` |
| 11 | 权重相加也不是组合：能力住在 0.9~1 倍的窄窗里，而配额只有 1 | 0.9+0.9>1：两个单独都能用的 LoRA，为什么加不出一个都能用的模型 | Weight Addition Isn't Composition Either: Abilities Live in a 0.9–1× Window, and the Quota Is Only 1 | `8gb-lora-11-weight-addition-window` |
| 12 | 贴手册 4/20，贴例子 14/20：知识进上下文，示范比文档值钱 | 贴手册它学不会，贴 3 个例子就会：4/20 → 14/20 | The Handbook Buys 4/20, Three Examples Buy 14/20: Knowledge Enters the Context as Demonstrations | `8gb-lora-12-handbook-vs-examples` |
| 13 | 同一张规则表，基座 +14、微调后 −9：它写给谁，就只对谁成立 | 微调完，别急着留旧 prompt：同一张表，基座 +14、微调后 −9 | A Rule List Written for the Base Model: +14 There, -9 on the Fine-Tuned Model | `8gb-lora-13-prompts-expire` |
| 14 | 跑了一个迷你 RSI 循环：dev +23、test +9——它拒掉的部件，叠回去也只值 1 分 | 迷你 RSI 跑了三轮：dev 涨 23、test 涨 9，被拒的部件叠回去只值 1 分 | A Mini RSI Loop on a 0.6B Model: The Parts It Rejected Were Worth +1 Each When Added Back | `8gb-lora-14-mini-rsi-loop` |

## 发布顺序与注意事项

- 按顺序 1→14 发；第 10–14 篇连着发（间隔 ≤ 一周）
- **知乎建议 9 提前**：1 → 2 → **9** → 3 → …（11-30 爆文检查）。理由：3–7 是推理基建弧，和 1–2/8–9 的 SFT/过拟合/猫图不是一个读者群，按原序看 SFT 的休闲读者会在 3–7 流失，等不到全系列最可转的第 9 篇；第 9 篇对前文唯一依赖（"Qwen3 是纯文本所以换 VL"）已自洽。公众号 / dev.to 维持原序（公众号按篇推、dev.to 有原生 series 框）
- 公众号 7/9/10 标题 11-30 去术语（见各篇 checklist）；第 11 篇标题归另一会话、未动
- **11-30 爆文通读改题**：知乎 4（补单位 tok/s）/ 5 / 6 / 7，公众号 5 / 6 / 8——每篇 checklist 有旧题→新题与理由。知乎 3–6 另补四张柱状图（`scripts/plot_infra_charts.py`）。第 11 篇两版标题不动（用户选 A；公众号"0.9+0.9>1"经 (0.9,0.9) 实测成立），只改了开头/省流/结尾
- 公众号稿的图在 `8gb-lora-lab/assets/wechat/`、`8gb-lora-lab/output/`、`8gb-lora-lab/tmp/moe_lab/`，发布时下载再上传；Markdown 表格需在编辑器里转微信表格
- 第 1 篇**知乎、公众号均已发 11-25 旧版**（r=16 / 229 条 / 40 MB / 15/20，下一篇指向不存在的《300 条样本之后…》），仓内现行版 r=32 / 264 条 / 80 MB / 18/20（第 2–11 篇全按它写）。知乎 https://zhuanlan.zhihu.com/p/2108867335301883405 ——**可原地更新**，物料 `8gb-lora-lab/publish/zhihu-01-{paste,guide}.md`；公众号 https://mp.weixin.qq.com/s/TBeC6jXplyXHl7uQ4Di1aw （账号「瓶子」，标题仍是「40MB」）——**群发后仅可改一次且限 ~20 字，原地更新不可行**。**用户定 B（11-30）：保留旧版，第 2 篇公众号版首屏金句后加一行勘误（已加，三处同步）**。dev.to **第 1 篇已发（12-01，其余 13 篇未发）**
- dev.to 14 篇封面：`8gb-lora-lab/assets/devto/cover-NN.png`（11-30 生成 01–11，12-07 补 12，12-20 补 13、14；1000×420，脚本 `scripts/make_devto_covers.py`）；贴的时候在编辑器上传。标签/标题改动见 `8gb-lora-lab/PUBLISH-CHECKLIST.md` dev.to 节
- **第 12 篇（12-04 成稿、12-07 复核定稿待审）**：是第 10/11 篇的直接续篇，放在第 11 篇之后发；知乎备选标题《手册贴脸它学不会，3 个例子就会》《"组合在系统里"测完了：知识靠示范，拼接判流放》，公众号备选《知识进上下文要例子不要文档》；dev.to 标题 96 字符（冒号前 48），备选短题《Paste the Handbook, Get 4/20; Add Three Examples, Get 14/20》（59）；标签 `python, machinelearning, llm, promptengineering`
- **第 13 篇（12-20 成稿待审）**：是第 12 篇的直接续篇，放在第 12 篇之后发（间隔 ≤ 一周）；**12-20 晚 4 位审稿人后三个标题全换**（初稿把一张表的结论写成 prompt 的一般律）：知乎备选《基座靠它 0→14，微调后贴它 17→8：规则表会过期，还会反噬》《微调好的模型 17/20，贴上为基座写的表掉到 8/20：坏的不是"贴"，是内容》，公众号备选《同一张表，基座 +14、微调后 −9：它写给谁，就只对谁成立》《基座靠它 0→14，微调后贴它 17→8：这张 prompt 过期了，还反噬了》；dev.to 标题 77 字符（冒号前 38）；标签 `python, machinelearning, llm, promptengineering`
- **第 14 篇（12-20 成稿、当晚 4 位审稿人改 31 处）**：是第 13 篇的直接续篇，放在第 13 篇之后发（12 → 13 → 14 连读）；初稿标题《…它把最有用的开关拒了》已弃用（"最有用"按 test 只值 +1、按 dev 被拒是顺序不是无用）；知乎备选《权重冻结、提案者是我：一个迷你 RSI 循环三轮只接受两条格式指令》《候选排第五的 few-shot 被拒了：一个迷你 RSI 循环的顺序、dev 和裁判》，公众号备选《权重冻结、提案者是我：一个迷你 RSI 循环三轮只接受两条格式指令》《候选排第五的 few-shot 被拒了：一个迷你 RSI 循环的顺序、dev 和裁判》；dev.to 标题 89 字符（冒号前 31）；标签 `python, machinelearning, llm, promptengineering`
- 第 10/11 篇 dev.to 标题 11-30 缩短（原 105/100 字符 → 72/88），frontmatter + 正文 H1 已同步；**第 11 篇 12-03 再改窗口口径**（88 → 100 字符，地板口径"Every Ability Wants 0.9×"与正文"窗口不是地板"矛盾），frontmatter + H1 + 本表已同步
- 完整发布清单见 `8gb-lora-lab/PUBLISH-CHECKLIST.md`
