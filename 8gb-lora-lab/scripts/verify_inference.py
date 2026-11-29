# -*- coding: utf-8 -*-
"""推理验证 LoRA：
1) ChatModel + adapter 直接对话（3 道代表题：边界/设备/拒答）
2) peft merge_and_unload 合并成独立模型 → 单独加载复问同一题，验证合并等价
用法：python scripts/verify_inference.py [adapter路径] [合并输出目录]
"""
import pathlib
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = pathlib.Path(__file__).resolve().parents[1]
ADAPTER = str(sys.argv[1]) if len(sys.argv) > 1 else str(ROOT / "output" / "company-policy-lora-fix2")
MERGED = str(sys.argv[2]) if len(sys.argv) > 2 else str(ROOT / "output" / "merged-policy-model")
BASE = str(ROOT / "models" / "Qwen3-0.6B")

QUESTIONS = [
    "早上9点40到公司算迟到吗？",   # 边界 → 第2条
    "能在公司电脑上装游戏吗？",     # 设备 → 第26条
    "有没有免费下午茶？",           # 制度外 → 拒答
]

from llamafactory.chat import ChatModel  # noqa: E402


def chat_with_adapter() -> dict:
    model = ChatModel(dict(
        model_name_or_path=BASE,
        adapter_name_or_path=ADAPTER,
        template="qwen3_nothink",
        infer_backend="huggingface",
        temperature=0.01,
        max_new_tokens=150,
        repetition_penalty=1.05,
    ))
    out = {}
    for q in QUESTIONS:
        out[q] = model.chat([{"role": "user", "content": q}])[0].response_text.strip()
    del model
    torch.cuda.empty_cache()
    return out


def merge_and_save() -> None:
    tok = AutoTokenizer.from_pretrained(BASE, trust_remote_code=True)
    base = AutoModelForCausalLM.from_pretrained(
        BASE, torch_dtype=torch.bfloat16, device_map="cpu", trust_remote_code=True)
    from peft import PeftModel
    pm = PeftModel.from_pretrained(base, ADAPTER)
    merged = pm.merge_and_unload()
    merged.save_pretrained(MERGED, safe_serialization=True)
    tok.save_pretrained(MERGED)
    print(f"[OK] 合并模型已保存: {MERGED}")


def chat_merged() -> dict:
    tok = AutoTokenizer.from_pretrained(MERGED, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        MERGED, torch_dtype=torch.bfloat16, device_map="auto", trust_remote_code=True)
    out = {}
    for q in QUESTIONS:
        # 与 ChatModel 的 qwen3_nothink 模板一致：套 chat template 再生成
        prompt = tok.apply_chat_template(
            [{"role": "user", "content": q}],
            tokenize=False, add_generation_prompt=True, enable_thinking=False)
        inputs = tok(prompt, return_tensors="pt").to(model.device)
        gen = model.generate(**inputs, max_new_tokens=150, do_sample=False,
                             temperature=None, top_p=None, top_k=None,
                             repetition_penalty=1.05)
        out[q] = tok.decode(gen[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    del model
    torch.cuda.empty_cache()
    return out


def main() -> None:
    print(f"adapter: {ADAPTER}\n")
    a = chat_with_adapter()
    print("===== adapter 直接对话 =====")
    for q, ans in a.items():
        print(f"Q: {q}\nA: {ans}\n")

    print("===== 合并 =====")
    merge_and_save()

    b = chat_merged()
    print("===== 合并后模型单独对话 =====")
    # 语义判据：与 eval 同款（第N条 / 未找到），比跨管线字符串相等更稳
    expect = {QUESTIONS[0]: "第2条", QUESTIONS[1]: "第26条", QUESTIONS[2]: "未找到"}
    all_ok = True
    for q, ans in b.items():
        want = expect[q]
        ok = want in ans
        exact = "字面一致" if ans == a[q] else "措辞不同"
        all_ok &= ok and (want in a[q])
        print(f"Q: {q}\nA: {ans}\n   [{want} 命中={ok}；与 adapter {exact}]")

    print(f"\n结论: adapter 可用（{sum(w in a[q] for q, w in expect.items())}/3 命中）；"
          f"合并模型 {sum(w in b[q] for q, w in expect.items())}/3 命中 → "
          f"{'合并验证通过' if all_ok else '存在差异，需人工查看'}")


if __name__ == "__main__":
    main()
