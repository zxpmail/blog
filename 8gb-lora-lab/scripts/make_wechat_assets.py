# -*- coding: utf-8 -*-
"""公众号版图片资产：第三节课代码块 -> 图片，第五节全家桶 -> 卡片图。

本机没有浏览器自动化依赖，用 Edge headless 直接渲染本地 HTML 截图。
宽度按公众号正文的 ~750px 设计，2x 缩放保清晰度。
产物：assets/wechat/*.png（HTML 源文件留在同目录，可重新生成）。
"""
import os
import subprocess
import sys

from PIL import Image

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "wechat")
PROFILE = os.path.join(OUT, "_edge_profile")
os.makedirs(OUT, exist_ok=True)

CODE_CSS = """
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #1e222a; }
.wrap { padding: 22px 26px 24px; }
.bar { display: flex; align-items: center; gap: 8px; margin-bottom: 14px; }
.dot { width: 10px; height: 10px; border-radius: 50%; }
.red { background: #ff5f57; } .yel { background: #febc2e; } .grn { background: #28c840; }
.tag { margin-left: 8px; color: #8b94a6; font: 13px Consolas, 'Microsoft YaHei', monospace; }
pre { color: #e7e9ee; font: 17px/26px Consolas, 'Microsoft YaHei', monospace; white-space: pre; }
.k { color: #9cdcfe; } .s { color: #e8b86d; } .c { color: #77b07a; }
"""

CARD_CSS = """
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background: #ffffff; padding: 18px; }
.card { background: linear-gradient(180deg, #fbf8f0 0%, #f5eedd 100%);
        border: 1px solid #e9dfc8; border-radius: 18px; padding: 32px 34px;
        box-shadow: 0 2px 14px rgba(120, 95, 40, .10); }
.title { font: 700 26px/1.3 'Microsoft YaHei', sans-serif; color: #3a2f1c;
         padding-left: 14px; border-left: 6px solid #c9862f; margin-bottom: 22px; }
ul { list-style: none; }
li { font: 18.5px/1.7 'Microsoft YaHei', sans-serif; color: #3d3526; margin: 9px 0; }
b { color: #9a5f1c; }
.quote { margin-top: 22px; padding-top: 16px; border-top: 1px dashed #d8c9a6;
         font: 16.5px/1.6 'Microsoft YaHei', sans-serif; color: #7a6a4c; }
"""


def code_html(tag: str, lines: list) -> str:
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>{CODE_CSS}</style></head>
<body><div class="wrap">
  <div class="bar">
    <div class="dot red"></div><div class="dot yel"></div><div class="dot grn"></div>
    <div class="tag"><b>{tag}</b></div>
  </div>
  <pre>{chr(10).join(lines)}</pre>
</div></body></html>"""


def card_html() -> str:
    items = [
        ("预训练", "上完小学，认识字、会说人话，但不会干活"),
        ("SFT（监督微调）", "岗前培训，照着标准答案练话术"),
        ("LoRA", "培训时不动本人身体，只在体外挂一个可拆卸技能包，80MB，随时拔插"),
        ("量化", "把体重数据换个更糙的格式存着，1.2GB 压到 400MB。不是减肥，是压缩"),
        ("QLoRA", "糙着存体重 + 精修技能包，小显存的救命稻草（但 0.6B 用不上）"),
        ("RM / PPO", "请个老师打分，再让模型照着分数自己练"),
        ("DPO", "嫌上面麻烦，直接把\"好答案\"和\"差答案\"成对喂进去让它自己悟。省显存省事，个人玩家首选"),
    ]
    lis = "\n".join(f"    <li><b>{name}</b> = {desc}</li>" for name, desc in items)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>{CARD_CSS}</style></head>
<body><div class="card">
  <div class="title">微调全家桶（大白话版）</div>
  <ul>
{lis}
  </ul>
  <div class="quote">预训练学会说话，SFT 学会听话，偏好对齐学会招人喜欢。</div>
</div></body></html>"""


def trim_bottom(png_path: str, bg: tuple, pad_css: int, scale: int = 2) -> None:
    """截掉底部空白（背景色），保留 pad_css 的设计留白。"""
    im = Image.open(png_path).convert("RGB")
    w, h = im.size
    px = im.load()
    maxy = 0
    for y in range(h - 1, -1, -1):
        for x in range(0, w, 3):
            r, g, b = px[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 24:
                maxy = y
                break
        if maxy:
            break
    new_h = min(h, maxy + pad_css * scale + 2)
    if new_h < h:
        im.crop((0, 0, w, new_h)).save(png_path)


def shot(name: str, html: str, width: int, bg: tuple, pad_css: int) -> str:
    """高窗口渲染（短窗口下 Edge 会少画内容），再裁底。"""
    html_path = os.path.join(OUT, f"{name}.html")
    png_path = os.path.join(OUT, f"{name}.png")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)
    cmd = [
        EDGE, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
        "--no-first-run", "--no-default-browser-check",
        "--disable-extensions", "--disable-background-networking",
        "--disable-component-update",
        "--force-device-scale-factor=2",
        f"--window-size={width},1500",
        f"--user-data-dir={PROFILE}",
        f"--screenshot={png_path}",
        "file:///" + html_path.replace("\\", "/"),
    ]
    r = subprocess.run(cmd, capture_output=True, timeout=120)
    if not os.path.exists(png_path) or os.path.getsize(png_path) < 2000:
        print(f"[FAIL] {name}: rc={r.returncode}\n{r.stderr.decode('utf-8', 'ignore')[-800:]}")
        return ""
    trim_bottom(png_path, bg, pad_css)
    print(f"[OK] {name}.png {os.path.getsize(png_path)//1024} KB")
    return png_path


if __name__ == "__main__":
    json_lines = [
        "{",
        '  <span class="k">"instruction"</span>: <span class="s">"入职两年，年假几天？"</span>,',
        '  <span class="k">"input"</span>: <span class="s">""</span>,',
        '  <span class="k">"output"</span>: <span class="s">"根据《员工手册》「年假」（第6条），入职满1年不满5年5天……"</span>',
        "}",
    ]
    train_lines = [
        '<span class="c"># 冒烟：先跑 20 步，确认链路</span>',
        "./train.sh max_steps=20",
        "",
        '<span class="c"># 正式：180 步（6 epoch）</span>',
        "./train-policy.sh",
    ]
    yaml_lines = [
        "stage: sft",
        "finetuning_type: lora",
        "lora_rank: 32",
        "lora_alpha: 64",
        "lora_target: all",
        'template: qwen3_nothink     <span class="c"># Qwen3 不想要 &lt;think&gt; 就加 _nothink</span>',
        "cutoff_len: 512",
        "per_device_train_batch_size: 2",
        "gradient_accumulation_steps: 4",
        "gradient_checkpointing: true",
        "bf16: true",
        "learning_rate: 1.0e-4",
        "num_train_epochs: 6.0",
    ]
    W = 780
    shot("code-json", code_html("dataset_sample.json", json_lines), W, (30, 34, 42), 24)
    shot("code-train", code_html("train.sh", train_lines), W, (30, 34, 42), 24)
    shot("code-yaml", code_html("company-policy-lora.yaml", yaml_lines), W, (30, 34, 42), 24)
    shot("card-quanjiaotong", card_html(), 790, (255, 255, 255), 26)
    print("done ->", OUT)
