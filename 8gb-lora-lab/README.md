# Qwen3-0.6B LoRA 微调环境（RTX 3070 Laptop 8GB）

## 环境概况

| 项 | 值 |
|---|---|
| Python | 3.12.10（venv 位于 `venv/`） |
| PyTorch | 2.x + cu128（sm_86，支持 bf16） |
| 训练框架 | LLaMA-Factory（`llamafactory-cli`） |
| 基座模型 | Qwen3-0.6B → `models/Qwen3-0.6B/` |
| GPU | RTX 3070 Laptop 8GB |

## 目录结构

```
test4/
├── venv/                    # Python 虚拟环境
├── models/Qwen3-0.6B/       # 基座模型（ModelScope 下载）
├── data/
│   ├── demo_sft.json        # 示例数据集（alpaca 格式，30 条）
│   └── dataset_info.json    # 数据集注册
├── qwen3-0.6b-lora.yaml     # 训练配置
├── output/qwen3-0.6b-lora/  # LoRA 权重输出目录
├── train.bat                # 双击启动训练（命令提示符）
└── train.sh                 # bash 启动训练
```

## 用法

训练：

```
train.bat
```

或者 bash：

```bash
./train.sh
```

只跑 20 步验证（冒烟测试）：

```bash
./train.sh max_steps=20
```

训练完对话测试：

```bash
venv/Scripts/llamafactory-cli.exe chat \
  --model_name_or_path models/Qwen3-0.6B \
  --adapter_name_or_path output/qwen3-0.6b-lora \
  --template qwen3
```

## 换成自己的数据

1. 准备 alpaca 格式 JSON（字段 `instruction` / `input` / `output`，可选 `system`），放到 `data/` 下。
2. 在 `data/dataset_info.json` 里注册新数据集名。
3. 修改 `qwen3-0.6b-lora.yaml` 中 `dataset:` 一行。

也可以用 sharegpt 格式；详见 LLaMA-Factory 文档的 data 章节。

## 8GB 显存调参备忘

- 当前配置：LoRA r=16、batch 2、梯度累积 4、cutoff_len 1024、梯度检查点开、bf16——显存占用约 4~5GB，留有余量。
- 显存不够（OOM）：先降 `cutoff_len` 到 512，再降 batch 到 1，或者 LoRA r 降到 8。
- 想更快：batch 提到 4（如果显存还有余量）、`preprocessing_num_workers` 保持 8。
- 0.6B 模型没必要 QLoRA 4bit，LoRA 已足够省显存。

## 本机特有问题

- **显卡驱动**：本机是魔改 3070 Laptop + 621.24 改 INF 驱动，依赖 `bcdedit testsigning on`。若 `nvidia-smi` 失败 / 设备管理器代码 52，先查测试模式是否被安全软件关闭（详见 `~/.claude/projects/E--work-test4/memory/` 里的记录）。
- **完整性级别**：本目录被标记为 Low 完整性，Windows 的 Python 进程才能写入（会话本身的限制），不要随意用 icacls 改回去。
- 临时目录：pip/训练临时文件放在 `tmp/`（已通过 train.bat / train.sh 设置 TEMP）。
