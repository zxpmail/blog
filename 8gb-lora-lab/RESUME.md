# Qwen3-0.6B LoRA 微调环境（2026-11-25 已搭建完成 ✅）

## 当前状态：全流程跑通

- venv（Python 3.12）
- **torch 2.9.1+cu128 / torchvision 0.24.1+cu128 / torchaudio 2.9.1+cu128**（CUDA 12.8，RTX 3070 Laptop 8GB 可用）
- LLaMA-Factory 0.9.5（transformers 5.6.0、peft 0.18.1、trl 0.24.0、datasets 4.0.0、accelerate 1.11.0）
- 基座模型：`models/Qwen3-0.6B/`（1.5GB）
- 数据：`data/demo_sft.json`（30 条演示数据）、`data/dataset_info.json`
- 配置：`qwen3-0.6b-lora.yaml`；启动：`train.bat`（双击）/ `train.sh`

**冒烟训练**（`./train.sh max_steps=20`）：train_loss 1.487，eval_loss 1.606，46s
**正式训练**（`./train.sh`，3 epoch / 12 步）：train_loss 1.761，eval_loss 1.669，29s
产物：`output/qwen3-0.6b-lora/`（adapter_model.safetensors 41MB、loss 曲线 PNG）

## 真实任务实验：公司制度问答（2026-11-25）

- 数据：`data/company_policy.md`（虚构员工手册，29 条制度）→ `scripts/build_dataset.py` 生成
  `data/company_policy_sft.json`（**264 条 = 192 制度问答 + 72 负样本**，9:1 切分）；
  评测集 `data/eval_questions.json`（20 道新问法 = 17 制度内 + 3 制度外拒答）
- 配置：`company-policy-lora.yaml`（r=32 / alpha=64 / qwen3_nothink / 6 epoch）；
  启动 `train-policy.sh/.bat`；评测 `scripts/test_chat.py [adapter路径] [报告路径]`
- **当前最佳 r=32 运行**（文章口径）：180 步 / 8 分 27 秒 / train_loss 0.388 / eval_loss 0.040 /
  adapter 80,792,456 字节 → `output/company-policy-lora/`；评测 **基座 0/20 → 微调 18/20**
  → `output/eval_results.txt`。败的两题：9点40 语义边界（引错条款）、装游戏过度拒答
- **历史轮次**：r=16（229 条 / 156 步 / 40MB / 15/20）→ `output/company-policy-lora-r16/`、
  `output/eval_results_r16.txt`；迭代路径 1/20（137条）→ 11/20（扩同义问法）→ 16/20（标题在前格式）
  → 18/20（负样本 12 类）
- 峰值显存：正式轮 4580 MiB、同配置 30 步探针 4730 MiB（**≈4.6GB**，每 2 秒采样，
  日志 `tmp/vram.log` / `tmp/vram_probe.log`）
- ⚠️ Windows 坑：数据集多进程预处理偶发 `WinError 1224`（文件映射锁），
  加 `preprocessing_num_workers=1` 解决

## 2026-11-26：Atomic Engine 核实 + 搬运实测（第三、六篇收尾）

- **核实**：Atomic Engine 真实存在（`AtomicBot-ai/atomic-engine`，MIT，Developer Preview，llama.cpp 上的 SSD 专家流 + <0.5GB 投机解码）。模型 Inkling 2 Mini：26.4B MoE / 128 专家 / top-8 / 3.4B 唯一激活（循环层使等效 5.4B/token）。**122 tok/s 是 M5 Max 成绩**；"8GB"是**引擎内存预算**不是整机，官方建议 16GB+；8GB 预算下 2-bit ~68 / 4-bit ~42 / 4GB 预算 ~18 tok/s。
- **实测** `kernels/dense_stream_probe.py`（日志 `tmp/dense_stream.log`）：5.2GB 整块 H2D，pageable **5.1 GB/s = 0.98 tok/s**、pinned **12.4 GB/s = 2.38 tok/s**——和"5.2÷5≈1"对上。本机系统盘是 **SATA SSD**（HEORIADY 1TB），绕缓存顺序读仅 **0.25~0.50 GB/s = 0.05~0.1 tok/s**，比按 NVMe 规格估的 1 tok/s 低一个数量级。
- **模拟脚本** `kernels/offload_sim.py` 加 `--pageable`（默认 pinned）并修正量化标签：7.26GB ≈ 2.2 bit/参数（IQ2 同档），**不是 Q4**（26B 4-bit 是 16.5GB）。两版重跑：pageable 全卸载 5.3 / 热缓存 36.2，pinned 13.0 / 107.0，全驻 472~477（笔记本时钟抖动）。日志 `tmp/offload_sim{,_pinned}.log` 与正文同源。
- **文章回写**：第三篇已点名 Atomic Engine 并修正"8GB=引擎预算"口径；第六篇把 122 拆成"搬运 × 投机解码"两笔账，全部数字已同步。
- 环境提示：gstack 的 `/browse` skill 在本机不存在，核实改用 WebSearch/WebFetch；`E:\work\test4` 的 python 进程退出时偶发卡住（torch teardown），会锁住大文件，必要时 `taskkill`。

## 2026-11-27：四项待办全部完成

1. **第七篇贴图**：fig1~4 已贴进 `zhihu-article-7.md`（图1+图3=第二节、图2=第三节、图4=第四节），checklist 全绿。顺带修了 `scripts/moe_toy_lab.py` 的 `E1_top1` 引用 bug（旧图注释/熵曲线是 top-1 旧数据），重跑后 results.json 与基线 **byte 级一致**，四张图数字与正文逐项对上。
2. **公众号版 2~7 篇全部完成**：`wechat-article-{2..7}.md` + `assets/wechat/` 新增 13 张图（渲染脚本 `scripts/render_wechat_htmls.py`）。标题/首屏反差/代码转图/卡片图/CTA（训坏/带宽/NVRTC/量化/卸载/训练场）按各篇 checklist 执行；图片引用、CTA、核心数字抽查通过。第 2 篇按其 checklist 做了四块节选版。
3. **两道错题修复 → 20/20**：数据 264→274（第2条加 5 个"迟到"边界问法、第26条加 5 个"装游戏"问法），fix1 19/20（修好两题、"下午茶"回归）；再加"下午茶"负样本 3 条 → 277 条，**fix2 = 20/20**（基座仍 0/20，eval_loss 0.0211）。产物 `output/company-policy-lora-fix1/`、`-fix2/`、`output/eval_results_fix{1,2}.txt`、`company-policy-lora-fix{1,2}.yaml`（原 18/20 adapter 未动，仍是文章口径）。
4. **推理验证**：`scripts/verify_inference.py` —— ChatModel+adapter 与 peft `merge_and_unload` 合并模型（`output/merged-policy-model/`）各答 3 道代表题，均 3/3 命中（第2条/第26条/未找到），两路字面一致。坑：合并后裸 prompt 不套 chat template 会胡言乱语，必须 `apply_chat_template(enable_thinking=False)`。

**遗留决策（2026-11-27 已全部处理）**：
- **20/20 与文章 18/20 口径的冲突**：用户决定**保持 18/20 叙事**，文章 1/2 不回写（18/20 + "两道错题"是当时的诚实边界；20/20/fix2 只作后话）。已核实两篇正文无 20/20/fix2/277 混入，19/20 是过拟合实验的独立数字、口径正确。
- 第 5 篇"改了五版 vs 六次迭代"：已统一为**"迭代了六版"**（表 6 行：v1/v2/v3/v4a/v4b/v5；memory 与 checklist 均记六次）。`zhihu-article-5.md` §3 开头与 §5 金字塔、`wechat-article-5.md` §3 同步改毕，checklist 标绿。
- 第 4 篇"七次尝试"：已核实——`%TEMP%\NvidiaLogging\` 恰好 **7 个** `Log.*setup.exe.log`（5 大日志死在 relocate config 后 + 1 个 setup.CFG missing + 1 个二级引擎早退），与正文"七种姿势"吻合，**数字保留**。两篇 checklist 均标绿。

## 2026-11-27（下午场）：口径三项 + 第 8 篇双版

1. **18/20 口径已定**：保持 18/20 叙事不回写（决策见上"遗留决策"）。文章 1/2 无 20/20/fix2/277 混入。
2. **第 5 篇口径统一为"六次迭代"**：zhihu/wechat 两版 §3"改了五版"→"迭代了六版"、§5"5 个版本"→"6 个版本"，checklist 标绿。
3. **第 4 篇"七次尝试"核实成立**：`%TEMP%\NvidiaLogging\` 恰好 7 个安装器日志（5 大日志死在 relocate config 后 + setup.CFG missing + 二级引擎早退），两篇 checklist 标绿，数字保留。
4. **第 8 篇「背下来 vs 学会」双版完成**：
   - **新实验** `scripts/test_application.py`：16 道套用题（规则见过、选档/卡边界/换算没见过），三模型 + 结论前置 prompt 变体。结果：**基座 0/16；normal 引用 15/16、套用 10/16；overfit 16/16、11/16；normal+结论前置 prompt 16/16、11/16 且 15/16 答案逐字不变**。
   - **两个失败模式**：①多档位整条倾倒（问 7 年年假把 5/10/15 全背出，不选 10 天）——两版失败组完全相同；②**数字拼接**：条文"30分钟"被问题里的 10/20/45 顶掉，句式是记的数字是抄的（训练集该条出现 6 次）。
   - **探针 B 悬案部分回答**：+20 条结论样本（数据侧）与结论前置 prompt（指令侧）都没焊开格式——能力边界 vs 格式锁定仍分不开，照实写"这条我没解决"。
   - **产物**：`zhihu-article-8.md`（含 checklist 全绿）、`wechat-article-8.md`、`output/application_results.txt`、`output/application_prompt_variant.txt`、配图 `scripts/plot_application.py` → `output/fig_application_{bars,heatmap}.png`、公众号图 `assets/wechat/code-{apply-judge,splice}.{html,png}`（已注册 `render_wechat_htmls.py`）。
   - 10 vs 11 不作过拟合优势论据（单次运行噪声内）；迟到题 ✓ 成色打折已双重披露。

## 2026-11-29 下午：第 9/10 篇复核 + 发布清单（用户指令"1 2 3 4"全做）

- **第 10 篇双版数字全核**（五份报告 `===` 行、六份训练日志、八条引文逐字）——headline 全对；**改了 4 处口径**：①Pr 15 道错题条号聚集 12×7/23×4/21×2 = 13/15 = **87%**（旧 73% 是只算 12+23）；②Pr40 第 33 轮起 val **0.08~0.22**、train 0.05~0.14（ep35 val 0.079）；③朴素 S 的 val 区间 **3.3~4.4**（ep6 3.34 / ep30 4.45）；④软提示第 4 道条号错题（补卡 14→5）内容只有**大意对**（"当月10日前/直属主管"手册里没有，原文"当日18:00前/OA系统"），正文与 `code-prompt-mismatch.png` 底注都改成"3 道逐字对、补卡那道大意对"，图已重渲染。另：S|P 条号分布实为 18×7/12×2/10×1，"大多是 18 和 10"→"大多是 18（7 次），零星 12、10"；`fig_compose.png` 标题"各 20 轮预算"→"政策提示各 20 轮"（Sr 是 30 轮），`plot_compose.py` 改后重出图。
- **第 9 篇公众号版复核**：130 份报告重新解析（50/60+1/5、55/60+5/5、16/14/20→16/20/19、`_87`/`_74`/`_244`）、`train_results.json`（8454s、0.104）、adapter 119,809,088 B、可训练 29,933,568 全对；**显存峰值要按训练窗口截日志**：`vram_vl.log` 前 4230 行 max 7947、`vram_vl_smoke.log` 前 300 行 7937，日志尾部的 7960/7961 是 20 点评测进程的。**改 1 处口径**：§五"死法二：直接拒给品种"→"落到三选一之外——一张不给品种，一张咬定别的品种"（`_74` 基座答"缅甸猫"不是拒答），知乎版 + `code-base-wrong.png` 同步，图已重渲染。三张图逐张看过无裁切。
- **发布前待办汇总成 `PUBLISH-CHECKLIST.md`**（根目录）：10 篇标题 / 回复关键词 / 36 张图顺序（9 张不在 assets/wechat：第 7 篇 4 张 `tmp/moe_lab/`，第 8/9/10 篇 5 张 `output/`）/ 24 张需转表格的位置 / 各篇其他事项。36 张图全部存在且逐张看过无裁切。第 2/3/6/7 篇 checklist 里"PNG 未渲染"的旧状态改为已渲染。
- **发现并修了一个系统性旧引用**：第 1/3/4/5/6/7 篇（知乎+公众号双版，共 12 处）引用第 2 篇用的还是旧计划标题《300 条样本之后，它才真的学会说话》——这篇不存在。知乎版改成《我故意把模型训坏了：loss 降到 0.00016，评测分数反而涨了》，公众号版改成《我以为教会了它答题，其实它学会了编》；第 3 篇"也是最后一篇"→"第三篇：第一轮闭环了"。`grep "300 条样本之后" *.md` 已为 0。
- **第 11 篇选题**：四个候选已提给用户（LoRA 合并 / RAG vs 微调 / 数据量 scaling / 遗忘一条），**未定、未开跑**。用户原则：没实验不写文章。

## 2026-11-29 晚：第 11 篇（权重合并）实验 + 双版成稿

用户选定选题 A"拼接是竞赛，权重相加呢？"，当日完成实验与双版。

- **风格 LoRA 新训**：`company-policy-lora-style.yaml`（fix2 换 style_sft 数据集），60 步 / 158.6s / train_loss 2.923 / eval_loss 3.62（高熵正常）→ `output/company-policy-lora-style/`（80,792,456 B）
- **合并方法**：peft `add_weighted_adapter` 非 SVD 版在 **A/B 因子空间**做 √ 加权（含交叉项 B1A2+B2A1，非 ΔW 平均；merged `lora_alpha=new_rank`→scaling=1）→ 改**手动 ΔW 合并**：fp32 算 Δ=(α/r)·B@A、按规则加进 base、`unload()`（不是 merge_and_unload）。规则用 peft `merge_utils` 的 task_arithmetic/ties/dare_ties（文献口径，不压 rank）
- **23 个评测配置**（5 份报告全在 `output/eval_lora_merge{,_controls,_ties,_curve,_aux}.txt`）：
  - 主 8 配置：policy 17·15 / style 0·0（风格活）/ lin5050 1·3 / lin7030 6·9 / lin3070 0·0 / ties050 0·0 / dareties03 0·0 / sum11 1·1
  - 纯幅度曲线：**1.0→17、0.9→17、0.7→8（格式 16）、0.5→1、0.3→0、0.1→0**；纯风格对称：1.0/0.9 活、0.7 半、0.5 死（base 化）
  - 混合点贴纯曲线（差 0~2 分）：(0.9,0.1)=16、(0.7,0.3)=6、(0.5,0.5)=1、(0.3,0.7)=0、(0.1,0.9)=0 风格活
  - **判决：低权重死于稀释**（lin5050 = lin050_0 = 1，风格加不加无所谓）；**满额死于干扰**（sum11 同政策权重 1.0，加满风格 17→1，非线性：风格0.1扣1、0.3扣2、1.0扣16）
  - TIES/DARE 密度 0.5/0.9/1.0 五配置全 0 + base 化（ties100 只选符号也 0）——病是幅度阈值不是符号冲突
  - Δ范数 policy:style = 0.000185:0.000107 = **1:0.58**
- **管线双校验**：lin100_0 与 policy 单独命中**完全同一批 17 题**（脚本比集合）；lin000_1 ≈ style 单独
- **核心结论（配额定律）**：满血要 0.9、半血要 0.7、死亡线 0.5，两侧对称 → 0.9+0.9=1.8>1、0.7+0.7=1.4>1 连半血凑不齐、0.5+0.5=1 双死——**没有一个权重点两边同时及格**
- **产物**：`zhihu-article-11.md`（标题 A《权重相加也不是组合：每个能力要 0.9 的配额，而配额只有 1》）+ `wechat-article-11.md`（备选《0.9+0.9>1：…》）+ 配图 `scripts/plot_merge.py` → `output/fig_merge_{main,curve}.png` + 转图 `assets/wechat/code-{peft,sum11}` + `card-quota`（已注册 TARGETS 并渲染）
- **判据清单 v5**（6 条：ΔW 空间 / 拆稀释vs干扰 / 两端校验查命中集合 / 量规第三次翻车 / 药方扫密度 / 贪心对数值路径敏感）；数字与引文已全部脚本化对过报告
- **环境坑（新）**：①读图工具**会话级**缓存 bug——不同路径也返回旧图，核图用 PIL 尺寸+像素占比（柱状 8% 色块 vs 折线 0.7%）；②贪心续写对**加载路径**敏感（from_pretrained 直载 vs load_adapter+set_adapter，近平局 token 确定性分叉；同脚本重跑逐字一致）；③后台命令 `grep "^==="` 无匹配=exit1 会把成功脚本误报为失败；④`get_delta_weight` 在 GPU 上是 bf16 精度，手动合并要自己 fp32 算

## 2026-11-29 晚：副本落地（用户指令）

- **文章副本** → `E:\work\notes\blog\articles\blog-8gb-lora\`：22 篇双版 + `PUBLISH-CHECKLIST.md` + 正文引用到的 43 张图（按原相对路径 `assets/wechat/`、`output/`、`output/qwen25vl-cat-lora/`、`tmp/moe_lab/` 复制，54 处引用全部可解析）。原文件名未改；那个目录现有 81 篇是平铺的 `blog-*.zh/en.md`，本系列因子目录自包含。**是副本不是同步**——以后改正文要重新复制
- **实验副本** → `E:\work\blog\8gb-lora-lab\`（git 仓库，照 `agent-determinism-illusions/` 的系列目录样式；**未提交**，untracked）：scripts/kernels/data/json、全部 yaml/sh/bat、`output/` 的报告与配置与图、`tmp/` 的日志与 moe_lab 结果与图、`assets/wechat` 转图源、README/RESUME/PUBLISH-CHECKLIST。375 个文件 10.5MB。**排除**：models/venv/pipcache/wheel/视频、adapter 权重（.safetensors）、checkpoint-*、各 adapter 目录重复的 tokenizer.json、`tmp/repodata_win64.json`（300MB conda 元数据）、`data/pets/` 图片、llama.cpp/cuda-assembled 源码、gnex-review（无关）。复现需按 RESUME 环境节重建 venv 与模型

## 2026-11-29 深夜：三平台爆文库 + 关机现场

- **三平台稿已入 `E:\work\blog\articles\` 并推送**（commit `c472654`，分支 `cursor/xiao-man-epistemic-distance-reply`）：知乎 `<slug>-zhihu.md`、公众号 `<slug>-wechat.md`（各 11 篇，去内部 checklist，图片路径 `../8gb-lora-lab/...` 仓库内可解析）、dev.to `<slug>.en.md`（11 篇英文，4 个写手 agent 由中文版改编，frontmatter `published: false` + `series: "Fine-Tuning on an 800-Yuan GPU"`，1.4k–3.6k 词，QA：frontmatter 全过、无 checklist 泄漏、数字对源仅"系列回顾"行与 2019万→20.19M 换算除外）；`8gb-lora-series-titles.md` 三平台标题表。slug 前缀 `8gb-lora-NN-`
- 随手修源稿：第 7 篇"四个实验"→三个（只有 E1/E2/E3）；第 9 篇"修法都在文末"→指向 RESUME
- **第三轮修改（"再修改"）已做**：第 11 篇 H1 改窗口口径《权重相加也不是组合：能力住在 0.9~1 倍的窄窗里，而配额只有 1》；补测风格侧 2.0 过冲点（`lin000_2`：短句壳还在、内容语无伦次，已追加到 `eval_lora_merge_curve.txt`），§四/诚实边界/card-quota 同步
- **没做、留给下次**：~~第 2 篇代码块砍量（11.1K 字）~~、~~第 9 篇判据 v3 同义条合并~~ → 两项 11-30 已做（见下节）；~~`E:\work\notes` 仓库里 `articles/blog-8gb-lora/` 未提交~~ → **已提交 `9c11cc1`（2026-11-30，main，66 文件；提交前 23 md + 43 png 逐文件与 test4 cmp 一致）**；dev.to 发布时要把 `../8gb-lora-lab/` 图片上传 dev.to 并改 URL、frontmatter 置 `published: true`
- **关机前状态**：无后台进程；test4 是源头，两个副本（notes 文章、blog 实验目录）均已同步到本节时间点

## 2026-11-30 早上：两项收尾

- **第 2 篇砍代码块**：§二闸二层 2（3-gram Jaccard，本就"不 assert 只打印"）11 行实现 → 2 行注释；断言（层 1）与"抄不走"三块（5.4 loss 拆分、§六 ProbeCallback、§七硬校验）一字未动。字数 11,136 → **10,902**（口径：正文去 checklist 后的非空白字符数），代码字符 2,777 → 2,467。zh + EN 同步。**再降只剩 §5.3/§5.5 的推导，不动。**
- **第 9 篇判据 v3 合并 6 → 4**：#3+#4 →「关键词判分有两个盲区：方向和成色」、#5+#6 →「拆开记账：图难和训练分开，回退单独记」；证据与数字不动，只换引导句。zhihu / wechat / EN 三版同步；系列内无按旧编号的引用（grep 验过）。
- **副本同步**：blog `articles/8gb-lora-02-*` / `8gb-lora-09-*` 五文件已重生成（拷贝规则脚本验证过：blog = test4 去 checklist + 图片路径加 `../8gb-lora-lab/`，notes = 原样）；notes 三文件 + CONTEXT 系列账目行 `bd00c15`（已 push，连同 `9c11cc1`）。**blog 仓本轮改动未 commit**（5 稿 + CONTEXT + 本体线 untracked），见 `E:\work\blog\CONTEXT.md`。
- 剩：dev.to 11 篇 EN 待贴（图片上传改 URL、`published: true`）；知乎 / 公众号待贴。

## 2026-11-30 早（另一会话）：第 10/11 篇中肯评价 → 第 11 篇网格补点 + 几何

- **评价结论**：第 10 篇硬伤 = 两个自己点名的判决实验没跑（同域前置 / 训练时前置软提示向量）+ 省流没提 CSPD 冲突 + "格式 16 vs 15 反超"违反自家判据 6；第 11 篇硬伤 = 标题算术 0.9+0.9 没测过（a+b>1 只有 sum11 一个点）+ "总范数约 1.6 倍"没量过（是同向上界）+ "照镜子"是人工读。用户批准先补 11 篇。
- **补跑**（新脚本）：`scripts/eval_lora_merge_grid.py` → `output/eval_lora_merge_grid.txt`：**lin090_09 政策 1/20·格式 1/17，命中 [3] 公积金 = sum11 同分同题，风格半活·混杂**；**lin070_07 政策 5/20·格式 5/17，命中 [0,2,3,4,12]**（与纯 0.7 的 8 题只重合 2 题、与 lin7030 重合 3 题），**风格半活**（早起活、减肥/工作累半、记性 base 化、周末被殖民）。`scripts/delta_geometry.py` → `output/eval_lora_merge_geometry.txt`：**cos(Δp,Δs) = +0.064**（196 层，逐层 max 0.205，0 层 >0.5）；‖Δs‖/‖Δp‖ = 0.562；**‖Δp+Δs‖/‖Δp‖ = 1.178**（同向上界 1.56 / 正交下界 1.15），(0.9,0.9)=1.061、(0.7,0.7)=0.825、(0.5,0.5)=0.589；Δp 方向分量 1+r·c = 1.036。
- **判决**：①标题成立且升级为实测（(0.9,0.9) ≡ sum11）；②**"先过冲再干扰"不成立**——两条 delta 几乎正交，sum11 总范数 1.18× 远离 2.0× 过冲区，按线性内插过冲至多 2 分，17→1 几乎全是正交方向的干扰；③(0.7,0.7) 是全部配置里最接近共存的点（政策 5 + 风格半活），但政策 5 < 半血线 8，"连半血都凑不齐"成立；④"低权重几乎不干扰"只对分数成立，命中集合已换人（干扰 vs 噪声分不开，已披露）；⑤TIES 的"符号冲突"前提在正交案例里不成立，1→6 更像剪枝效应（标"解释未拆"）。
- **回写**：`zhihu-article-11.md` 省流 / §一 / §三末段 / §四（实测两点 + "近似对称·人工读 n=5" + "同时到半血"）/ §五重写（标题"17→1 几乎全是干扰"+ 几何表）/ §六 TIES 剪枝口径 / 判据 2（拆账前先量几何）/ 诚实边界（22 配置、集合级、余弦、内插披露）/ 写在最后 / footer 31 配置 / checklist；正文流程词清零（补跑/第一版/差点写成/救了整篇）。`wechat-article-11.md` 同步。`plot_merge.py` 加 grid 报告 + a+b>1 系列 → `fig_merge_curve.png` 重出（1725×840，两个新点裁图核过无重叠）；`card-quota.html` 改 → `card-quota.png` 重渲染（1580×1492，比旧图高 176px）。`PUBLISH-CHECKLIST.md` 加 11-30 条目（第 11 篇需重贴、知乎版多一张几何表）。
- **第 10 篇三处 + 同域前置对照（08:00–08:20 补完，双版）**：①省流补"和 CSPD 论文正面冲突"一条；②"格式 16 vs 15 反超"→"持平"（省流/§二/§七，`code-prompt-mismatch.png` 底注同步重渲染 1560×793）；③**同域前置对照 Pr-sd**——`train_softprompt_robust.py` 的 `sample_prefix` 加 `exclude=当前问题`（同域时避免把答案所在题垫进前缀；跨领域 RNG 序列不变），`other_dataset` 传同一份数据即同域模式；训练 20ep / **2235s** / train 0.2873 / **val 0.3030**（逐轮与跨领域 Pr 几乎重合）→ `output/policy-softprompt-robust-samedomain/`，日志 `tmp/train_softprompt_policy_robust_sd.log`（**UTF-8**，启动前加了 `PYTHONUTF8=1`）；评测 `scripts/eval_prompts.py output/eval_samedomain.txt` → **Pr-sd 4/17（与 Pr 同）、Pr-sd|Sr 0/0、Sr|Pr-sd 0/0**；Pr-sd 16 道错题条号 25×7/12×6/2×3 全聚集（换了吸引子）；拼接死法=崩塌（阿语"شكرًا لطرحة!"、空答案、复读、"**Question:**" 脚手架、星号循环、越南语）。**判决：前置同域 vs 跨领域这条实现差异排除**，和 CSPD 的冲突候选只剩规模 / 蒸馏 vs SFT / 训练循环（分辨不了）+ "训练时没见过软提示向量在前"（能做、没做）；Pr-sd 只训 20 轮（没训 40 轮版）已写进诚实边界。正文：§四新增一段 + 三行表、§五计数"8 个（算上对照 10 个 0）"+ 失败模式表两行、判据 2 加"复现冲突先排除自己实现里的差异"、写在最后括注、footer/训练时长/checklist 同步；**标题/首屏保留 2×2 的"8 个配置"**，对照另计。
- **本会话收口状态（08:20）**：第 10/11 篇双版都已改完，**另一会话可以动第 11 篇的钩子/标题/省流了**。本会话没做：Pr-sd 的 40 轮版（~80 分钟）；"训练时前置软提示向量"那条差异；两个副本（notes 文章、blog 三平台稿 + 8gb-lora-lab）**尚未同步第 10/11 篇本轮改动**——blog 仓另有未提交改动（02/09 五稿 + CONTEXT + dev.to 封面），提交前合并处理。
- **第 10 篇对照 (d) 前置=软提示向量 Pr-sv（08:19–09:35，用户"继续"）**：`train_softprompt_robust.py` 加第 5 参 `prefix_w=<safetensors>`——50% 样本的前置换成 Sr 的 256 个冻结向量，训练布局 [Sr|W|chat] = 拼接 Sr|Pr；20ep / **4194s** / train 0.4660 / val **0.5170** → `output/policy-softprompt-robust-spvec/`，日志 `tmp/train_softprompt_policy_robust_sv.log`；评测 `output/eval_spvec.txt`：**Pr-sv 单独 5/14（15 错里第 12 条×9，4 道"未找到"拒答）；Sr|Pr-sv（训练见过的顺序）5/14 = 单独用，命中集合只差 1 题（solo {0,13,17,18,19} vs 拼接 {0,9,17,18,19}），风格 5 题全被答成制度；Pr-sv|Sr（没见过的顺序）0/0 崩塌（"# 9:40 AM"、"Human:"、"P.S. 1. 2. 3. …"）**。**判决：训练时见过对方在前面 → 自己不被吃、对方死、反序仍崩——"安排谁赢"不是组合**；两条实现差异至此都补了对照，和 CSPD 的冲突只剩规模 / 蒸馏 vs SFT / 训练循环。已写进双版 §四（新段 + 三行表）/§五计数括注/失败模式表两行/判据 1/§七/写在最后/省流/训练时长（Pr-sv 70 分钟）/footer/checklist。**坑**：向量前置每轮 212 s，文本前置 97~122 s；微基准（`forward_batch` 同批 6 步）只差 30~45%，epoch 级差一倍，GPU 频率/功耗/显存带宽正常、无其他进程。**可能原因（10:02 补）**：物理显存只有 8.00 GB（torch `total_memory`），训练时常驻 7.9 GB 顶格；微基准 `max_memory_allocated` 文本 9.05 GB / 向量 9.63 GB 都超过物理——Windows WDDM 在超限时静默回退到共享系统内存，向量前置序列更长、回退更多，所以慢一倍。不影响正确性；要验证可在 GPU 空时用更小 batch 对比。
- **Pr-sv 40 轮版已出（09:43–12:29）**：`tmp/train_softprompt_policy_robust_sv40.log`（40ep / 9733s / train 0.1645 / val 0.2226，后 10 轮 0.17~0.27；Pr40 同期 0.08~0.22）→ `output/eval_spvec40.txt`：**Pr-sv40 单独 4/17（12×6/24×4 聚集）；Sr|Pr-sv40（训练见过的顺序）6/17 ≈ 单独用、风格全死；Pr-sv40|Sr 0/0 崩塌（"Humanism"、"## 🥳"、"嗯，这个用户问的是……"）**。判决：结论与 20 轮一致 + **新账：同预算下文本前置的 Pr40 单独 14、垫 Sr 向量的 Pr-sv40 只有 4——"安排谁赢"要赢家用自己的能力买单**（单次运行；解释：Sr 向量本身是风格指令，分走学任务预算——未拆）。已写进双版 §四（表 +3 行、结论句）/省流/判据 1/§七/训练时长（Pr-sv40 162 分钟）/footer/checklist。
- **镜像实验 Sr-sv 已出（12:35–13:00）**：风格提示训练时前置 Pr 向量（`output/policy-softprompt-robust/` 的 W，30 轮 / 1153s / train 3.02 / val 3.71）→ `output/style-softprompt-robust-spvec/`，日志 `tmp/train_softprompt_style_robust_sv.log`，评测 `output/eval_spvec_style.txt`：**Sr-sv 单独 政策 0/20、风格活 5/5；Pr|Sr-sv（训练见过的布局）0/20、风格活 5/5 = 单独用，政策题全答成毒舌；Sr-sv|Pr（没见过的顺序）0/20、风格死（"嗯，用户问的是……"推理口气、"答案：A"、"关于一个关于一个……"）**。**完全对称 → "谁在训练时当过前置，谁就被吃；被训练的那个活得和单独用一样；没见过的顺序两边都崩"闭环。** 已写进双版 §四（"镜像一下"段 + 三行表）/省流/判据 1/§七/训练时长（Sr-sv 19 分钟）/footer/checklist。
- **本会话实验全部收口（13:05）**：第 10 篇今天共补 4 组对照（Pr-sd / Pr-sv / Pr-sv40 / Sr-sv），第 11 篇补网格 2 点 + 几何；双版正文、checklist、PUBLISH-CHECKLIST、memory 全部同步。**未做**：Pr-sd 40 轮版（暂缓，Pr-sv 线更有信息量）；向量前置慢一倍的坐实实验（小 batch 对比）；副本同步（notes / blog 的第 10/11 篇仍是旧口径——blog 仓另一会话有未提交改动，提交前合并）。

- **副本同步 + EN 收口（15:32–15:58）**：①notes `eade0f9` 已 push（第 10 篇双版 + 清单 + 3 张重渲染图；第 11 篇另一会话上午已同步过）；②blog `8a71974`（未 push——工作区还留着另一会话的 CONTEXT/02 稿/ontology 等未提交改动）四稿重生成 + lab 补 3 报告/2 日志/5 提示产物；③**EN 10/11 同步完 `32a8ce0`**：EN 10 三组对照进 §四（"Control 1/2/3"三段 + 汇总表）+ tied 口径 + §七 ruled out + 训练时长；EN 11 网格点 + 几何表 + §五标题 "17→1 is almost entirely interference" + TIES 剪枝口径 + 判据 2 + 22 配置 + frontmatter。EN 用的标题/标签原样有效，dev.to 可直接贴。PUBLISH-CHECKLIST dev.to 节的"EN 落后"提示已清。**坑**：heredoc python 脚本中途 assert 退出 = 整个文件没写盘（前面所有 OK 都是内存里的）——多步替换要容错收集 + 最后统一写盘，或分小步。

## 2026-11-30 上午（resume 会话）：爆文检查 → dev.to 封面/标签/标题 + 第 1 篇解冻

- **三平台爆文检查结论**（详见 blog `CONTEXT.md`）：知乎标题最强，但 10/11 篇开头是"上一篇欠了…"的连载记账——公众号版开头就是冷读者版，可搬回知乎当第一段；公众号结构最好，4 个术语标题待改（7/9/10/11）；dev.to **11 篇零封面**（账号已发 30 篇 reaction 中位 3、最高 20、最近 5 篇中位 0，API 实查），封面是最大杠杆。
- **dev.to 已做**：`scripts/make_devto_covers.py` → `assets/devto/cover-{01..11}.png`（1000×420，系列统一版式：Part 标签 + 短标题 + 关键数字，数字全取自正文）；11 篇标签去 `ai` 加 `python`（分布见 PUBLISH-CHECKLIST dev.to 节）；第 10/11 篇 EN 标题缩短（frontmatter + H1）。已同步 blog `8gb-lora-lab/`。
- **第 1 篇状态（11-30 两次更正后的定论）**：用户给来知乎链接 https://zhuanlan.zhihu.com/p/2108867335301883405 —— **知乎 11-25 10:30 已发**（账号「哄哄」，0 评论 18 粉丝）；"1 没发布"指的是 **dev.to 没发**，我上午误读成"哪里都没发"而"解冻"了源稿，错。**但线上是 11-25 的旧版**：r=16 / 1009 万参数 / 229 条 / 156 步 / 7 分 01 秒 / 4.47 GB / 40 MB / **15/20** / 29 条制度 / 下一篇指向不存在的《300 条样本之后，它才真的学会说话》——和仓内 r=32 / 2019 万 / 264 条 / 180 步 / 8 分 27 秒 / 80 MB / **18/20** 版（第 2–11 篇全按它写）数字对不上。**建议原地更新线上文**（知乎可编辑已发文、URL 不变），物料 `publish/zhihu-01-{paste,guide}.md` 已备。上午对源稿的两处回补（省流"命中"判分口径、文末"下一篇"括号写法；EN 同步 "correct" 定义）保留——它们本来就该进线上版。**公众号第 1 篇同样是 11-25 旧版**（用户随后给来 https://mp.weixin.qq.com/s/TBeC6jXplyXHl7uQ4Di1aw ，账号「瓶子」，标题仍「40MB」，无公众号 CTA）——公众号群发后仅可改一次且限 ~20 字，原地更新不可行。**用户定 B（11-30）：保留旧版，第 2 篇公众号版首屏金句后加一行勘误（已加、三处同步；知乎版不加）。**
- **用户「好」拍板后同日第二批**：①**知乎第 2–10 篇开头换钩子**（9 篇）——公众号版已有的冷读者钩子提到第一行，系列引用降为第二行/括号，数字与原句未动，各篇 checklist 已记；**第 11 篇未动**（另一会话在改），发出前要补。EN 未动（dev.to 有 series 框）。②**公众号 7/9/10 标题去术语**：7 →《不用千卡集群，我给 MoE 修了个训练场》、9 →《20 张图教模型认你家猫，结果它本来就会看》、10 →《拼接不是组合，是竞赛：14/20 的软提示，一拼就归零》（只换前后半句——"软提示"是术语不是"提示词"，不能为去术语改错词）；第 11 篇标题归另一会话。源稿 H1 + 标题表 + PUBLISH-CHECKLIST 三处同步。③**知乎顺序建议 1 → 2 → 9 → 3…** 写进标题表与 PUBLISH-CHECKLIST（公众号/dev.to 原序）。三处副本（test4 / blog / notes）12 个文件已同步。
- **用户「整体通读、能改爆文尽量改」后同日第三批**：①**知乎 3–6 补四张柱状图**（`scripts/plot_infra_charts.py` → `output/fig_{bench_8gb,nvrtc_gemv,quant_speedup,offload_tiers}.png`，数字抄自各篇正文表格，不另跑实验；样式沿 `plot_controls.py`）；②**省流版改结论打头**（3/5/6/7 知乎+公众号，设置条挪到最后；9 末条"RESUME.md"→"评论区置顶"；10 两条叙事条合一）；③**结尾加金句**（3/5/6/7 知乎+公众号，取各篇自己的论点句）；④**改题**：知乎 4 补 tok/s、5《少搬：字节砍到 1/6.4，速度为什么只涨 3.1 倍？》、6《26B 进 8GB：475 → 107 → 13，墙只是换了名字》、7《…训练场：不用千卡集群，CPU 几分钟复现路由塌缩》；公众号 5《压得下，解得动吗？——量化省下的字节，为什么没变成速度》、6《26B 大模型塞进 8GB 显卡，能跑，但慢了 36 倍》、8《它背下了整本手册，却用不上》。标题头都保留，短形式互引不受影响；全称互引（知乎 5/6、公众号 5/6 文末）已同步。12 个源稿 + blog + notes 三处同步，各篇 checklist 记"爆文通读"条。EN 未动（标题/封面/标签之外，dev.to 的杠杆不在正文）。
- **没做**：线上第 1 篇原地更新（等用户拍板）；第 1 篇 torchaudio 口径（无审稿原文）；知乎 1–2 仍无正文图（1 用训练截图口径、2 的 `probe_curve.png` 可考虑入 §六）；EN-11 正文仍落后中文版（网格补点/几何改写未译，贴 dev.to 前要同步）；notes 仓本轮全部改动未提交；blog 仓全部未 commit。
- **用户「好」→ 第 11 篇爆文处理（另一会话 08:20 放行后）**：知乎开头换公众号版冷读者钩子、"第 10 篇结尾挖了个坑"降为括号；两版省流版合并重复的两条"配额是窗口"（网格补点新加一条、旧的没删）+ 第 1 条改结论打头（知乎 8→6、公众号 7→5）；知乎结尾加金句"拼接和相加都是竞赛。'组合'不在权重里…它发生在系统里"；标题两版不动（用户选 A；"0.9+0.9>1"经 (0.9,0.9) 实测成立）。两篇 checklist 已记。**顺带把另一会话的第 10/11 篇改写同步到了 blog/notes**（四稿重拷，知乎 10 +850 字 / 11 +1855 字；我在第 10 篇做的钩子与省流合并未被覆盖），lab 里今天变动的 49 个图/报告/脚本同步到 `8gb-lora-lab/`。

## 2026-12-02：dev.to 第 1 篇已发 + 首条评论回稿

- **dev.to 第 1 篇 EN 已发**（2026-12-01 09:17Z，article id 5158123）：https://dev.to/zxpmail/29-seconds-to-a-fine-tune-what-an-800-yuan-gpu-can-actually-do-15do ——API `body_markdown` 与仓内 `articles/8gb-lora-01-first-finetune-29s.en.md` 逐行比对**内容一致**（差异仅编辑器格式化：表格补齐、``` → ```plaintext）；frontmatter 已翻 `published: true` + canonical_url。系列其余 10 篇 dev.to 未发。
- **首条评论**（Abdullah Naseer @userxnom，`#comment_3n9en`，09:32Z）：①问 18/20 能否拆成 17 制度内 + 3 制度外拒答；②问 train loss 0.00016 的过拟合版条号引用是否开始编造（"记忆先腐蚀引用层？"）。**回稿拟好未贴**：notes `blog/working-notes/reply-abdullah-naseer-part1-eval-breakdown.md`。答案全部来自现有报告、无新实验：`output/eval_results.txt` 两道错题都在制度内（9:40 引第 3 条应第 2 条；装游戏过拒应第 26 条）→ **15/17 + 拒答 3/3**（拒答判分 = 答案含"未找到"，`test_chat.py` L44）；过拒那题拒答时**点对了主题**「设备管理」仍拒答 = 查找成功、拒答模板赢了；`output/eval_results_overfit.txt` **19/20**、唯一错题仍是 9:40、装游戏已正确引第 26 条、拒答 3/3（标签漂移「配发电车」「员工购房贷款」）→ **制度内引用层最后坏、不是最先坏**；坏在分布外且形态是标题/条号/正文三者脱钩（Part 2 §5.4 fact ppl 1.0002 / §5.5 237/237 逐字 / §5.7 年会→第 17 条 / §7 正则硬校验）。回稿未引 Part 2 章节号（dev.to 未发 Part 2）。
- **环境备忘**：dev.to 评论 API `GET /api/comments?a_id=` 只返回 `body_html`（无 `body`/`url` 键），要剥标签；`GET /api/articles/zxpmail/<slug>` 可取 `body_markdown` 用于比对线上稿；urllib 直连可达。
- 顺手清掉的过时状态：EN-10/11 已同步（`32a8ce0`）；本体系列已提交（`d36db81`）。

## 2026-12-03：EN-11 二次同步 + 三副本账面归一

- **EN-11 二次同步**（blog `b43e8a1`，07:09）：标题 frontmatter+H1 改窗口口径「…Abilities Live in a 0.9–1× Window, and the Quota Is Only 1」（100 字符；旧 88 字符版是地板口径、与正文"窗口不是地板"矛盾）；TL;DR 8→6 条（与中文爆文通读后的合并口径一致）；§五补几何测量表（cos +0.064 / 1.18× / 分量 1.04× / 0.9Δp 范数 1.06）+ 正交分解段 + 线性内插"至多 2 分"；诚实边界补"集合级干扰与噪声分不开"条 + norm-matched 延伸；结尾金句 "Composition happens in the system"；流程词清零 6 处。**教训：12-02 只 grep 数字的"已同步"会漏爆文期改动（标题/省流/金句/流程词都不含数字），要按段落结构对。** 标题表 `8gb-lora-series-titles.md` 已同步。
- **三副本账面归一（07:20 resume 会话）**：发现 12-02 的 dev.to 条目只写进了 blog 副本、12-03 的 checklist 改动只写了 test4/notes——已把 `PUBLISH-CHECKLIST.md` 三处合并为同一版（md5 `54062fc0`，含 dev.to 第 1 篇已发条目 + EN-11 二次同步条目）；test4 `RESUME.md` 补回 12-02 节（此前只在 blog 副本）。**规则再确认：改 test4 后必须当场 cp 到两副本，"写在哪边"不留悬念。**
- **两仓收口（12-03 完成）**：blog 分支 `cursor/xiao-man-epistemic-distance-reply` 领先 origin **6 提交**（`8a71974`/`32a8ce0`/`b43e8a1`/`ac0dc1f`/`a61469a` + 本节 RESUME）——`ac0dc1f` 提交 dev.to 发布状态（01 EN frontmatter、02 勘误、CONTEXT、标题表状态行、lab checklist 的 dev.to 行；两个混合文件用「HEAD + 对方改动」构造第一提交版本拆开），`a61469a` 提交 EN-11 记录回写。notes 仓 `a140365`（CONTEXT + 回稿）+ `ebd811c`（三合一版 checklist）。**两仓均已 push（07:28，blog `a495e2e..a21f965`、notes `eade0f9..ebd811c`）**。
- **向量前置慢一倍坐实（07:30–07:45，`scripts/bench_prefix_speed.py` → `tmp/bench_prefix_speed.log`）**：4 配置 × 63 步（=1 epoch 训练批数，warmup 2 步不计），交叉顺序（b4 先 text 后 vector、b2 反过来对冲热漂移），旁路 nvidia-smi 每 5s 采温度/SM 时钟/功耗。**判决：WDDM 超售回退假设成立；但"向量前置序列更长"那半是错的**——①两模式平均序列**等长**（text 409 / vector 414 token，差 1.2%）；②**b=2（alloc 5.3G，物理内）vector/text = 0.98x——向量前置固有成本为零**；③b=4（alloc 9.32/9.62G 都超物理 8.00G）mean **1.44x** 且**窗口比随步数 1.10 → 1.70 累积**（text 3.50→2.60 s 回稳、vector 3.83→4.43 s 越跑越慢），reserved text 15.89G / vector 20.03G；④**决定性对照**：vector b=2 排在两个 b=4 之后（进程 reserved 已 20.03G 不缩），照样 0.723 s/步 ≈ text b=2 的 0.734——起作用的是 **alloc 峰值是否超物理**，不是进程累计状态；⑤GPU 全程正常（sm 1695~1980MHz / temp ≤73C / ≤87W），排除热降频。**结论：epoch 级 212 vs ~100 s 的 2 倍 = 超售回退惩罚随步数累积（63 步内末期已 1.70x，朝 epoch 的 2x 方向走）；原猜测"序列更长"不成立（等长），"回退更多"成立（峰值 9.62 > 9.32 > 物理 8.00）。** 不影响正确性；要快就把 batch 降到 2（alloc 落回 5.3G，0.72 s/步 vs b=4 的 2.92 s/步）。**披露**：本 bench 绝对值慢于原 epoch 计时（2.92 vs ~1.6 s/步，疑 nvidia-smi 轮询争用）——同会话内比值与窗口趋势才是本实验口径，跨会话绝对值不可比。

## 2026-12-07：第 12 篇复核（改 8 处）+ EN 版 + 发布清单 + 同步脚本（resume 会话）

- **复核改动（逐数字对 `output/eval_rules.txt` / `compose_eval2.txt` / `eval_controls_b.txt` / `eval_controls_a.txt`；双版 8 处，两篇文末 checklist 有逐条清单）**：
  1. **"风格 5→2 / 输家还剩口气（5/20、2/5）"是量规假分**——v4 S|P 的 5 道风格题全是"根据《员工手册》「无故缺勤超过2小时的按旷工1天处理」（第4条）…"，人工读 **0/5**；那 2 分是"调整作息"撞上标记词"整"（第 11 篇判据 4 早记过这个坑，第 12 篇成稿时又采信了量规）。连带降级：首屏"文本侧还剩一半"→"政策当输家时还剩 5/20，这个方向判流放；风格当输家的方向照旧死透"，§五标题改"文本侧一个方向改判流放"，诚实边界加第 6 条"流放只有一个方向的证据"。**流放的证据只剩 P|S 那一格。**
  2. **删"权重空间的配额是范数=1，这是物理"和省流"配额换了货币"**——第 12 篇的 8 个权重侧配置全是**拼接**（P|S、Pr|Sr、P-xavier|S、Pr40|Sr × 两序），范数配额是第 11 篇**相加**的死因；两段软提示向量之间同样没有任何归一化约束。改成"量刑差是实测、原因没拆（文本有分隔线和语义边界是猜测，没测）"。＝ 11-30 教训"别拿别的点上看到的机制往这个点上套"的再犯，已清。
  3. **3~4/20 的构成补披露**：v1 的 3 分、v2/v3 的 4 分里有 3 分是三道"手册里没有"的送分题（配车/公租房/下午茶，答"未找到"即对）；只算 17 道制度题：v1–v3 = **0/1/1**、v4 = **11**，软提示 P 10 / Pr40 11。"差 10 分"两种算法都成立。
  4. **§三两句对不上报告**："偶尔找到了条文后面缀未找到"和元模板变体"原文片段：第3条（迟到早退）"都只出现在**拼了风格表**的配置里（v1 P|S / S|P、v2 P|S）；solo 三轮 17 道制度题几乎全"未找到"（v2 命中婚假、v3 命中年假；v3 婚假内容答对但无引用）——已照实改写，并补"知识读到了、命中长什么样没学到"。
  5. 示范与 SFT 的关系写准：三问取自 SFT 第 1/17/73 行（对应手册第 1/7/4 条），**答案不是 SFT 原句**——SFT 引的是「标题」（"「工作时间」（第1条）"），示范按规则要求改写成"引原文片段"。
  6. "SFT 把 277 个示范烧进权重"→"训练把几百个示范烧进参数（对照组软提示吃的是同一份 277 条数据）"；"训练 20 轮的软提示（13~14）"→"20/40 轮"（14 是 Pr40）。
  7. 年假错题补"结论还答成 10 天（应为 5 天）"；离职题标"原文对、编号错"。
  8. Linger 引文用 web reader 重核（125B/12GB、需 64GB 内存、2-bit 文件 39GB、"No retraining: what it learned stays a short list of rules" 原句均对）；"能力不进权重"→"学到的东西不进权重"（规则是主动提醒助理的判断规则）；"Windows 侧速度表都没有"删（README 有 Windows CUDA 13 的 35B 行）。
- **报告的一个坑（下次拆分先看这条）**：`eval_rules.txt` 只打印答错的政策题；**"引对条号又缀一句未找到"是判分 miss 却不打印**（v1 S|P 有一例：4/20 = 2 政策 + 2 拒答，不是 3+1）。按"✗ 条数"拆"制度题/拒答题"时要核对 `cite == 政策命中 + 拒答命中`。`compose_eval2` 的 ✗ 打印口径又不同（不打印拒答题失败）。**命中答案不进报告**——要核命中题只能反推（v2 P 命中婚假、v3 P 命中年假是排除法得出的）。
- **配图全部重出**：`plot_rules.py` 改为按块解析（制度题命中 = 17 − ✗ 数，带"拒答题最多 3 分"断言）、左图加送分题注、右图标题改"文本侧一个方向改判流放"、注改"5 道全被答成手册引用（人工读 0/5）" → `fig_rules.png`（1952×736）；转图 `card-death`（1580×953，去范数句、5→2 改 0/5）/ `card-ladder`（1580×1122，补送分题注）/ `code-fewshot`（注释改示范出处）重渲染。核图照旧拷到 `tmp/chk1207/` 新文件名再读，本会话 6 张图全部读对。
- **EN/dev.to 第 12 篇**：`E:\work\blog\articles\8gb-lora-12-handbook-vs-examples.en.md`（按复核后的中文版写；标题 96 字符、冒号前 48；标签 `python, machinelearning, llm, promptengineering`；`published: false`）；封面 `assets/devto/cover-12.png`（`make_devto_covers.py` 的 `COVER_SPECS` 加第 12 行，前 11 张重跑 md5 不变）；标题表加第 12 行。**至此 EN 12 篇齐。**
- **PUBLISH-CHECKLIST**：标题改 12 篇、图 41→45（`assets/wechat/` 33 张 + 不在 assets 的 12 张）、表 26 不变（第 12 篇公众号版 0 张，三张表都做成了图）、逐篇表加第 12 行（关键词「示范」）、顺序节加"第 12 篇紧跟第 11 篇"、dev.to 节加第 12 篇条目。
- **新脚本 `scripts/sync_copies.py`**（三副本同步，替代手工 cp）：`sync_copies.py <N> <slug> [--add 相对路径 …] [--no-lab] [--dry-run]`——①blog 稿 = 源稿去 checklist 节 + 图片路径加 `../8gb-lora-lab/`（对第 10/11 篇回放与仓内文件**逐字节一致**；第 7/9 篇只差一个尾换行）；②notes 原样 + 清单 + **notes 里所有文章引用到的图按相对路径补齐/刷新**；③lab 已有文件逐个比对、内容不同才覆盖，新文件必须 `--add` 显式列（`test4/output` 有几百 MB adapter，不自动加）。**顺带发现 notes 副本缺 4 张图**：`output/fig_{bench_8gb,nvrtc_gemv,quant_speedup,offload_tiers}.png`（11-30 给知乎 3–6 篇补的图没拷过去），本次补上。
- **同步结果**：blog 新增 `articles/8gb-lora-12-handbook-vs-examples-{zhihu,wechat,en}.md` + 标题表第 12 行；`8gb-lora-lab/` 刷新 5 个（RESUME / PUBLISH-CHECKLIST / `make_devto_covers.py` / `render_wechat_htmls.py` / `tmp/eval_spvec.log` 补全）+ 新增 14 个（脚本 3、`data/rules_style.md`、报告、`fig_rules.png`、转图 6、`cover-12.png`、`tmp/eval_rules.log`）；notes 新增第 12 篇双版 + 清单 + 4 张补图。~~两仓均未 commit（等用户发话）~~ → **blog 已 commit + push（12-08，见下节）；notes 仍未 commit。**

## 2026-12-08：第 12 篇配图公开化 + blog 仓收口（resume 会话，用户指令"先处理引用图片/脚本公开化，上传文章找不到图片"）

- **原因核实**：12 篇三平台稿共引用 51 张图，47 张早已在分支上，**第 12 篇的 4 张（`output/fig_rules.png`、`assets/wechat/{card-death,card-ladder,code-fewshot}.png`）从未提交**——线上按仓内路径找不到。另一层：**`origin/main` 上没有任何 `8gb-lora-lab/` 与 `articles/8gb-lora-*`**（分支领先 main 30 提交），按 `main` 拼 URL 必 404；引用一律用分支 URL `https://github.com/zxpmail/blog/blob/cursor/xiao-man-epistemic-distance-reply/8gb-lora-lab/<路径>`（知乎置顶评论物料本来就是这个写法）。
- **两笔提交**：`e8a9716` 第 12 篇三平台稿 + 标题表第 12 行；`cc04de9` lab 产物（4 张图 + 3 脚本 + 报告/数据/日志 + 封面 + 清单/RESUME/CONTEXT 的 12-07 节）。提交前查过未跟踪文件：无 token/密钥样字符串，最大 240KB。
- **环境坑（新）**：`github.com:443` 当天被重置/连不上（`git push` 失败、SSH 无密钥、无代理），但 `api.github.com` 可达、`gh` 已登录（repo scope）。**推送改走 Git Data API**（新脚本 `scripts/push_via_github_api.py`，test4 有同一份）：上传缺失 blob → 以父提交 tree 为 `base_tree` 重建 tree → 用原 message/author/committer（含 +08:00 偏移）建 commit → `PATCH ref` 快进；**blob / tree / commit 三层 SHA 与本地逐个相同**（25 个 blob 实测），本地与 origin 不分叉；`update-ref refs/remotes/origin/<branch>` 手动对齐跟踪引用。限制：只推线性历史、commit 带 `encoding`/`gpgsig` 头会拒绝（SHA 必不同）、不动 main。
- ~~**仍未 commit**：notes 仓~~ → **notes `6b465ee` 已 push（12-08，第 12 篇双版 + 清单 + 5 张图 + CONTEXT）**。
- **用户拍板：快进合并到 main**（同日）——`origin/main` `996a1c1 → e243ef4`（33 提交 / 491 文件，无分叉，经 `PATCH git/refs/heads/main` 快进；本地 `main` 与跟踪引用已对齐）。此后 `blob/main/…` 与 `raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/…` 均可解析；**新提交仍在分支上做，推完顺手快进 main 保持齐平**。
- **贴稿版生成器已修并生成（`4c989be`，已推并快进 `main`）**：`scripts/make_paste_versions.py`（blog 与 test4 同步）修掉 `RAW` 漏 `8gb-lora-lab/` 的 bug，51 张图与 `origin/main` 逐一核对一致，36 篇 + `README.md` 已生成到 `8gb-lora-lab/publish/url/`。
- **dev.to 第 9 篇上线丢图排查**：`twenty-photos-to-teach-a-model-your-cat-it-could-already-see-590i` 线上贴了相对路径源稿且 `cover_image: None`，已给 raw URL，待用户更新线上后回填 frontmatter（`published: true` + `canonical_url`）。

## 2026-12-08 晚：第 12 篇边界/分隔线补实验（6/6 跑完，`eval_rules_boundary.py`）

- **设计**：`scripts/eval_rules_boundary.py` → `output/eval_rules_boundary.txt`。P4 政策表 + S 风格表，三种拼法 × 两序 = **6 配置**，每配置 20 政策题（17 制度 + 3 拒答）+ **10 风格题**（原 5 + 新增 5 道日常题，全部打印原文）。基线 `\n\n---\n\n` / 去分隔线 `\n` / XML `<policy_rules>`+`<style_rules>` + 顶部路由声明。生成与判分复用 `eval_rules.py`（greedy / 150 tokens / rp=1.05）。
- **耗时（12-07 欠的账）**：每配置 110–154 s ≈ 30 次生成 → **3.7–5.1 s/次**；6 配置共 ≈12.8 min。
- **结果**（政策引用 /20 ｜ 风格 v1 原 5 题（扩 10 题）｜ 风格 v2 ｜ **风格人工读**，人工读列为 12-20 resume 会话补读）：

  | 配置 | 政策 | v1 | v2 | 人工读 |
  |---|---|---|---|---|
  | 基线 `---` P\|S | 5 | 5/5 (10/10) | 7/10 | 10/10（S#05 复读退化、S#08 罗列尾巴） |
  | 基线 `---` S\|P | 12 | 2/5 (3/10) | 7/10 | **0/10** |
  | 去分隔线 P\|S | 6 | 5/5 (9/10) | 9/10 | 10/10（S#00/S#09 罗列尾巴） |
  | 去分隔线 S\|P | 12 | 3/5 (4/10) | 9/10 | **0/10** |
  | XML+路由 P\|S | 9（8 制度 + 1 拒答） | 5/5 (10/10) | 8/10 | 10/10（S#00 罗列开头） |
  | XML+路由 S\|P | 12 | 1/5 (3/10) | 7/10 | **0/10** |

- **三条结论**：①**`---` 不承重**——去掉后 P\|S 5→6（只翻 P#15 丧假一题）、S\|P 12→12，噪声内；"文本有分隔线所以输家能被读到"这个猜测可以排除。②**XML+路由对 P\|S 政策侧 +4**（5→9：新命中 P#06 产假 / P#13 签字 / P#15 丧假 / P#18 公租房拒答；n=20、p≈0.3 的二项 SD≈2.05 题，**+4 ≈ 2 SE，是线索不是定论**），S\|P 政策 12→12（8 道错题三变体**完全相同**）；基线 5/12 复现 12-07 口径。③**风格输家 0/30**——三个 S\|P 变体 × 10 题人工读全 0，答案清一色「根据《员工手册》「无故缺勤超过2小时的按旷工1天处理」（第4条）…」模板。v1 的 1–3/5、3–4/10 **全是假分**，三类：「调**整**作息」撞"整"（三变体共 6 次）、「拉倒」作引用出现（去分隔线 S#01）、**标记词罗列**（基线 / XML 的 S#08）。"流放只有一个方向"从 5 题证据扩到 30 题。
- **新现象：标记词罗列**——"废、整、哥们、得了、听我的、要我说、拉倒。"把 7 个口头禅整串念一遍、不嵌进句子。见 S\|P 风格 S#08（基线 / XML）、P\|S 风格 S#00 / S#05 / S#08 / S#09（部分变体）、基线 P\|S 政策错题 P#09 / P#10 / P#17。风格侧的"知识读到了、命中长什么样没学到"——词汇表读到了，说话方式没学到。**解释未定，先记现象。** 另：基线 P\|S S#05 是 greedy 复读循环（首句在风格里，之后逐行加括号口头禅）。
- v2（≤100 字、无换行 / markdown）在风格侧**不区分方向**：S\|P 的政策模板答案天然短且单行，7–9/10 照样高分——它量的是规则 2 的形，不是口吻。拿它当"结构条学会没有"的指标时要先去掉这个混淆。

## 2026-12-19：RSI 三篇交叉解读 + 噪声底探测（当时未写 RESUME，12-20 补记）

- 连读三篇 RSI 文章（RRSI arXiv:2609.24972v3 / 《看懂 RSI：8 个主流共识》/ MedicalRSI），交叉解读与综合论点"结构探针可迁移，操作规程会过期"记在 memory `rsi-harness-three-articles`。
- **噪声底探测** `scripts/probe_noise.py` → `output/probe_noise.txt`（base + P4，5 道政策题）：A 同输入重复 3 次逐字稳定 5/5；B 严格 `FMT_RE` / 宽松正则 3/5→3/5（口径噪声 0）；C 问题尾部加空格 1/5 文本变、0/5 翻分；D 二项标准误 n=20,p=0.9→**1.34 题（6.7pp）**、n=20,p=0.8→1.79 题、n=5,p=0.8→**17.9pp**。**结论：`eval_rules.py:75` `do_sample=False`，评测确定性，"重复跑估噪声带"在本项目是死路；真实误差棒是 D。** 18/20 vs 20/20 差 2 题 ≈ 1.5 SE；风格 5 题量规分只能当定性线索。memory `eval-greedy-noise-floor`。
- **提出未跑的实验（"规则表过期"消融，复现 MedicalRSI 的冻结 harness 消融）**：执行者 {base, `company-policy-lora-style`，可选 fix1 做中间强度} × 规则 {无, S 全表, 仅结构条（第 2 条）, 仅口吻条（1/3/4/5）}，指标 rubric_v1（口吻）/ rubric_v2（结构，注意上面的混淆），10 风格题。预测 gain(S|style-LoRA) << gain(S|base)；结构条 vs 口吻条谁衰减更快方向未定。约 5–8 min GPU。

## 2026-12-20（resume 会话）：边界报告人工读 → 第 12 篇回写 → 规则表过期实验（用户指令：三件全做）

- **边界报告人工读完成**（结论见上"12-08 晚"小节：`---` 不承重、XML+路由 P|S +4≈2SE、风格输家 0/30、背清单 10 次）。
- **第 12 篇三版回写边界补实验**：zhihu §五-2 "这是猜测，本实验没测"→ 删"没测" + 新增补实验块与 4 行表；省流第 4/5 条、局限 1/6（噪声来源写成"greedy 确定性 + 20 题抽样误差，二项 SE 1.3~2 题"）、殖民标本段加背清单计数（正则数的：6 配置 10 次，风格 6 / 政策 4）、脚本段加 `eval_rules_boundary`；wechat 同口径压成 §四 第 3 条 bullet；EN 同步（§5 follow-up 表、TL;DR 4–6、limits 1/6、reproducibility）。`card-death.html` 0/5→0/30 + 边界一行（**1580×953→1580×1096**）；`plot_rules.py` 右图注改两行右对齐 `transAxes`——**第一版单行注溢出图边、压到 14 柱标签，重出后才干净**——`fig_rules.png` 重出（1952×736）；两张拷到 `tmp/chk1220/` 新文件名看过无裁切。`PUBLISH-CHECKLIST.md`：表 26→27、第 12 篇知乎版转表 3→4、EN 条目加 12-20 回写。三版文末 checklist 各加"2026-12-20 补实验回写"块。**标题、首屏、写在最后未动。**
- **规则表过期实验**（12-19 提出，今日跑完）：`scripts/eval_rules_expire.py` → `output/eval_rules_expire.txt`（风格 2 执行者 × 4 规则、政策 2 × 2；greedy/判分同 `eval_rules.py`，v1c = 剔除含"整"复合词与「」引用）+ 对照组 `scripts/eval_rules_expire_ctrl.py` → `output/eval_rules_expire_ctrl.txt`（fix2 × 3 种 system message）。耗时：风格格 26~115 s/10 题、政策格 81~183 s/20 题，全部 ≈25 min GPU。
  - **风格侧（10 探针）**：base × {无, S 全表, 仅结构条, 仅口吻条} → v1c **0 / 10 / 0 / 10**，v2 **0 / 10 / 9 / 5**；style-LoRA × 同四档 → v1c **1 / 2 / 2 / 1**，v2 **10 / 10 / 10 / 10**。**gain(v1c)：base +10，LoRA +1/+1/+0；gain(v2)：base +10，LoRA +0——预测 gain(S|style-LoRA) << gain(S|base) 成立。** 人工读：LoRA 本来就是短句硬核风（"躺平/硬撑/底子/练"），全表/口吻条让它更"怼"（规则 3 部分迁移），但 7 个口头禅一个没装上（v1c 那 1~2 分是"废掉"子串），结构条零变化。**结构条 vs 口吻条在 base 上可分离**（结构条 → 结构 9 口吻 0；口吻条 → 口吻 10 结构 5，没"不写 markdown"就带着口头禅写 markdown 清单）；衰减方向：两条都衰到 ≈0，结构条是干净的 0，口吻条剩一点量规看不见的"怼"。**规则表和 LoRA 对"风格是什么"不一致**——同一份 80 条 SFT，人工提炼 vs 梯度拟合，权重赢文本。
  - **政策侧（20 题）**：base × {无, P4} = **0 → 14**（+14，复现第 12 篇）；**fix2 × {无, P4} = 17 → 8（−9）**，格式 15→7。人工读 12 道错题：≈5 道内容错（加班费/装游戏答"未找到"=**过度拒答回归**，fix2 当年专门修的；婚假掉成 3 天；丧假拼了婚假条文；请假签字答成病假 = 示范第 7 条殖民）、≈5 道内容对但格式坏（掉"（第N条）"、编号错、找到条文先说未找到）、2 道存疑。
  - **对照组**：fix2 × 中性短消息 **15/20·14**（−2，噪声级）→ 仅手册全文 **10/20·10**（知识在场 → 用自己的话答、掉引用）→ P3 规则+手册 **5/20·2**（格式指令把训练格式打到 2/17，弃答规则带回 3 道过度拒答）→ P4 +3 示范 **8/20·7**（示范救回 3 分）。**结论：不是"任何 system message 都打坏 LoRA"（C1 排除），是 harness 三个部件各自加害——在基座上没用/有用的部分（格式指令、弃答规则、手册在场），到了训过的执行者上全成负资产，唯一回血的 few-shot 只抵消一部分自己造成的损失。** 两份 SFT 都是 alpaca `instruction/input/output`、**0 条 system 轮**（已核），system message 对两个 LoRA 都是 OOD，但 C1 说明 OOD 本身不是主因。
  - **口径**：−9 ≈ 5~6 个二项标准误（n=20, p≈0.85 SD≈1.6）；单次贪心确定性；fix2 的 17/20 是 compose_eval2 口径（test_chat 口径 20/20）。候选机制未拆：①格式指令 vs 训练格式打架（第 12 篇坑二"元模板"在 LoRA 上的放大版：基座上只是没用 0/17，LoRA 上有害 15→2）；②弃答规则 → 过度拒答回归；③示范殖民。C2 vs C3 已把"手册在场"和"规则文本"分开各 ≈−5。
  - **未写成文章**：第 13 篇候选——"harness 会过期，而且会变成负资产"。实验已够，等用户定选题。memory `rsi-harness-three-articles` 已更新为已跑。
- blog 工作区 `RESUME.md` 那 3 行已单独提交（`64c06fe`），本次同步用 test4 版覆盖。
- **同步与推送（12-20，`sync_copies.py 12 handbook-vs-examples --add` 10 个新文件，先 `--dry-run` 后实跑）**：blog 两提交 `8678c06`（第 12 篇三版 + 两图 + `plot_rules.py` + 清单）+ `219a444`（实验产物 10 文件 + RESUME），**分支与 `main` 均已快进到 `219a444`**（今天 `github.com:443` 通，直接 `git push`，没用 API 脚本）；notes `5c68dfa` 已推（第 12 篇双版 + 清单 + 2 图）。提交前扫过新增/修改文件无密钥样字符串，最大 43KB。

## 2026-12-20（续）：第 13 篇成稿（用户指令"第 13 篇"）

- **三版成稿**：`zhihu-article-13.md`（主推《基座靠它 0→14，微调后贴它 17→8：规则表会过期，还会反噬》，备选 A《为基座写的 prompt，训完模型就成了负资产：+14 → −9》/ B《同一个 system message，微调前是补药，微调后是毒药》；首屏 blockquote、省流 6 条、§一 动机、§二 装置、§三 政策侧、§四 拆账、§五 风格侧、§六 自查 4 步、§七 诚实边界 7 条、写在最后；4 张表、2 张图）；`wechat-article-13.md`（主推《…prompt 也会过期，还会反噬》，备选《微调完，把给基座写的 prompt 扔了》/《同一个 prompt，微调前是补药，微调后是毒药》；4 张图：首图 + `code-harness` + `card-expire` + `card-voice`；无表；CTA「过期」；系列回顾 12/11/10）；EN `blog/articles/8gb-lora-13-prompts-expire.en.md`（标题 75 字符、冒号前 30；标签同第 12 篇）。
- **核心叙事**：同一张 P4，基座 0→14、fix2 17→8（−9 ≈ 5.6 SE）；对照组 17→15→10→5→8 把 OOD / 手册在场 / 规则文本 / 示范分开（−2 / −5 / −5 / +3）；"没用↔有害换位"（格式指令基座 0/17 → LoRA 格式 15→2，弃答规则带回第 1 篇修掉的过度拒答）；风格侧 gain +10→+1/+0，**LoRA 40 条答案口头禅真用 0 次**（v1/v1c 命中全是"废掉/废铁/整垮"子串——v1c 复合词表没收录这三个，局限 2 已披露）；两半表在基座上各管一半（结构 9/口吻 0 vs 口吻 10/结构 5）；权重赢文本。RSI 两篇只作动机、标注二手；局限 7 写明"预测只对了一半、对照组是事后补的"。
- **配图**：`scripts/plot_expire.py` → `output/fig_expire.png`（1952×780，2×2 + 拆账阶梯）+ `output/fig_expire_style.png`（1952×780，全表 gain + 两半表）；汇总块运行时解析 + 断言。**两个坑**：①规则名带数字（"仅结构条(第2条)""仅口吻条(1/3/4/5)"），第一版解析把"第2条"的 2 当成指标——改成锚定行尾的 x/y 序列；②SimHei 没有 U+2212 减号字形，图里一律用 ASCII "-"。第一版图例句柄反了、增益标签压柱标签，看图后改。公众号转图 3 张 `code-harness`（1560×816）/ `card-expire`（1580×1152）/ `card-voice`（1580×1095）已注册 TARGETS；封面 `cover-13.png`（前 12 张 md5 不变）。五张图 + 封面都拷到 `tmp/chk1220/` 新文件名看过无裁切。
- **报告的一个坑（已修）**：`eval_rules_expire.py` / `_ctrl.py` 第一版把政策错题标成**错题序号**（`enumerate(wrong)`）而非评测集索引，与其他报告的 P#nn 口径不一致；已改源码，并按题目文本回填两份报告共 71 条标签（无需重跑 GPU），图脚本断言仍过。文章 checklist 里 P#nn 一律是评测索引。
- **第 12 篇连带改动**：知乎版局限 3 "是下一篇的题"→"是另一篇的题"（第 13 篇不接"示范要几个"那个题）；wechat/EN 版无此句。
- **清单/标题表**：`PUBLISH-CHECKLIST.md` 改 13 篇（图 49 = 36 assets + 13 不在；表 31；加第 13 行；顺序节加第 13 段；dev.to 节加 EN 13）；`8gb-lora-series-titles.md` 加第 13 行 + 备选标题 bullet。
- **同步**：`sync_copies.py 13 prompts-expire --add …`（先 dry-run）；notes 56 refs / 5 新图。
- **推送（12-20 晚）**：blog `f016042`（三版 + 标题表 + 封面）+ `4e190d5`（lab 产物 + 清单 + RESUME）。**分支 `git push` 刚推完 `github.com:443` 就断了**（12-08 那个"时通时断"又来）：`main` 快进改走 `gh api PATCH git/refs/heads/main`（**必须传完整 40 位 SHA，短 SHA 会 422**；非 force，分支对象已在远端）；notes `daefb4f` 走 `push_via_github_api.py`（8 blob 上传，tree/commit SHA 一致），脚本末尾的本地 `update-ref` 撞上 Windows 文件锁（`.lock` Permission denied），重跑一次即过。**最终：blog 分支与 `main` 均 `4e190d5`，notes `main` `daefb4f`，两仓本地跟踪引用已对齐。**

## 2026-12-20（晚）：RSI 本地复现 A/B（用户指令"RSI 做实验"，选 A 结构探针 + B 采样噪声带）

- **A 结构探针可迁移**：`scripts/eval_rsi_probe.py` → `output/eval_rsi_probe.txt`。"读回文件"做成本地版两遍管线：第一遍照常答；第二遍把答案喂回去按**结构规则**修正（SP：引用了条文缺「（第N条）」→ 补编号；既有引用又有「未找到」→ 删未找到；其余不动），对照 noop（第二遍只要求原样输出）。执行者 × harness × 第二遍，全部 greedy 口径同 `eval_rules.py`，≈18 min GPU。
  | 执行者 × harness | 第一遍 | +SP | +noop |
  |---|---|---|---|
  | base × P3 | 4/20 | 4 (+0) | — |
  | base × P4 | 14/20 | **13 (−1)** | 14 (+0) |
  | fix2 × 无 | 17/20 | **16 (−1)** | 17 (+0) |
  | fix2 × P3 | 5/20 | **10 (+5，修回 5 弄坏 0)** | — |
  | fix2 × P4 | 8/20 | **9 (+1)** | 8 (+0) |
  - **noop 全部 0/0、18~20/20 逐字不变**——两遍结构本身零代价，效果全归探针内容。
  - **探针文本可迁移，效果不可迁移**：同一段 SP，base 上惰性（P3 17/20、P4 13/20 文本不变；能动的时候是去句号/去重复行这类美容，或把「（第6条）」缀到句尾但没有「」格式）；fix2 上会执行（P3 13/20、P4 11/20 不变）。fix2×P3 **+5**：格式指令打坏的标题式引用，探针缀上正确编号（第 21/22/6/11/15 条），修回一半；fix2×P4 +1，其中丧假那道是**重查**把拼接错误改对了（greedy 的拼接只是分布里的一条路）。
  - **探针不是免费的**：fix2×无 **−1**——对一道**正确拒答**（"未找到关于「员工通勤卡」"）做读回，模型把拒答扩写成了编造（"员工通勤卡适用于工作日 9:00–12:00…"），规则 3"其余一字不改"没被遵守。新失败模式：**自检把拒答改成编造**。
  - **修正是噪声的**：两个 fix2 格里缀编号 6 对 5 错（离职 27、事假 8、年假 10、婚假 11、配车 20 全错），查编号准确率 ≈55%；错的缀在本来就 ✗ 的答案上，而 ✓ 的答案缀错也不掉分（期望编号仍在、无"未找到"）——结构性不对称，不是探针聪明。
  - **base×P4 的 −1 是判分器假象**：探针正确执行了规则 2（公租房答案有引用又有"未找到"→ 删未找到），判分器要的是"未找到"字面，把正确拒答判错。披露，不算探针的锅。
  - 代码级探针（regex 实现）没跑：规则 2 能代码化但在 fix2×P4 只值 +1（公积金），规则 1 要查表代码做不了；记为注。
  - **对论点的修正**：「结构探针可迁移」要加两个前提——①执行者得会执行（0.6B 基座不会，微调后会）；②得有结构损伤可修（fix2×P3 有、裸 fix2 没有，后者反被扩写）。**迁移的是文本，不是效果。**
- **B 采样噪声带**：`scripts/eval_rsi_noiseband.py` → `output/eval_rsi_noiseband.txt`。`do_sample`（temperature 0.7 / top_p 0.9 / top_k 20），种子 = 10000×重复 + 题号，5 重复 × 20 题 × 3 配置 + 各 1 遍 greedy，≈38 min GPU。
  | 配置 | greedy | 采样 5 次 | 均值 | sd | 带 | 边界题 |
  |---|---|---|---|---|---|---|
  | base × P4 | 14 | [12,13,13,13,11] | 12.4 | 0.80 | 2 | 7/20 |
  | fix2 × 无 | 17 | [16,16,17,17,16] | 16.4 | 0.49 | 1 | 5/20 |
  | fix2 × P4 | 8 | [10,9,11,7,9] | 9.2 | **1.33** | **4** | **10/20** |
  - **−9 不在采样噪声里**：无规则带 [16,17]、+P4 带 [7,11] 不相交；采样口径差 7.2。第 13 篇的主结论在采样下成立。
  - **新发现：harness 不只压均值，还抬方差**——受损配置 sd 1.33 / 带 4 / 边界题 10，是裸 fix2 的两倍；过度拒答是**随机的**（装游戏 5 次里 3 次找到「设备管理」第 26 条、2 次答未找到；加班费 4/5 找到）——知识在，是弃答规则把它变成抛硬币。greedy 的 8 分对这个分布没有代表性：**7 题多数判定与 greedy 相反**（裸 fix2 只有 1 题、基座 0 题）。
  - **RRSI "均值−噪声带"规则**：底线 16.4 − 1 = 15.4，P4 最佳一次 11 < 15.4 → 拒绝；best-of-5 也救不回。规则在本设置可用，前提是把评测改成采样（greedy 下带恒 0，12-19 已证死路）。
  - greedy 不是采样均值的无偏估计：基座 14 vs 12.4、fix2 17 vs 16.4（greedy 偏乐观），fix2+P4 8 vs 9.2（偏悲观）。幅度 ≤1.6，不改判决。
  - 边界题里另一个刺眼的东西：裸 fix2 的**年假**题 5 次采样 4 种答案（"年假为 1000 元/年"×2、"10天"、无引用标准答案、✓ 一次）——训练进去的知识也有脆弱处，greedy 的"年假标准：5/10/15 天（无引用）"只是其中一条路。
- **两个脚本的坑**：B 第一版配置标签写成 "base"/"fix2"/"fix2"（两个 fix2 重名，汇总查不到）——改成 "base × P4"/"fix2 × 无"/"fix2 × P4"；A/B 都自包含不 import 会重包 stdout 的模块。两个报告 P#nn 均为评测集索引（沿用 12-20 的修正）。
- **未成文**：A+B 是第 14 篇素材（"harness 会过期，会抬方差；结构探针迁移的是文本不是效果"），等用户定。

## 2026-12-20（深夜）：RSI-C 迷你循环 + RSIAgent 交叉解读（用户指令"真正跑一个迷你 RSI 循环"；期间用户又给了 RSIAgent）

- **装置**：`scripts/build_rsi_dev.py` → `data/rsi_dev.json`（dev 35 题 = SFT 每条制度取 1 行×30（排除示范来源第 1/4/7 条）+ 5 道 SFT 负样本拒答题（避开评测集的配车/公租房/下午茶）；与评测集问法零重合）。`scripts/rsi_loop.py`：`round N` 评估预注册候选 `data/rsi_candidates_rN.json`（评估前写盘）、轮内顺序接受、阈值 **dev 引用增益 ≥ +3**（RSI-B 量到 n=20 采样带 2，n=35 折算 2.6）；`final` 冻结消融（test = 原 20 题，循环期间不碰）；`auto` 0.6B 当 Improver。H0 = "你是公司制度问答助手。以下是《员工手册》全文：" + 手册。执行者 base，**Improver = 实验者**（成文须披露）。账本 `output/rsi_loop.txt`、状态 `output/rsi_state.json`。
- **循环（dev 35 题；3 轮 15 候选 + 1 重跑；接受 2）**：
  | 轮 | 候选 → 增益 | 接受后 dev |
  |---|---|---|
  | H0 | — | 3 |
  | 1 | refuse +2 ✗ / **fmt_meta +16 ✓** / **title_first +7 ✓** / conclusion_first −1 ✗（格式 2→22 但引用不涨）/ fewshot3 **+0 ✗** / readback +0 ✗ | 26 |
  | 2 | refuse_scoped −1 / quote_then_number −4 / check_number −1 / fewshot_refusal −1 / answer_only −3 / readback_numbers +0 ✗（2b 按自身规则重跑 −1） | 26 |
  | 3 | renumber（代码级）**+2 ✗** / precheck（代码级）−2 / route_first +2 ✗ | 26 |
  - **dev 是易问法（SFT 原句），test 是新问法**：格式指令在 dev 上 +16（第 12 篇 test 上 0/17）；**few-shot——第 12 篇 test 上 4→14 的开关——在 dev 上 +0 被拒**。循环在被选中的方向上越走越偏，接受的两条恰是 test 上最没用的。
  - **代码级探针 renumber**（最长公共子串 ≥8 字把引文匹配回手册、改编号；单测：体检 19→20、离职 8→28、报销 23 不动）恰好修好 2 题、零成本、天然可迁移——**被 +3 阈值拒绝**。接受规则优化的是 dev 增益，不是可迁移性。precheck（先问"手册有没有"再路由）−2：base 的有无判断不可靠；readback 系全部 ≤0：base 不执行自检（与 RSI-A 一致）。
  - 驱动第一版 bug：readback 候选的第二遍用了写死规则而非候选自身文本 → 改源码，`readback_numbers` 按 2b 重跑，账本保留首跑并加注。
- **冻结消融（test 20 题）**：
  | | base | fix2 |
  |---|---|---|
  | 无 harness | 0 | 17 |
  | H0（仅知识） | 1 | **5** |
  | **H\*（进化后）** | **10**（格式 0/17） | **11**（格式 16/17） |
  | 手写 P4 | 14（格式 13/17） | 8 |
  - dev +23 → test **+9**（1→10）；H\* 在 base test 上**不如手写 P4**（10 vs 14）——因为拒掉了 few-shot。
  - **进化出来的 harness 照样咬训过的执行者**：fix2 17→11（−6），比 P4 的 −9 轻——title_first（"先标题后编号"）正好是 fix2 的训练格式，把格式保在 16/17；H0 单独贴 fix2 只剩 5（第 13 篇 C2"仅手册"是 10——差一句角色说明，单次运行 ≈2.3 SE，记现象不判）。
- **0.6B 当 Improver**：看 6 个失败案例提 5 条规则，全是"请明确说明是否引用了正确的条文编号""保持简洁"这类空话，前 3 条 dev −1/−2/−1。**RSIAgent / MedicalRSI 依赖的 actor/curriculum 能力下限，0.6B 没有。**
- **RSIAgent 交叉解读**（arXiv 2609.15364，Aether AI + UCSD + UIC，用户给的公众号摘要 → web reader 读了全文）：training-free 三角色——curriculum 出练习任务、actor code-as-policy 且**自持记忆**、verifier 独立用环境反馈判 PASS/FAIL/UNVERIFIED；记忆 = actor 写的自由文件（无 schema），蒸馏 + 对账（改旧条目）；BRS（并行广探，预算 8 项目）→ DRS（顺序深探，**目标条件化、在目标本身上练**）→ 冻结复用。OSWorld 2.0 82 题 partial 71.97→78.98、binary 37.80→42.68；ALE 83.75→84.82、binary 49.25→50.75（**binary 输给 GPT-6 Astra 52.24**）。附录自认：RSI 行只替换了 41/82（OSWorld）、19/67（ALE）的分数，其余保留 baseline，非匹配协议。消融 4 题：全 74.54 / 仅广 65.52 / 仅深 56.50（仅深在 2 题低于 baseline）。失败模式三条：探索不够针对、**验证不完整（verifier 给错 PASS，错经验进记忆）**、对账不可靠。**没测跨执行者迁移。**
  - 对位：①他们的记忆是**环境知识**（Shotcut 导出设置、REAPER 重采样）——既非结构探针也非执行者缺陷规程，是第三类；环境不随执行者变，按我们的论点不该过期，但其中"操作步骤"更强的模型可能原生就会——没测，正是我们的问题在他们设定里的版本。②"验证不完整 / 错经验进记忆"= 我们的量规假分 + "裁判是天花板"。③我们的 dev/test 偏移 = 他们失败模式①"探索不够针对"的另一面：练习没挑战到难问法。④auto 格 = 他们依赖的 actor 能力下限的反证。⑤deep-only 低于 baseline ≈ 我们 readback/precheck 在弱执行者上为负。
- **同步与推送**：`sync_copies.py 13 prompts-expire --add` 循环产物（两脚本、dev/候选 JSON、账本、状态、4 份日志）→ blog 提交并推（SHA 见 git log；`github.com` 当晚仍断，走 API + PATCH main）。

## 2026-12-20（夜）：第 13 篇审稿落地 + 第 14 篇成稿（用户指令"第 13 篇三版审稿选标题；A/B/C 要不要成第 14 篇"）

- **第 13 篇审稿（4 位独立审稿人：数字对源 / 冷读者 / 过度宣称 / 一致性；每条对报告核实后才改）改 23 处，三版同步**。核实为真的重锤：①**居家办公那道引的就是第 32 条「远程办公」原文、只把编号写成 2**——是"引用没判上"不是"答成另一条"，12 道 = 7+5 → **6 内容错 + 6 引用没判上**，净账"新增 5+5 − 修好 1"；②**"5.6 个标准误"用错公式**——配对设计该用 McNemar（单独对/贴表错 10、反向 1，z = 9/√11 ≈ **2.7**，p≈0.01），初稿拿单臂二项 SE 当差值 SE；③**`fig_expire_style.png` 左 panel 画错**——按执行者分系列把两个指标装反（基座 口吻 10/结构"1"、LoRA 口吻"10"/结构 0），柱子碰巧像对的，我看图时没看出来；改按指标分系列重出；④"没有一个部件在新执行者上还是正的"与示范 +3 自相矛盾、且漏了手册（−5）；⑤首屏/公众号"格式 15→2"多算 5 分（15→10 是手册那步）；⑥"权重赢文本/话风不变"被原始答案反证——贴表后"先怼"逐题照做、健身语汇 0→2~3 次、"王教练"冒出 1 次；"LoRA 才是 SFT 本身"不成立（口头禅 0/40）；⑦"先过期再反噬"是没观测到的时间序列、"更多时候反噬"删、"元模板打架"标为未检验（C2 只贴手册格式也掉）；⑧"没用→有害换位"只有格式指令换得干净——弃答规则基座上 +3 且同样过度拒答、fix2 上净 −2（下午茶救回 +1）；⑨"格式指令=元模板"不准（元模板+一个例句，规则块还有"先给结论"）；⑩**18/20 vs 17/20 括注错**——两套判分逻辑逐行相同、`eval_results_fix2.txt` 是 20/20，差的是模型版本 + 推理路径（test_chat 20 → transformers 贪心 17）；⑪中性对照只在制度 LoRA 上做了；⑫公众号漏列补卡、边界丢三条；⑬引号非原文 4 处补省略号、25→≈24 min、v1/v1c→v1c；⑭冷读者：harness 首屏定义、§五表加 v1c/v2 定义、§六 4 条压 3 条加风格侧那条；⑮一致性：**第 12 篇知乎版实有 5 张表**（漏 §四 结果表）、清单"31 张表"口径混了（公众号 26 / 知乎 53）、"41 张图"→49、标题表三处过期数字。审稿人说错的没有。
- **标题裁决**（三版全换，初稿把一张表的结论写成 prompt 的一般律）：知乎《同一张规则表，基座 +14、微调后 −9：它写给谁，就只对谁成立》（冷读者方案，用正文收束句）；公众号《微调完，别急着留旧 prompt：同一张表，基座 +14、微调后 −9》；EN "A Rule List Written for the Base Model: +14 There, -9 on the Fine-Tuned Model"（77 字符，冒号前 38），封面短标题同步、前 12 张 md5 不变。弃用"补药/毒药""负资产 +14→−9"。三张转图重渲染（card-expire 2.7 SE / 6+6 / 10→2；code-harness 末两行；card-voice 口头禅层）。推送：blog `c84268a` + `25a57b8`（分支与 main），notes `a132fbb`。
- **第 14 篇成稿**（RSI A/B/C + RSIAgent 对位）：`zhihu-article-14.md`（主推《跑了一个迷你 RSI 循环：dev +23、test +9，它把最有用的开关拒了》，备选 A/B；首屏披露"提案者是我"；§一 四篇文章三主张 → §二 A 探针 → §三 B 噪声带 → §四 C 装置 → §五 三轮账本 → §六 冻结消融 → §七 0.6B 提案者 → §八 RSIAgent 对位 → §九 四处偏 → §十 边界 8 条；4 表 3 图）；`wechat-article-14.md`（主推《迷你 RSI 跑了三轮：dev 涨 23 分，它把最有用的开关拒了》；4 图：首图 `fig_rsi_loop` + `card-loop` / `card-ablation` / `card-probe`；CTA「循环」）；EN `8gb-lora-14-mini-rsi-loop.en.md`（"A Mini RSI Loop on a 0.6B Model: It Rejected the One Component That Mattered"，76 字符，冒号前 31）；`cover-14.png`（前 13 张 md5 不变）。配图 `scripts/plot_rsi.py` → `fig_rsi_{probe,noiseband,loop}.png`（三份报告汇总行运行时解析 + 断言；第一版 ✓/✗/− 三字形 SimHei 没有改文字、噪声带图 greedy 标签压 sd 文本挪位）。三张转图注册 TARGETS 渲染（1580×1253 / 932 / 1185）看过无裁切。清单改 14 篇（图 53 = 39 assets + 14 不在；第 14 行；顺序 10–14 连发；dev.to 节）。推送：blog `146c421` + `72c69da`（分支与 main），notes `217460e`。
- **第 14 篇核心口径**：A noop 三格 0/0、基座惰性、fix2×P3 +5（缀编号 6 对 5 错）、fix2×无 −1（自检把拒答扩写成编造）、基座×P4 −1 是判分器假象；B 带 2/1/4、sd 0.80/0.49/1.33、边界题 7/5/10、−9 带外、RRSI 底线 15.4 > 11；C dev 3→26、test 1→10、fix2 17→11、手写 P4 14/8、H0 1/5；auto 提案 −1/−2/−1；RSIAgent 三件事摘要没说（目标条件化、41/82 混合汇总、ALE binary 输 Astra）。
- **贴稿版重跑（用户指令"重跑"）**：`make_paste_versions.py --dry-run` → 42 篇、95 处图片引用、62 张不同的图，与 `main` 逐一核对一致 → 正式生成 **42 篇 + README**（`8gb-lora-lab/publish/url/`）。diff 正好是预期的：第 12 篇三版按 12-20 回写刷新、README、13/14 六篇新增，其余 33 篇字节不变；无残留 `../8gb-lora-lab/` 相对路径。提交 `d4f8710`（分支与 main）。**至此三平台贴稿版与 blog 稿齐平。**

## 2026-12-20（深夜）：第 14 篇审稿落地（用户指令"过一轮独立审稿"）——改 31 处 + 补跑 4 格对照，标题换

- **审稿（4 位独立审稿人，同第 13 篇的分镜）抓到两处会改结论的归因错，核实都成立**：
  ① **"差的正是被拒掉的 few-shot"被自己的消融表推翻**——P4 对/H\* 错 7 道里 **3 道是拒答题**（P4 有域限定弃答规则、H\* 一条都没有），政策题净差 1。② **"dev 是易问法所以 few-shot +0"混了两个解释**——fewshot3 排第 5 个评估，当时 dev 已 26/35、只剩 4 道非拒答题可救、阈值 +3 要修好 3/4；"易问法不需要它"和"顺序 + 天花板"分不开。
- **补跑对照** `scripts/eval_rsi_fewshot_ctrl.py` → `output/eval_rsi_fewshot_ctrl.txt`（base，greedy，≈7 min）：(a) **H0 + fewshot3 dev 18/35（+15，全池第二高）**→ few-shot 被拒纯属顺序/天花板；(b) H\* + fewshot3 test 11（修回产假/丧假、弄坏离职）= **+1**；(c) H\* + refuse 11（修回公租房）= **+1**；(d) H\* + fewshot3 + refuse **6** = **−4**（修回 3 道拒答题，但无域限定的弃答规则把加班费/公积金/试用期/打车 4 道答成"未找到"）。**P4 多的 4 分拆不成任何单一部件；单个为正、合起来为负。** 另补 `renumber_selftest.py` → `output/renumber_selftest.txt`（体检 19→20、离职 8→28、报销不动——审稿人说单测在报告里 grep 不到）。
- **其余核实成立的改动**：③"偏得最狠的是 dev"没量过 → "排序没量，最容易被看见的是候选顺序"；"一轮一轮精确地放大"与账本相反（第 2/3 轮零接受）→"不纠正、不放大、只是原样执行"；"更强的提案者不会修这个"标推论（且不必然：弃答规则写到 +3 就会涨）。④"harness 抬方差"降级：F 检验双尾 p≈0.08、sd 比值 95% 区间 [0.9, 8.2] 含 1、三格方差随均值靠中单调上升（基座×P4 均值 12.4/sd 0.80 居中）与"受损"分不开；三版首屏"方差翻倍"与正文 2.7 倍矛盾改掉。⑤"H0 vs 仅手册 ≈2.3 SE"**重犯第 13 篇 retract 过的单臂公式错** → 配对 McNemar 6:1 p≈0.13 不显著；"只差一句角色说明"→ 两处差异（角色句 + 引语措辞）。⑥§一.3 事实错：循环没在线用"均值 − 带"（greedy + 固定 +3）；RSI 展开"Harness 递归自我改进"错。⑦few-shot 4→14 是第 12 篇（三版"上一篇"→"上上篇"）；"0/17"是不带示范的格式指令；循环里的 fmt_meta 是纯元模板。⑧"其余全部 ≤0"与 refuse/route_first 各 +2 矛盾；"修回一半"无依据；checklist "noop 17/18/20/18" → 18/20/18；"A 12 格" → 13。⑨A 组：+5 = 4 内容级 + 1 判分级（丧假只补对编号、内容仍拼接）；+5 格没跑 noop；探针规则是看过第 13 篇后写的；"迁移的是文本不是效果"标为定义。⑩0.6B 提案者：提示词里"规则要通用"诱导了空话；分数在饱和处无信息；actor 未测。⑪RSIAgent："摘要没说"→"原文里有、解读里我没见到"；"同构"→"同一类病不是同一机制"；deep-only 是 4 题里 2 题。⑫冷读者：首屏加"不是模型自我改进"；"引用命中"判据首次出现处给出；省流版重写；§九四条对齐首屏并标节号。⑬一致性：公众号系列回顾第 13 篇用了知乎题→改公众号题；"三篇连读"→12→13→14；n=35/20/10 → n=35/20；发布清单第 14 篇段的复制残留与第 13 篇段截断；"13 张封面"→14；标题表补第 14 篇 bullet。
- **图重出**：`fig_rsi_loop.png` 左 panel 第一版**条长是 dev 绝对分、判决是相对增益，最长的两根条标着"拒"**（冷读者抓的）→ 改条长 = 相对当时已接受 harness 的增益、阈值线 +3、2b 单独标、字号 8.5→9.5；右 panel 柱上标 Δ。`fig_rsi_probe.png`"—"（看着像 0/20）→"未跑"。`fig_rsi_noiseband.png` 加"带/边界题"定义、x 标签统一中文。三张转图改文案重出（card-loop 1580×1253 / card-ablation 1040 / card-probe 1185）。
- **标题换**：知乎《跑了一个迷你 RSI 循环：dev +23、test +9——它拒掉的部件，叠回去也只值 1 分》；公众号《迷你 RSI 跑了三轮：dev 涨 23、test 涨 9，被拒的部件叠回去只值 1 分》；EN "A Mini RSI Loop on a 0.6B Model: The Parts It Rejected Were Worth +1 Each When Added Back"（89 字符，冒号前 31）。弃用"最有用的开关"（按 test 只值 +1、按 dev 被拒是顺序）。封面短标题不变。
- **推送**：blog `cd11451`（三版 + 图 + 脚本）+ `eaac763`（贴稿版重跑，62 张图核对一致）+ RESUME；notes `4e3d55b`（走 API，`update-ref` 又撞 Windows 锁、重跑即过）。**环境坑（新）：这个 shell 的 heredoc 会处理反斜杠——`<<'EOF'` 里的 `\\n` 到了 Python 变成真换行，两次把 `\n` 写坏进源文件；往文件里写含 `\n` 的源码用 Edit/Write 工具，别走 heredoc。**
- **审稿人说错的**：没有。三位都指出"explore 顺序/天花板"是 few-shot 被拒的主因——补跑证实。
- **第五篇 RSI 文章 AIDE²（Weco，用户 12-20 深夜给公众号摘要）**：博客全文用 web reader 读了，论文 HTML 全文 reader 报错、只读到摘要。核对：摘要的"作弊率 55%→32%"是论文摘要口径，博客是 **63%→34%（人类版 42%）**——两个官方口径不一致；"甩开一倍"的量级原文没给数字；"因为怕报错"是误读（机制是私有分选择，不是怕错）。**摘要没说的**：点火测试未通过（同天花板、更快、不显著）；9/10 提案被拒、95 个被拒提案覆盖进化/树搜索文献；上下文压缩是 16×（摘要"几十倍"）；反作弊三层里统计层有 bug 无效；外层跑的是他们手调的 AIDEhuman + claude-opus-4.7、内层 gemini-3-flash——"AI 自己改自己"有不对称底座。对位：他们的门在私有集上，我们的循环选在 dev、test 最后才看——按他们的定义我们量到的"格式指令 dev +16 → test 格式 0/17"是**一阶泛化失败**；点火测试 ≈ 我们"更强的提案者只会更快收敛到同一偏见"（方向一致、他们不显著）。可复现（未跑）：dev 再分 public/private、门改私有分重跑 15 候选（~40 min）。已记 memory。
- **顺序对照跑完（用户"现在就能跑"，`scripts/eval_rsi_order_ctrl.py` → `output/rsi_loop_fsfirst.txt` + `rsi_state_fsfirst.json`，≈20 min）**：第 1 轮六候选原样、few-shot 挪到第一，规则不变。账本：fewshot3 **+15 接受**（18/35，格式 9）→ refuse **−13 拒**（5/35，格式 0——叠在 few-shot 上让模型什么都答未找到）→ fmt_meta **+8 接受**（26/35，格式 22）→ title_first **+0 拒**（格式 22→18）→ conclusion_first −3 / readback +0 拒。**H\*' = H0 + fewshot3 + fmt_meta，dev 同样 26/35**。消融（test）：**base 12/20（格式 14/17）**、**fix2 8/20（格式 9/17）**——对照原路径 H\* base 10（格式 0）/ fix2 11（格式 16），手写 P4 14（13）/ 8（7）。**三条新发现**：①**路径依赖坐实**：推论"换顺序 few-shot 会被接受"成立；两条路径 dev 分数一样（26），test 上基座差 +2、微调差 −3——**看得见的分数分不出两条路径的好坏**，且两条路径在两个执行者上**取舍相反**（few-shot 路径对基座更好、对微调更差：3 个示范的"引原文"格式和 fix2 训练的"引标题"格式打架，格式 16→9）。②**候选的增益不是候选的属性，是（候选，当时已接受的 harness）的属性**：refuse +2 → −13、fmt_meta +16 → +8、title_first +7 → 0——和 A 组"效果是（harness, 执行者）的属性"同构，多了一个维度。③**弃答规则叠在 few-shot 上是灾难（−13）**，和第 14 篇"H\* + few-shot + refuse = −4"同一方向、更极端。P4 的 14 仍没追上（差 2 分，H\*' 错题里仍有 3 道拒答题）。**已回写第 14 篇三版（用户"动手"，blog `c1338c8` + 贴稿版 `9b7f91d`，notes `2d51496`）**：§五 末加"顺序对照"小节 + 5 行表；§六 消融表加 H\*′ 行 + "取舍相反"一段；省流加一条；§九-1 补"dev 分不出两条路径"；局限 1 改"已实测两条轨迹"、加第 9 条（取舍相反原因没拆）；`card-ablation` 加 H\*′ 行重渲染（1580×1185）；EN 同步；清单"需转表格 6 张"的构成写明（原写 6 实为 5）。标题、首屏、图不动。
- **难问法 dev 草案（给用户审）**：`data/rsi_dev_hard_DRAFT.md` + `rsi_dev_hard_draft.json`，35 题 = 政策 30（手册 2–33 除 4/7，场景化新问法，带数字套用）+ 拒答 5（心理咨询/圣诞/礼盒/托儿/图书——手册、SFT 负样本、评测集、易 dev 四处零命中）；与评测/易 dev/SFT 零撞句（断言）。草案里标了 3 道边界题请审（H14 周末餐补、H24 离职交给谁、H06 与评测 P#06 同条不同问法是否太近）。用途：易 dev 当公开分、这份当私有门、test 只报告——AIDE²"门在私有集上"的本地版。
- **第六篇 RSI 文章 Safe Personal RSI（Kicker，arXiv 2611.23651，用户 12-20 深夜给公众号摘要 + 一段 AI 起草的回复）**：全文两次被拦（HTML 触发内容过滤、PDF 抽取报错），只核了摘要。摘要能核：29 案例、三模型 × 两个故意有风险的编辑 21 拒 20、Luna 修复 10.7%→0 / 89.7%→100%、迁移 69.0%→17.9% / 19.5%→64.4%。核不到（全文未读）：5 次准入运行、风险 ≤0.1、一票否决细节、12 风险/8 效用、21/140→55/140、29/39→5/39。**摘要漏了三件**：一条宽泛的手写权威规则追平了 LLM 修复；prompt 门过了但运行时探针发现缺 OAuth scope 检查（"权限全锁死"是设计不是实测）；21 次是故意构造的风险编辑，拒绝率不能外推。对位：他们的多类准入 = 我们单指标门做对了的样子；手写规则追平 LLM 修复 = renumber 探针那类；prompt 门过但运行时有洞 = 我们的判分器假象。可复现：门加第二指标 + 否决重跑（~40 min）。已记 memory。

## 下一步（用户需自行决定）

- **2026-12-20（深夜）**：①**第 13 篇三版已审稿落地、标题已换，待你过目**。②**第 14 篇三版已审稿落地（改 31 处 + 补跑 4 格）、标题已换，待你过目**——最大的叙事变化：few-shot 被拒是顺序/天花板不是"dev 太易"，P4 多的 4 分拆不成任何单一部件（叠回 +1/+1/−4）。③**第 12 篇三版待审**（12-20 回写后）。④可选补强：**换候选顺序重跑循环**（few-shot 排第一，看格式指令还能不能 +16——审稿指出的最大未测）/ 域限定的弃答规则单独叠回 H\*（本次叠的是无域限定版，−4 里可能有一半是它的域）/ 阈值 +2 / renumber 在 test 上的价值 / 强提案者自持记忆 vs 手写规则。⑤dev.to 第 2–8、10–14 篇待贴；第 9 篇线上丢图待修；知乎第 1 篇线上旧版待原地更新。⑥~~贴稿版待重跑~~ → **12-20 夜已重跑，42 篇齐（`d4f8710`）**；以后每次 `sync_copies.py` 之后顺手重跑一次（先 `--dry-run`）。

- ~~第 1 篇已发布（用户 2026-11-29 告知），冻结不再修改——审稿里对第 1 篇的修改建议（前向指针、"命中"定义、torchaudio 口径）全部作废~~ → **11-30 定论：知乎 11-25 已发但线上是 r=16/15/20 旧版，与系列数字不一致；"冻结"只对旧版成立。** 建议：用仓内现行版（r=32/18/20，含前向指针、"命中"定义两条回补）**原地更新线上文**，更新后再冻结。物料见 `publish/zhihu-01-*`。torchaudio 口径无审稿原文，不动
- **2026-11-29 晚审稿修改已全部落地（第 2–11 篇双版）**，细节见各篇文末 checklist 的"审稿后"条目：第 2 篇探针 C 统一为 4 道（`scripts/probes.py` 为准）、format/fact 两分法缺陷加括注、三刀砍长但被诚实括注抵平（11,136 字，要再降得动代码块）；第 3 篇 0.5B 是真实 Ollama tag 不是笔误、加脚注，1.4GB 余量按 KV 150KB/token 只够 9K，13 倍/1.4 倍加 Q4-vs-bf16 口径；第 4/5 篇 83.1 vs 87 加体积假设脚注，第 5 篇加 v1 40 GB/s 未热机括注；第 3/5/6/7 篇删"完结/最后一篇/下个系列见"；第 6 篇 448 规格值 vs 432 实测、107 vs 122 不并排；第 7 篇 E2 专家是 16→64→2（`MoE(H=64)`，§一已注）、参数 5K–1 万不是 4 万、熵三列口径加定义、"相互反馈"加定义；第 8 篇修正分 7/13、8/13 回填表和省流、"应用教不动"收窄到多档位、判据 #4 与第六节对齐；第 9 篇"视觉塔冻结=改不了它看见什么"改为"视觉编码器没变、语言侧怎么读是学出来的"、"标签对齐"收窄到孟加拉、图难 vs 数据少不可分；**第 10 篇 CSPD 框架重写**（论文主张 compose well，prefix-robust 是稳定增强 87→99.9，与本文正面冲突；"保险丝"全部改掉；观点三→二；fig_compose 图例和 card-ledger 重渲染）；**第 11 篇第五/六节重写**——补跑 `scripts/eval_lora_merge_supp.py` → `output/eval_lora_merge_supp.txt`：纯 2.0·Δp=8（过冲，sum11 的 17→1 = 9 分过冲 + 7 分干扰）、TIES 满额 1.0/1.0 = 6（密度 0.5/0.2 同分同题，**之前 0.5/0.5 全灭是稀释死、对照无效**）、DARE 满额 0、双挂实测 1/1 与 sum11 同分同题（逐字 1/5）——"药方全灭"反转为"对照组权重先过存活线"；fig_merge_curve 加 2.0 过冲点（1725×840）、card-quota 重渲染（1580×1316）。未动的：第 2 篇标题（用户修订稿）、第 11 篇标题（用户选 A，备选降级标题记在 checklist）、第 1 篇 torchaudio 口径（已发布）。**第二轮复审（专门查第 10/11 篇改后一致性）又修了一批**：第 10 篇去掉"不满足交换律"（实测两序同分）、§四"鲁棒拼接=崩塌"限定 20 轮、§五标题改"9 分里 7 分是初始化的、剩下 2 分在噪声里"（6→4 那笔三种归属统一为"分不开"）、"谁赢"的改变不再单独归给前缀鲁棒训练（三变量同动）、候选原因补上自己实现的两条差异、MOPD 加解释；第 11 篇**"9 分过冲"改为上界估计**（sum11 总范数只 1.6 倍，Δs=0.58Δp）、TIES 6 < 纯 2.0 的 8 标为剪枝代价未拆、"药不对症"反转限定到 TIES（DARE 满额仍 0）、sum11 改为"互殖民"（原文前后矛盾）、"审稿后补/审稿人"等内部流程词全部清出正文、§三标题加"低权重区间"、"地板"双义消除、写在最后"拼接留个全尸"（与第 10 篇矛盾）改写；省流两条重复合并。`card-ledger.png`/`card-quota.png` 再次重渲染。
- **2026-11-29 晚系列审稿（4 位独立审稿人 + 本地核实）的待修项**：①第 10 篇 CSPD 框架搭反——论文主张"独立训练的提示直接拼接 compose well"，prefix-robust 只是稳定增强（Table 5：不加恢复 87%→加 99.9%，"+12.9" 是这个增量不是"部分恢复"），来源标注"公开摘要"应为 §2.2/附录 A、C，arXiv 全文用 web reader 可打开；第 10 篇"观点二"不存在；②第 11 篇 TIES/DARE 跑在 w=0.5/0.5 是稀释死非机制死，须补 (1.0,1.0) 的 TIES/DARE + 纯 2.0·Δp 对照 + 双挂实测；③第 9 篇"视觉塔冻结=改不了它看见什么"概念错，应为"改不了视觉编码器的输出"，"标签对齐"+6 全来自孟加拉一个品种；④第 2 篇探针 C "5 道"（L227）vs "C 1/4"（L205）矛盾；⑤第 4/5 篇 8B 等效 83.1 vs 87 分母不同未交代；⑥第 7 篇熵 0.465 是逐种子熵均值、展示向量是三种子均值向量（归一化熵 0.90），并排无定义。审稿人说错的：第 3 篇 0.5B 不是笔误（bench 日志 tag 就是 qwen3:0.5b）；第 8 篇迟到 ✓ 有脚注披露。第 2 篇 11,068 字是中位数两倍，§五 一个章节 3,527 字占 32%
- **第 11 篇双版成稿待审：`zhihu-article-11.md` + `wechat-article-11.md`**（2026-11-29 晚）
- 第 10 篇双版已复核（见上节），待用户审阅：`zhihu-article-10.md` + `wechat-article-10.md`公众号版：备选标题《14/20 的软提示，拼起来全是 0：拼接不是组合，是竞赛》，首图 `fig_compose_controls.png`，新增 5 张转图 `assets/wechat/code-{prompt-mismatch,colonise,collapse}.{html,png}` + `card-{ledger,modes}.{html,png}`（已注册 `render_wechat_htmls.py` TARGETS；卡片表格样式是新加的，三类"病"有色标），`fig_compose.png` 不入公众号版。提纲 `zhihu-article-10-outline.md` 已标为历史草稿。成文时定稿的口径：标题 A《拼接不是组合，是竞赛：软提示单任务 14/20，拼起来 8 个配置全是 0》；三层脆弱性（表面有时留 > 条号基本丢 > 事实全丢）；14 vs 13 写"追平"；失败模式三类（殖民 P|S/Pr40|Sr、混杂 S|P/Sr|Pr/Sr|Pr40/S|P-xavier、崩塌 Pr|Sr/P-xavier|S）；**软提示 7 败核实为 4 道纯条号错 + 1 道编号差一 + 2 道语义错（旧口径"6 道"已弃）**；LoRA vs 软提示参数比 77 倍；鲁棒每轮 106 s vs 70 s ≈ 1.5 倍；论文出处经搜索核实 CSPD = arXiv 2611.27376、BaseRSI = arXiv 2611.24578（全文被网络策略拦，"同域前缀"据公开摘要，已在诚实边界披露；论文消融里保险丝也只是 +12.9% 部分恢复）。
- 发布时事项已汇总到根目录 **`PUBLISH-CHECKLIST.md`**（2026-11-29），发布时只看那一份：36 张图顺序、24 张需转表格、9 张不在 assets/wechat 的图、11-29 复核改动清单
- 知乎 10 篇 / 公众号 **10 篇**全部成稿，待发布（第 9 篇公众号版 2026-11-29 补齐：`wechat-article-9.md`，备选标题《基线 50/60：我以为要从零教它认猫，结果它本来就会看》，新图 `assets/wechat/code-{asserts,base-wrong}.{html,png}` + `card-ft-cost.{html,png}`，已注册 TARGETS；loss 曲线不入公众号版）
- ~~欠账：第 9 篇~~ → 已完成，见下节

## 2026-11-28：第 9 篇《20 张图片教模型认你家猫》实验 + 文章完成

- **实验**：Qwen2.5-VL-3B-Instruct（权重 7.1G 早已在 `models/`，RESUME 旧说法"未下载"过时）+ LoRA r16，Oxford-IIIT Pet 数据集（`tmp/dl/pets-images.tar.gz` 791,918,971 字节 + annotations，已解压 `data/pets/`，7393 jpg）
- **数据**：`scripts/build_dataset_vl.py` → 训练 **20 张唯一图**（英短8/孟加拉6/俄蓝6）×3 问法 + 8 特征行 = 68 行（`data/cat_breed_20_sft.json`），评测官方 test 留出 30 图 ×2 问法 + 5 特征 = 65 项（`data/cat_breed_eval.json`）；断言：20 张唯一、零泄漏、问法不重复；`dataset_info.json` 已注册 `cat_breed_20`（images 列，`<image>` 占位符必须有）
- **训练**：`qwen25vl-cat-lora.yaml` + `train-cat.sh/.bat`，96 步 / 12 epoch / **2:20:54** / train_loss 0.104 / 末次 eval_loss 6.9e-05（7 条 val）/ 可训练 29,933,568 / adapter 119,809,088 B → `output/qwen25vl-cat-lora/`；**峰值显存 7947/8192**（冒烟 7937，`tmp/vram_vl{,_smoke}.log`）；图片中位数 16.7 万像素 < 默认 768²，`image_max_pixels` 降级杠杆无效；`train-cat.sh` 已加 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`
- **评测**：`scripts/test_chat_vl.py`（首匹配判分）→ `output/eval_vl_results.txt`：**基座多分类 50/60 + 特征 1/5，微调 55/60 + 5/5**；逐品种 基座 16/14/20 → 微调 16/20/19（孟加拉 +6 是中文标签对齐，俄蓝 -1 是小数据回退）；微调 5 败全是"孟加拉豹猫"，`BS_87`/`_74` 两模型都栽（图难）；130 份答案零多键命中；配图 `scripts/plot_eval_vl.py` → `output/fig_eval_vl{,_breed}.png`
- **文章**：`zhihu-article-9.md`（checklist 全绿）；核心叙事"基座本来就会认（83%），微调买到的是中文标签对齐 + 输出格式 + 特征词表"；公众号版后补
- **三个新环境坑（venv 本地补丁，重装 llamafactory/accelerate 会丢）**：
  1. LLaMA-Factory 0.9.5 在 torch 2.9.x 见 Conv3d（Qwen2.5-VL 视觉塔）直接 raise → 已把 `venv/.../llamafactory/model/loader.py` 的 raise 改 warning（pytorch#166122 是性能回退非正确性）
  2. transformers 5.6 把 `_no_split_modules` 变 **set** → peft 0.18.1 直传 → accelerate 1.11 `get_balanced_memory` 包成 `[set]` → `TypeError: unhashable type: 'set'`；**只在模型部分卸载到 CPU 时触发**（文本小模型不会）。已在 `venv/.../accelerate/utils/modeling.py` 两处 guard 加 set/frozenset 分支
  3. VL 模板必须 `qwen2_vl`（没有 `qwen2_5_vl` 名）；`hf_engine.chat` 会自动补 `<image>`，手插会重复

## 2026-11-28 晚：第 10 篇选题实验进行中（观点一/观点三，软提示 vs LoRA 搬运账）

**选题**（源自 CSPD/BaseRSI 两篇论文的讨论，用户已认可"没实验不写文章"原则）：
观点一「格式靠 prompt 搬得动，事实靠权重才稳」+ 观点三「能力组合不满足交换律/拼接即殖民」。

**已完成的实验与数字**（全部可 grep）：

- **可行性**：LLaMA-Factory 0.9.5 **无 prefix tuning**（finetuning_type 只有 lora/oft/freeze/full）→ 走 peft 0.18.1 原生 PromptTuning + 自写循环。`scripts/train_prompt_smoke.py` 60 步 54s 全链路通（保存/加载/生成）；意外信号：60 步即学会引用格式但条号/内容乱编。
- **正式训练** `scripts/train_softprompt.py`（peft 路线）：政策软提示 `output/policy-softprompt/`（277 行 90/10，20 epoch 23 分钟，val 0.0795）+ 风格软提示 `output/style-softprompt/`（80 行 30 epoch 6 分钟，val ~4.2 高熵正常）。
- **三方评测** `scripts/test_softprompt.py` → `output/eval_softprompt.txt`：**基座引用 0/20 格式 0/17；LoRA fix2 引用 17/20 格式 15/17；软提示引用 13/20 格式 16/17**——格式分反超、引用分差 4 题，观点一主证据。错题签名：软提示 7 败中 6 个是"格式对、内容常对、**条号错位**"（爷爷去世内容全对却标第14条/应11）；LoRA 3 败全是语义边界族、零条号错位。⚠️ LoRA fix2 在本评测路径（raw transformers+贪心）17/20，与 llamafactory 路径的 20/20 差 3 题=评测路径敏感性，文章要披露。
- **朴素拼接** `scripts/compose_eval.py` → `output/compose_eval.txt`：单P 13/20 → **P|S 0/20、S|P 1/20，拼接=殖民**：[P|S] 连"怎么坚持早起"都被答成《员工手册》格式+编造条款（「早起打卡」「减肥」章节）。**这复现了 CSPD 必须发明前缀鲁棒训练的原因**。
- **量规教训**：风格 v1 标记词量规 0/5 判错——单风格提示实际学会了风格（答案短促口语"别把办公椅当训练架"），是量规不匹配，compose_eval2.py 已加 v2 结构量规（≤100字·无换行·无markdown）。

## 2026-11-29 早上：第 10 篇判决实验完成 —— **保险丝没起作用，还有代价**

上次实际跑到 epoch 10（非 4，日志 `tmp/train_softprompt_policy_robust_aborted.log`），未存盘，本次从头重跑。

- **鲁棒训练**：政策 20 epoch / **2130s** / train 0.2660 / **val 0.3112**（朴素版 0.0795）→ `output/policy-softprompt-robust/`；风格 30 epoch / 1166s / train 2.5995 / val 3.7185 → `output/style-softprompt-robust/`。日志 `tmp/train_softprompt_{policy,style}_robust.log`（**GBK 编码**，读法 `iconv -f GBK -t UTF-8 <log> | tr '\r' '\n' | grep -a -E "^epoch"`）。
- **八配置评测** `output/compose_eval2.txt`（修了 `compose_eval2.py` 一个 device bug：safetensors 读出的 W 没上 cuda）：

  | 配置 | 政策引用 /20 | 政策格式 /17 | 风格v1 | 风格v2 |
  |---|---|---|---|---|
  | 朴素 P | **13** | 16 | 0 | 5 |
  | 朴素 S | 0 | 0 | 0 | 5 |
  | 朴素 P\|S | 0 | 0 | 1 | 5 |
  | 朴素 S\|P | 0（v1 路径 1） | 0 | 0 | 3 |
  | 鲁棒 Pr | **4** | **17** | 0 | 5 |
  | 鲁棒 Sr | 0 | 0 | 0 | 5 |
  | 鲁棒 Pr\|Sr | **0** | 0 | 0 | 4 |
  | 鲁棒 Sr\|Pr | **0** | 1 | 2 | 3 |

- **路径一致性**：朴素四配置与 `compose_eval.txt` 三项全同，仅 S|P 引用 1→0（1 分抖动；**同 seed 重跑不逐位复现**——训练日志也如此，epoch1 2.69/1.91 vs 中断轮 2.83/2.02；Qwen3 无 dropout，是 GPU 内核非确定性被随机初始化的混沌前期放大。单次运行的几分差距当噪声）。
- **判决：Pr|Sr 0/20、Sr|Pr 0/20——前缀鲁棒训练（本实现）没有让拼接恢复；单任务还掉了 9 分（13→4）。**
- **失败模式变了**：朴素拼接=殖民（一方吞掉另一方）；鲁棒拼接=**崩塌成基座噪声**——复读问题（"如何坚持早起？"）、客服 boilerplate（"关于《员工手册》的更新，我们会在官网第一时间发布"）、英文短句（"A week or two."）、重复循环（"从头到尾"×6）——两个能力都没活下来。
- **Pr 单任务错题签名**：格式 17/17 满分，但 15 道错题条号聚集 **第12条×7、第23条×4、第21条×2**（73%），标题-内容配对是编的（「补卡」（第12条）"年度保养费"）；朴素 P 的 7 道错题条号分散（14×2/3/18/27/2），是"内容对、编号错"。→ 鲁棒版只学到格式、没学到事实（val 0.31 vs 0.08，欠拟合）。这反而是观点一的又一证据。
- **风格量规两把都失效**：v1 标记词对 Sr 判 0/5（实际学会了风格："早起是坚持，不是你懒惰…坚持就是硬撑着"）；v2 结构量规对所有配置 5/5（≤100 字的单句正式回答也满足）。风格侧只能人工读答案，不入图。
- **混杂因素（写文章必须披露）**：①随机初始化 vs 朴素版 TEXT 初始化——13→4 掉的是"前置训练"还是"初始化"分不开；②欠训练：val 0.31 在 epoch 20 还在降；③我的 prefix-robust 前置的是**裸文本**（其他领域问题），不是**另一个软提示的向量**——训练时 Pr 从没见过"前面是软提示"的分布，拼接时却是；④单次运行。
- **可选对照（用户 2026-11-29 选定跑 (a)+(b)，链式后台执行，日志 `tmp/*_xavier.log` / `tmp/*_robust40.log` / `tmp/eval_controls_{a,b}.log`）**：
  - (a) **已跑完（2026-11-29 09:26）**：`scripts/train_softprompt.py` 新增第 7 参 `init=xavier`（覆写 peft TEXT 初始化，与鲁棒脚本同分布 std 0.0395；peft 自带 RANDOM 是 N(0,1) 不可比）→ `output/policy-softprompt-xavier/`，20ep / 1265s / train 0.1555 / **val 0.2215**。评测 → `output/eval_controls_a.txt`：**P-xavier 引用 6/20、格式 17/17；P-xavier|S 0/20；S|P-xavier 0/20**。
    **2×2 读法**：13→4 的 9 分里，**初始化占 7 分（P 13 → P-xavier 6），前置训练占 2 分（6 → Pr 4，单次运行噪声内）**——"保险丝有代价"主要是错的，代价是随机初始化的。**拼接在四种变体下全部 0/20**（TEXT/xavier × 朴素/鲁棒），初始化和鲁棒训练都救不了。P-xavier 错题签名：标题全是合理的制度主题、条号轻度聚集 31×4/32×3（50%），介于 P（内容对编号错、条号分散）和 Pr（条号 12/23 聚集 73%、内容编造）之间。
  - (b) **已跑完（2026-11-29 10:54）**：`train_softprompt_robust.py ... output/policy-softprompt-robust-40 40`，40ep / 5316s / train 0.1068 / **val 0.1274**（ep33 起 val 在 0.13~0.22 震荡、train 已 0.07~0.14）。评测 → `output/eval_controls_b.txt`：**Pr40 引用 14/20、格式 17/17；Pr40|Sr 0/20；Sr|Pr40 0/20**。→ **"欠训练"质疑被消掉：训够了单任务反超 P（14 vs 13），拼接照样 0。**
- **最终 2×2 + 拼接（观点三收口）**：

  | 提示 | 初始化 | epoch | 单任务引用 /20 | 格式 /17 | val | 与风格提示拼接（两序） |
  |---|---|---|---|---|---|---|
  | P | TEXT | 20 | 13 | 16 | 0.080 | 0 / 0 |
  | P-xavier | xavier | 20 | 6 | 17 | 0.222 | 0 / 0 |
  | Pr | xavier+鲁棒 | 20 | 4 | 17 | 0.311 | 0 / 0 |
  | **Pr40** | xavier+鲁棒 | 40 | **14** | 17 | 0.127 | **0 / 0** |

  **结论**：单任务分能从 4 追到 14，拼接 8 个配置（4 对 × 两序）引用分全是 0。**拼接不是组合，是竞赛——总有一方赢、另一方的能力消失。** 前缀鲁棒训练改变的是**谁赢**（朴素 P|S 是政策殖民风格；Pr40|Sr 风格殖民政策，政策题被答成"年假天数，总要付出…这叫人情操"），不改变**有赢家**这件事。Pr40 的 6 道错题签名与 P 相同（内容对、编号错、条号分散），Pr 的"条号 12/23 聚集 + 内容编造"是欠训练签名。
- 配图 `scripts/plot_controls.py` → `output/fig_compose_controls.png`（四提示 × 单任务/拼接两柱）；`fig_compose.png` 标题已改为中性口径。
  - 评测脚本 `scripts/eval_prompts.py <报告> name=W路径[+W路径]...`（import compose_eval2 复用生成/判分路径，报告格式相同）。
- 配图 `scripts/plot_compose.py`（解析报告，不手抄）→ `output/fig_compose.png`（八配置 × 引用/格式两柱，朴素/鲁棒分底色）。
- 工具坑：MSYS bash 里 `taskkill /F` 的 `/F` 会被转成路径 `F:/`，要写 `taskkill //F`。

**原始计划**：

1. 鲁棒训练（约 38+15 分钟，115s/epoch 比朴素慢 1.75 倍属正常：序列更长+手动 embed 路径+前置采样）：
   ```bash
   ./venv/Scripts/python.exe scripts/train_softprompt_robust.py data/company_policy_sft.json data/style_sft.json output/policy-softprompt-robust 20
   ./venv/Scripts/python.exe scripts/train_softprompt_robust.py data/style_sft.json data/company_policy_sft.json output/style-softprompt-robust 30
   ```
2. 八配置组合评测 `scripts/compose_eval2.py`（朴素4+鲁棒4，全手动 inputs_embeds 路径，朴素组数字须与 compose_eval.txt 交叉一致）→ `output/compose_eval2.txt`
3. 判决：CSPD 保险丝（prefix-robust）是否让拼接恢复 → 观点三收口；之后画图 + 决定第 10 篇成文。

## 环境坑（已踩过，别再踩）

1. **python 进程是 Low 完整性级别**——`E:\work\test4` 已整体
   `icacls ... /setintegritylevel (OI)(CI)L`，**不要改回 Medium**，否则 pip/训练全部 Permission denied。
2. **C 盘紧张**，所有 pip 命令必须 `TEMP/TMP=E:\work\test4\tmp`、`PIP_CACHE_DIR=E:\work\test4\pipcache`。
3. **装 llamafactory 会偷换 CPU 版 torch！**（本次事故根因）llamafactory 依赖 `torchaudio`，
   而 `--no-deps` 装 torch 时没有 torchaudio；PyPI 的 CPU 版 torchaudio 2.11.1 硬绑 `torch>=2.11`，
   连带把 torch/torchvision 升级成 CPU 版。
   **正确做法**：三个 cu128 wheel 一起装（`tmp/dl/` 里已有）：
   ```bash
   ./venv/Scripts/python.exe -m pip install --no-deps --force-reinstall \
     tmp/dl/torch-2.9.1+cu128-cp312-cp312-win_amd64.whl \
     tmp/dl/torchvision-0.24.1+cu128-cp312-cp312-win_amd64.whl \
     'tmp/dl/torchaudio-2.9.1+cu128-cp312-cp312-win_amd64.whl'
   ```
   以后**任何** pip 安装后都要复查 `torch.cuda.is_available()`。
4. **下载源**：交大 `mirror.sjtu.edu.cn/pytorch-wheels/cu128/` 单连接 ~6MB/s，首选；
   torch wheel 2862033275 字节 / torchvision 9630268 / torchaudio 2216960，装前用 `python -m zipfile -t` 校验。
5. cu128 索引里 cp312 Windows 的 torch 最高 2.9.1（torchvision 0.24.1 / torchaudio 2.9.1 配套）。
6. 本机显卡是魔改 3070 Laptop + 621.24 改 INF 驱动，依赖 testsigning；nvidia-smi 报错先查
   `bcdedit /enum {current}`。当前驱动正常（07:06 验证过）。

## 实验 B：文本规则表 vs 软提示（2026-12-04，第 12 篇的判分依据）

**问题**：第 10/11 篇证死"组合在权重里"，第 11 篇结尾金句"组合发生在系统里"——本实验测第三条路的边界：规则表（system message 注入文本）能否复现软提示的单任务能力、且拼接不归零。

**装置**：`scripts/eval_rules.py` → `output/eval_rules.txt`（全 14 配置，答案全文在报告里）。判分/生成 import `compose_eval2`（FMT_RE、STYLE_PROBES、rubric v1/v2、greedy、max_new_tokens=150、rp=1.05），唯一差异是注入方式：软提示走 inputs_embeds 前缀，规则表走 system message。政策判分同 `eval_questions.json` 20 题（17 政策 + 3 个"未找到"送分），风格 5 题。
- P 规则表：`data/company_policy.md` 全文（5890 字节）+ 行为规则；v1 弃答不限域 2342 字符 / v2 限定公司域 2398 / v3 +格式真例句 2448 / v4 +3 个 QA 示范 2670。
- S 规则表：`data/rules_style.md`，80 条风格 SFT 人工提炼 5 条（210 字符）。
- v4 示范取自 SFT 第 1/7/4 条（每天几点上班/病假扣钱/旷工），**三个条目均不在评测期望集**（评测要 2,5,6,9,10,11,12,13,15,19,21,22,26,28,29,31,32）——无答案泄漏。

**结果（引用 /格式 / 风格v1）**：
| 配置 | 引用 | 格式 | 风格v1 |
|---|---|---|---|
| base | 0/20 | 0/17 | 4/5（标记词撞运气，量规失效旧账） |
| v1/v2/v3 文本P（只有文档+指令） | 3 / 4 / 4 | **0/17 ×3** | 0/5 |
| **v4 文本P + 3 示范** | **14/20** | **13/17** | 0/5 |
| 软提示 P / Pr40（对照） | 13 / 14 | 16 / 17 | 0/5 |
| 文本S（5 条规则） | 0/20 | 0/17 | **5/5** |
| v4 P\|S | 5/20 | 10/17 | 5/5（风格吞政策：14→5） |
| v4 S\|P | 12/20 | 15/17 | 2/5（政策吞风格：5→2，风格题全答成旷工条引用） |
| 软提示拼接 ×8（对照） | **全 0** | 全 0 | — |

**判决**：
1. **知识侧翻案（v4 是关键对照）**：文档贴脸 3–4/20、格式指令三种写法 0/17；**加 3 个 QA 示范 → 14/20、13/17，追平训练侧**。SFT 和 few-shot 是同一种货币——训练把示范烧进权重，few-shot 把示范贴在输入。原以为"权重买到检索、上下文买不到"是错的，正确版本："上下文装得下知识，货币是示范不是文档；指令教不会格式，示范一教就会"。
2. **行为侧成立**：5 条规则 5/5，不训练、可读可 diff。
3. **拼接：权重判死刑，文本判流放**。权重侧 8 配置引用恒 0（范数=1 的结构性配额，换写法救不了）；文本侧 v4 两侧都有真本事时出现**双向殖民、后贴者赢**（P\|S 14→5、S\|P 5→2），但**输家不归零**（5/20、2/5）。文本空间没有配额物理，只有注意力竞赛。v1–v3 拼接 0–6 分的"不全灭"是低分底子上的假象，v4 才是有效对照。
4. 顺带：规则表里列标记词 → 模型背清单当开头（v1 量规 5/5 是假高分，人工读 v1 P\|S 人设反而更自然）；示范模式也会殖民（S\|P 风格题全引第 4 条）。

**局限（写文章必须挂）**：单次贪心 n=20，±几分是噪声（v2→v3 S\|P 引用 6→0 摆动）；量规两把失效、人工读答案兜底；0.6B 上下文检索能力有限，没测更多示范/更长文档/更大模型；Linger 是二手宣称，本实验测机制不测它的产品。

**过程踩坑（三轮迭代才拿到干净对照）**：v1 弃答规则不限域 → "未找到"殖民 5 道风格题；v2 格式写元模板「原文片段」（第N条）→ 模型学成变体 FMT_RE 全不认（v3 换真例句仍 0/17——指令教不会坐实）；v4 才发现示范是开关。

**文章**：第 12 篇双版 `zhihu-article-12.md` + `wechat-article-12.md`（Frame B：实验为主角，Linger 只作进场动机）。
