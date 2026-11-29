@echo off
chcp 65001 >nul
cd /d %~dp0
set TEMP=E:\work\test4\tmp
set TMP=E:\work\test4\tmp
set HF_HUB_OFFLINE=0
set MODELSCOPE_CACHE=E:\work\test4\ms_cache

venv\Scripts\llamafactory-cli.exe train company-policy-lora.yaml %*

pause
