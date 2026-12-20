# -*- coding: utf-8 -*-
"""
dev.to 封面生成器 —— 8GB LoRA 系列 14 张，1000×420（dev.to 推荐比例 2.39:1）

版式（系列统一）：左侧橙色竖条 + 系列标签「FINE-TUNING ON AN 800-YUAN GPU · PART NN」
+ 短标题（Segoe UI Bold，自动换行）+ 右侧关键数字（自动缩放适配）+ 数字下一行说明
+ 底部「Measured on an RTX 3070 Laptop · 8 GB VRAM」。

用法：
  E:/work/test4/venv/Scripts/python.exe scripts/make_devto_covers.py
  → assets/devto/cover-NN.png（覆盖写）

改数字/标题只改下面 COVER_SPECS；改版式改 draw_cover()。
字体：Windows 自带 Segoe UI（C:/Windows/Fonts/segoeuib.ttf / seguisb.ttf / segoeui.ttf）。
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "devto"
FONTS = Path("C:/Windows/Fonts")
W, H = 1000, 420
BG, FG, MUTED, DIM, ACCENT = "#0f172a", "#f8fafc", "#cbd5e1", "#94a3b8", "#fb923c"

SERIES = "FINE-TUNING ON AN 800-YUAN GPU"
FOOTER = "Measured on an RTX 3070 Laptop · 8 GB VRAM"

# (短标题, 关键数字, 数字说明)  —— 数字全部来自各篇正文，改数字先改正文
COVER_SPECS = [
    ("29 Seconds to a Fine-Tune",              "29 s",           "to connect the pipeline\n8 min to train → 18/20"),
    ("Trained It on Purpose Until It Broke",   "0.00016",        "train loss — and every\nmetric said “fine”"),
    ("How Big a Model Fits on 8 GB?",          "264 → 67",       "tok/s · 0.5B vs 8B\non the same card"),
    ("CUDA Kernels Without nvcc",              "37 → 83",        "tok/s · same kernel,\nwritten without a toolkit"),
    ("Move Fewer Bytes: Quantization & MoE",   "6.4× → 3.1×",    "bytes cut → speed gained\nat q4 · the kernel decides"),
    ("Fitting 26B Into 8 GB",                  "475 → 13",       "tok/s · VRAM → RAM → SSD\non a 64 GB machine"),
    ("A Training Ground for MoE",              "0.982 / 0.926",  "routing entropy · same base,\ntwo training paths"),
    ("Finds the Clause, Can't Use It",         "15 → 10",        "of 16 · cites the clause\n→ applies it"),
    ("Twenty Photos to Teach a Model Your Cat","50 → 55",        "of 60 · the base model\nalready knew"),
    ("Concatenation Is a Contest, Not a Composition", "14 → 0",  "of 20 · soft prompt alone\n→ concatenated"),
    ("Weight Addition Isn't Composition Either", "0.9 + 0.9 > 1", "each ability needs 0.9×;\nthe share is 1"),
    ("Handbook or Examples in the Prompt?",     "4 → 14",         "of 20 · same handbook,\nplus 3 examples"),
    ("Written for the Base Model",               "+14 → -9",       "of 20 · the same rule list,\nbase vs fine-tuned"),
    ("A Mini RSI Loop on 0.6B",                 "+23 → +9",       "dev vs test · 15 candidates,\nfew-shot rejected"),
]


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_font(draw, text, name, start, min_size, max_w):
    size = start
    while size > min_size and draw.textlength(text, font=font(name, size)) > max_w:
        size -= 2
    return font(name, size)


def draw_cover(idx, title, number, caption, path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # 左侧橙色竖条 + 顶部一条细线呼应
    d.rectangle([0, 0, 8, H], fill=ACCENT)
    d.rectangle([48, 36, 48 + 56, 39], fill=ACCENT)
    # 系列标签
    f_label = font("seguisb.ttf", 19)
    d.text((48, 50), f"{SERIES}   ·   PART {idx:02d}", font=f_label, fill=MUTED)
    # 短标题（最多 3 行，自动缩放到能放下）
    size = 50
    while True:
        f_title = font("segoeuib.ttf", size)
        lines = wrap(d, title, f_title, 520)
        if len(lines) <= 3 or size <= 34:
            break
        size -= 2
    y = 92
    for ln in lines:
        d.text((48, y), ln, font=f_title, fill=FG); y += size + 10
    # 右侧关键数字（右对齐，自动缩放到 ≤ 350px，给标题留足间距）
    f_num = fit_font(d, number, "segoeuib.ttf", 92, 36, 350)
    nw = d.textlength(number, font=f_num)
    d.text((952 - nw, 118), number, font=f_num, fill=ACCENT)
    # 数字说明（右对齐两行）
    f_cap = font("segoeui.ttf", 20)
    cy = 118 + 92 + 10
    for ln in caption.split("\n"):
        cw = d.textlength(ln, font=f_cap)
        d.text((952 - cw, cy), ln, font=f_cap, fill=MUTED); cy += 28
    # 底部可信度行
    d.text((48, H - 44), FOOTER, font=font("segoeui.ttf", 17), fill=DIM)
    img.save(path, "PNG", optimize=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for i, (title, number, caption) in enumerate(COVER_SPECS, 1):
        p = OUT / f"cover-{i:02d}.png"
        draw_cover(i, title, number, caption, p)
        print(f"cover-{i:02d}.png  {Image.open(p).size}  {p.stat().st_size//1024} KB  {number}")
    print(f"\n{len(COVER_SPECS)} covers → {OUT}")


if __name__ == "__main__":
    main()
