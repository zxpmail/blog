#!/usr/bin/env bash
# 在 bash 中启动猫品种 VL LoRA 微调（等价于双击 train-cat.bat）
cd "$(dirname "$0")" || exit 1
export TEMP='E:\work\test4\tmp'
export TMP='E:\work\test4\tmp'
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
exec ./venv/Scripts/llamafactory-cli.exe train qwen25vl-cat-lora.yaml "$@"
