置顶：正文承诺的四样东西，都在公开仓 8gb-lora-lab/ 目录下（分支 `cursor/xiao-man-epistemic-distance-reply`，main 还没合并）：

- **三道闸的断言代码**（去重 / 归一化+近重复防泄露 / 负样本）：`scripts/build_dataset.py` → https://github.com/zxpmail/blog/blob/cursor/xiao-man-epistemic-distance-reply/8gb-lora-lab/scripts/build_dataset.py
- **12 道冻结探针 + 跑法**：`scripts/probes.py`、`scripts/run_probes.py` → https://github.com/zxpmail/blog/blob/cursor/xiao-man-epistemic-distance-reply/8gb-lora-lab/scripts/probes.py
- **eval loss 按 token 角色拆分（format / fact）**：`scripts/loss_split.py` → https://github.com/zxpmail/blog/blob/cursor/xiao-man-epistemic-distance-reply/8gb-lora-lab/scripts/loss_split.py
- **30 轮对照 yaml + checkpoint 级探针回调**：`company-policy-lora-overfit-ckpt.yaml` → https://github.com/zxpmail/blog/blob/cursor/xiao-man-epistemic-distance-reply/8gb-lora-lab/company-policy-lora-overfit-ckpt.yaml

全部数字的来源日志在 `output/`（`overfit_train.log`、`loss_split_*.log`、`exact_match_*.log`、`probe_curve.jsonl`）。环境：RTX 3070 Laptop 8GB（魔改）、torch 2.9.1+cu128、LLaMA-Factory 0.9.5、Qwen3-0.6B + LoRA r=32。

有问题评论区说，我看到就回。