@echo off
rem 猫品种 VL LoRA 微调（双击启动）
cd /d %~dp0
set TEMP=E:\work\test4\tmp
set TMP=E:\work\test4\tmp
set HF_HUB_OFFLINE=0
set MODELSCOPE_CACHE=E:\work\test4\ms_cache
set PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
.\venv\Scripts\llamafactory-cli.exe train qwen25vl-cat-lora.yaml %*
pause
