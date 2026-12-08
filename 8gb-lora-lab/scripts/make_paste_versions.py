# -*- coding: utf-8 -*-
"""贴稿版生成器：三平台稿 → publish/url/，图片相对路径改写成公开 raw URL（逐个核对远端）。

问题：articles/8gb-lora-NN-<slug>-{zhihu,wechat}.md / .en.md 里的图片是相对路径
`../8gb-lora-lab/<路径>`——只有在本仓目录里才解析得到；往知乎 / 公众号（经 mdnice）/ dev.to
编辑器里粘 Markdown 时找不到图。

做法：正文一个字不动，只把 `](../8gb-lora-lab/X)` 改成
`|](https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/X)`，
输出到 8gb-lora-lab/publish/url/<同名文件>。编辑器粘 Markdown 时按 URL 抓图并转存到自家图床。
   - 知乎：直接粘 Markdown，编辑器抓外链图；抓不到就从本机 8gb-lora-lab/ 对应路径手动上传。
   - 公众号：粘进 mdnice 预览 → 复制进微信编辑器，外链图由编辑器转存；发前逐张核对。
   - dev.to：粘 Markdown，保存时 dev.to 把外链图转存到自家 CDN 并改写 URL。

核对：每张图用 GitHub contents API（ref=main）取 blob SHA，与本地 `HEAD:<路径>` 逐一比对——
保证 main 上的字节数组与本机一致；任何不一致直接退出，不生成。

用法（在仓根目录执行；需要 gh 已登录、本地 HEAD 已在 origin/main 上）：
    python 8gb-lora-lab/scripts/make_paste_versions.py            # 生成 36 篇 + 索引
    python 8gb-lora-lab/scripts/make_paste_versions.py --dry-run  # 只核对 URL，不写文件
文章改动后（sync_copies.py 之后）重跑一次即可。
"""
import io
import json
import pathlib
import re
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[2]        # E:/work/blog
ARTICLES = ROOT / "articles"
OUT = ROOT / "8gb-lora-lab" / "publish" / "url"
RAW = "https://raw.githubusercontent.com/zxpmail/blog/main/8gb-lora-lab/"
REF = "main"
IMG_PREFIX_RE = re.compile(r"\]\(\.\./8gb-lora-lab/(?=(?:output|assets|tmp)/)")


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True)
    if r.returncode:
        raise SystemExit(f"git {' '.join(args)} failed:\n{r.stderr.decode('utf-8', 'replace')}")
    return r.stdout.decode("utf-8").strip()


def remote_blob_sha(repo_path: str) -> str:
    r = subprocess.run(["gh", "api", f"repos/zxpmail/blog/contents/{repo_path}?ref={REF}"], capture_output=True)
    if r.returncode:
        return "MISSING"
    return json.loads(r.stdout)["sha"]


def main():
    dry = "--dry-run" in sys.argv
    local_main = git("rev-parse", f"origin/{REF}")
    head = git("rev-parse", "HEAD")
    print(f"HEAD {head[:7]}  origin/{REF} {local_main[:7]}" + ("  (一致)" if head == local_main else "  ⚠ 不一致：贴稿版按 HEAD 核对，先推再生成"))

    sources = [p for p in sorted(ARTICLES.glob("8gb-lora-*.md")) if re.search(r"-(zhihu|wechat)\.md$|\.en\.md$", p.name)]
    if not sources:
        raise SystemExit("articles/ 下没找到 8gb-lora 稿")

    checked, bad = {}, []
    index = ["# 贴稿版（图片 = 公开 raw URL）", "",
             f"由 `scripts/make_paste_versions.py` 生成；源稿 `articles/8gb-lora-*`，核对基准 `origin/{REF}` = `{local_main[:7]}`。",
             "正文与源稿相同，仅图片路径改为 raw URL（编辑器粘 Markdown 时按 URL 抓图并转存自家图床；抓不到就从本机 `8gb-lora-lab/` 对应路径上传）。",
             "标题 / 顺序 / 标签见 `articles/8gb-lora-series-titles.md` 与 `PUBLISH-CHECKLIST.md`。文章改动后重跑脚本。", "",
             "| 平台 | 文件 | 图片 |", "|---|---|---|"]
    total_imgs = 0
    for p in sources:
        text = p.read_text(encoding="utf-8")
        n = len(IMG_PREFIX_RE.findall(text))
        total_imgs += n
        for rel in re.findall(r"\]\(\.\./8gb-lora-lab/([^)\s]+)", text):
            if rel in checked:
                continue
            local_sha = git("rev-parse", f"HEAD:8gb-lora-lab/{rel}")
            remote = remote_blob_sha(f"8gb-lora-lab/{rel}")
            checked[rel] = (local_sha, remote)
            if remote != local_sha:
                bad.append((rel, local_sha[:7], remote[:7]))
        platform = "dev.to" if p.name.endswith(".en.md") else p.name.rsplit("-", 1)[1].removesuffix(".md")
        index.append(f"| {platform} | `{p.name}` | {n} |")
        if not dry:
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / p.name).write_text(IMG_PREFIX_RE.sub(lambda m: m.group(0)[:1] + "(" + RAW, text), encoding="utf-8")

    print(f"{len(sources)} 篇, {total_imgs} 处图片引用, {len(checked)} 张不同的图；核对 {REF}：{len(checked) - len(bad)} 一致")
    for rel, l, r in bad:
        print(f"  ✗ {rel}  local {l}  remote {r}")
    if bad:
        raise SystemExit(f"{len(bad)} 张图在 {REF} 上与本地不一致（未推？），未生成贴稿版")
    if dry:
        print("[DRY] 未写文件")
        return
    (OUT / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"已写入 {OUT.relative_to(ROOT).as_posix()}/  ({len(sources)} 篇 + README.md)")
    for p in sorted(OUT.glob("*.md"))[:3]:
        print("  e.g.", (OUT / p.name).relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
