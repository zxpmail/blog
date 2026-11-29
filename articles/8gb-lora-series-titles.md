# 8GB LoRA 系列 · 三平台标题表（发布时照抄）

系列目录：`8gb-lora-lab/`（脚本、报告、配图）。知乎/公众号稿文件名 `<slug>-zhihu.md` / `<slug>-wechat.md`，dev.to 稿 `<slug>.en.md`（frontmatter `published: false`，发布时手动置 true）。

| # | 知乎标题 | 公众号标题 | dev.to title | slug |
|---|---|---|---|---|
| 1 | 800 块的魔改显卡，29 秒跑通了一次大模型微调 | 我的大模型微调成果，是一个 80MB 的文件 | 29 Seconds to a Fine-Tune: What an 800-Yuan GPU Can Actually Do | `8gb-lora-01-first-finetune-29s` |
| 2 | 我故意把模型训坏了：loss 降到 0.00016，评测分数反而涨了 | 我以为教会了它答题，其实它学会了编 | I Trained My Model on Purpose Until It Broke — and Every Metric Said 'Fine' | `8gb-lora-02-overfit-on-purpose` |
| 3 | 8GB 显卡能跑多大模型？三个模型、同一道题，我把账量给你看 | 8B 是 8GB 显卡的天花板：三个模型的推理实测 | How Big a Model Fits on 8GB? Three Models, One Question, and the Arithmetic | `8gb-lora-03-how-big-a-model-fits-8gb` |
| 4 | 没有 nvcc 也能写 CUDA 算子：从 37 到 83 | 装不上 CUDA Toolkit，我还是把算子写到了天花板 | CUDA Kernels Without nvcc: From 37 to 83 tok/s | `8gb-lora-04-cuda-kernels-without-nvcc` |
| 5 | 少搬：量化把 8B 砍到 5GB，MoE 再砍 75%——但红利要内核来兑现 | 压得下，解得动吗？——8GB 卡上的量化与 MoE 实测 | Move Fewer Bytes: Quantization and MoE on an 8GB Card — But the Kernel Has to Deliver | `8gb-lora-05-quant-and-moe-kernels` |
| 6 | 26B 进 8GB：一次 64GB 内存的模拟实验 | 26B 进 8GB：一次 64GB 内存的模拟实验 | Fitting 26B Into 8GB: A 64GB-RAM Simulation | `8gb-lora-06-26b-moe-in-8gb` |
| 7 | 我给 MoE 修了个训练场：路由塌缩、均衡税和相互反馈 | 我给 MoE 修了个训练场：路由塌缩、均衡税和相互反馈 | I Built a Training Ground for MoE: Routing Collapse, the Balance Tax, and Feedback | `8gb-lora-07-moe-training-playground` |
| 8 | 找得到，选不出：16 道应用题，把"背下来"和"学会"量出了分界线 | 18/20 之后：一道题测出它"找得到"但"用不上" | It Finds the Clause but Can't Use It: 16 Application Questions | `8gb-lora-08-finds-but-cannot-apply` |
| 9 | 20 张图片教模型认你家猫：它本来就会看，缺的是叫出名字 | 基线 50/60：我以为要从零教它认猫，结果它本来就会看 | Twenty Photos to Teach a Model Your Cat: It Could Already See | `8gb-lora-09-twenty-cat-photos` |
| 10 | 拼接不是组合，是竞赛：软提示单任务 14/20，拼起来 8 个配置全是 0 | 14/20 的软提示，拼起来全是 0：拼接不是组合，是竞赛 | Concatenation Is Not Composition, It's a Contest: Soft Prompts Score 14/20 Alone and 0 in Every Combination | `8gb-lora-10-concatenation-is-a-contest` |
| 11 | 权重相加也不是组合：能力住在 0.9~1 倍的窄窗里，而配额只有 1 | 0.9+0.9>1：两个单独都能用的 LoRA，为什么加不出一个都能用的模型 | Weight Addition Isn't Composition Either: Each Ability Lives in a 0.9–1× Window, and There's Only One Share | `8gb-lora-11-weight-addition-window` |

## 发布顺序与注意事项

- 按顺序 1→11 发；第 10、11 篇连着发（间隔 ≤ 一周）
- 公众号稿的图在 `8gb-lora-lab/assets/wechat/`、`8gb-lora-lab/output/`、`8gb-lora-lab/tmp/moe_lab/`，发布时下载再上传；Markdown 表格需在编辑器里转微信表格
- 第 1 篇已发布（知乎）；仓库里的 `8gb-lora-01-*` 是存档
- 完整发布清单见 `8gb-lora-lab/PUBLISH-CHECKLIST.md`
