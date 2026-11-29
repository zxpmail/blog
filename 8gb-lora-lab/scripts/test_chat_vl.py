# -*- coding: utf-8 -*-
"""VL 部署测试：用 LLaMA-Factory ChatModel 加载 基座 / 基座+LoRA（Qwen2.5-VL），
对 cat_breed_eval.json 的留出图跑品种识别 + 特征描述，对比并生成报告。

用法：test_chat_vl.py [adapter路径] [报告输出路径]
判分：多分类按互斥键表「首个匹配」判预测；特征题答案含任一关键词即命中。
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

from llamafactory.chat import ChatModel  # noqa: E402
from llamafactory.extras.misc import torch_gc  # noqa: E402

ADAPTER = str(sys.argv[1]) if len(sys.argv) > 1 else str(ROOT / "output" / "qwen25vl-cat-lora")

BASE_ARGS = dict(
    model_name_or_path=str(ROOT / "models" / "Qwen2.5-VL-3B-Instruct"),
    template="qwen2_vl",
    infer_backend="huggingface",
    temperature=0.01,
    max_new_tokens=64,
    repetition_penalty=1.05,
)

# 与 build_dataset_vl.py 的 SCORE_KEYS 保持一致（判分键表）
BREED_KEYS = {
    "英短": ["英短", "英国短毛", "British Shorthair", "British"],
    "孟加拉豹猫": ["孟加拉", "豹猫", "Bengal"],
    "俄罗斯蓝猫": ["俄罗斯蓝", "俄蓝", "Russian Blue", "Russian"],
}


def build(adapter: str | None = None) -> ChatModel:
    args = dict(BASE_ARGS)
    if adapter:
        args["adapter_name_or_path"] = adapter
    return ChatModel(args)


def ask(model: ChatModel, question: str, image: str) -> str:
    # hf_engine 在无占位符时自动补 <image>，不要手插
    res = model.chat(
        [{"role": "user", "content": question}],
        images=[str(ROOT / "data" / image)],
    )
    return res[0].response_text.strip()


def first_match_breed(ans: str) -> str | None:
    """在答案里找出现位置最早的品种键 → 预测品种；无匹配返回 None。"""
    best_breed, best_pos = None, None
    for breed, keys in BREED_KEYS.items():
        for k in keys:
            pos = ans.find(k)
            if pos != -1 and (best_pos is None or pos < best_pos):
                best_breed, best_pos = breed, pos
    return best_breed


def score(model: ChatModel, evals: list) -> tuple[int, int, int, list]:
    """返回 (多分类命中, 特征命中, 总项数, 明细行)。"""
    multi_hit = feat_hit = multi_n = feat_n = 0
    lines = []
    for item in evals:
        ans = ask(model, item["question"], item["image"])
        if item["kind"] == "multiclass":
            multi_n += 1
            pred = first_match_breed(ans)
            ok = pred == item["expect_breed"]
            multi_hit += int(ok)
            mark = "✓" if ok else "✗"
            lines.append(f"[{mark}] {pathlib.Path(item['image']).name} | Q: {item['question']}\n"
                         f"    期望: {item['expect_breed']}  预测: {pred}  A: {ans}\n")
        else:
            feat_n += 1
            ok = any(k in ans for k in item["accept_keys"])
            feat_hit += int(ok)
            mark = "✓" if ok else "✗"
            lines.append(f"[{mark}] {pathlib.Path(item['image']).name} | Q: {item['question']}\n"
                         f"    A: {ans}\n")
    return multi_hit, feat_hit, multi_n + feat_n, lines


def main() -> None:
    evals = json.loads((ROOT / "data" / "cat_breed_eval.json").read_text(encoding="utf-8"))
    n_multi = sum(1 for e in evals if e["kind"] == "multiclass")
    n_feat = len(evals) - n_multi

    print("加载基座模型...", flush=True)
    base = build()
    print(f"基座评测中（{len(evals)} 项）...", flush=True)
    mb, fb, _, lb = score(base, evals)
    del base
    torch_gc()

    print("加载 LoRA 微调模型...", flush=True)
    tuned = build(ADAPTER)
    print(f"微调评测中（{len(evals)} 项）...", flush=True)
    mt, ft, _, lt = score(tuned, evals)

    report = [
        f"评测 {len(evals)} 项（{n_multi} 多分类 = 30 张留出图 × 2 问法 + {n_feat} 特征题）",
        f"基座：多分类 {mb}/{n_multi}   特征 {fb}/{n_feat}",
        f"微调：多分类 {mt}/{n_multi}   特征 {ft}/{n_feat}",
        "",
        "========== 微调模型回答 ==========",
        *lt,
        "========== 基座模型回答 ==========",
        *lb,
    ]
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output" / "eval_vl_results.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report[:4]))
    print(f"报告已保存: {out}")


if __name__ == "__main__":
    sys.exit(main())
