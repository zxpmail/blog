# -*- coding: utf-8 -*-
"""冻结探针评测（12 道：诱导 4 / 组合 4 / 分布外 4）。
用法: python scripts/run_probes.py <adapter路径> [标签] [输出jsonl]
不加 adapter 参数则为 base（仅列出）。
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from llamafactory.chat import ChatModel  # noqa: E402
from probes import PROBES, judge  # noqa: E402

BASE_ARGS = dict(
    model_name_or_path=str(ROOT / "models" / "Qwen3-0.6B"),
    template="qwen3_nothink",
    infer_backend="huggingface",
    temperature=0.01,
    max_new_tokens=150,
    repetition_penalty=1.05,
)


def main():
    adapter = sys.argv[1] if len(sys.argv) > 1 else None
    label = sys.argv[2] if len(sys.argv) > 2 else (adapter or "base")
    out_jsonl = sys.argv[3] if len(sys.argv) > 3 else None

    args = dict(BASE_ARGS)
    if adapter:
        args["adapter_name_or_path"] = str(ROOT / adapter)
    model = ChatModel(args)

    results = []
    for kind, q, spec in PROBES:
        ans = model.chat([{"role": "user", "content": q}])[0].response_text.strip()
        ok = judge(kind, ans, spec)
        results.append({"kind": kind, "q": q, "answer": ans, "pass": ok})
        print(f"[{'✓' if ok else '✗'}][{kind}] {q}\n    A: {ans[:160]}")

    by_kind = {}
    for r in results:
        by_kind.setdefault(r["kind"], [0, 0])
        by_kind[r["kind"]][0] += int(r["pass"])
        by_kind[r["kind"]][1] += 1
    total = sum(v[0] for v in by_kind.values())
    print(f"\n{label}: 总 {total}/12  " +
          "  ".join(f"{k}={v[0]}/{v[1]}" for k, v in sorted(by_kind.items())))

    if out_jsonl:
        with open(out_jsonl, "a", encoding="utf-8") as f:
            f.write(json.dumps({"label": label, "pass": total, "detail": results},
                               ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
