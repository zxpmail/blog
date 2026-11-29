#!/usr/bin/env bash
# 在 bash 中启动 Qwen3-0.6B LoRA 微调（等价于双击 train.bat）
cd "$(dirname "$0")" || exit 1
export TEMP='E:\work\test4\tmp'
export TMP='E:\work\test4\tmp'
exec ./venv/Scripts/llamafactory-cli.exe train qwen3-0.6b-lora.yaml "$@"
