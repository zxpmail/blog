# -*- coding: utf-8 -*-
"""6 判据二：对 overfit-ckpt 训练产出的每个 checkpoint 跑 12 道冻结探针。
用法: python scripts/probe_curve.py
输出: output/probe_curve.jsonl（每行一个 checkpoint 的 {epoch, pass, detail}）
"""
import json
import pathlib
import re
import sys

from llamafactory.chat import ChatModel
from llamafactory.extras.misc import torch_gc

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from probes import PROBES, judge  # noqa: E402

CKPT_ROOT = ROOT / "output" / "company-policy-lora-overfit-ckpt"
OUT = ROOT / "output" / "probe_curve.jsonl"

BASE_ARGS = dict(
    model_name_or_path=str(ROOT / "models" / "Qwen3-0.6B"),
    template="qwen3_nothink",
    infer_backend="huggingface",
    temperature=0.01,
    max_new_tokens=150,
    repetition_penalty=1.05,
)


def main():
    ckpts = sorted(
        [p for p in CKPT_ROOT.glob("checkpoint-*") if p.is_dir()],
        key=lambda p: int(re.search(r"checkpoint-(\d+)", p.name).group(1)),
    )
    if not ckpts:
        raise SystemExit(f"没有找到 checkpoint: {CKPT_ROOT}")
    if OUT.exists():
        OUT.unlink()

    for ckpt in ckpts:
        step = int(re.search(r"checkpoint-(\d+)", ckpt.name).group(1))
        model = ChatModel({**BASE_ARGS, "adapter_name_or_path": str(ckpt)})
        passed, detail = 0, []
        for kind, q, spec in PROBES:
            ans = model.chat([{"role": "user", "content": q}])[0].response_text.strip()
            ok = judge(kind, ans, spec)
            passed += int(ok)
            detail.append({"kind": kind, "pass": ok})
        epoch = round(step / 30, 2)
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps({"step": step, "epoch": epoch, "pass": passed,
                                "total": len(PROBES)}, ensure_ascii=False) + "\n")
        print(f"checkpoint-{step} (epoch {epoch}): probe_pass={passed}/12", flush=True)
        del model
        torch_gc()


if __name__ == "__main__":
    main()
