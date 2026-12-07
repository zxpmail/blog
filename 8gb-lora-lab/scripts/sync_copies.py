# -*- coding: utf-8 -*-
"""三副本同步：test4（源头）→ blog（公开仓）/ notes（私有仓）。

口径（RESUME.md「副本」节 + 两仓 CONTEXT.md）——改正文先改 test4，再跑本脚本：
  1) blog 稿   articles/8gb-lora-NN-<slug>-{zhihu,wechat}.md
               = test4 源稿去掉文末「发布前 checklist」整节，图片路径加 ../8gb-lora-lab/ 前缀
  2) notes 稿  blog/articles/blog-8gb-lora/{zhihu,wechat}-article[-NN].md + PUBLISH-CHECKLIST.md
               原样拷贝（带 checklist）；notes 里所有文章引用到的图按相对路径从 test4 补齐/刷新
  3) blog 实验副本 8gb-lora-lab/ ：里面已有的文件逐个和 test4 比，内容不同才覆盖；
               新文件不自动加（test4/output 下有几百 MB 的 adapter），用 --add 显式列

用法：
  sync_copies.py <N> <slug> [--add 相对路径 ...] [--no-lab] [--dry-run]
    N=1 时知乎稿文件名是 zhihu-article.md（无编号）
  例：sync_copies.py 12 handbook-vs-examples --add output/eval_rules.txt output/fig_rules.png
"""
import hashlib
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]          # E:/work/test4
BLOG = pathlib.Path("E:/work/blog")
NOTES = BLOG.parent / "notes" / "blog" / "articles" / "blog-8gb-lora"
LAB = BLOG / "8gb-lora-lab"

CHECKLIST_RE = re.compile(r"^## (?:📌 )?发布前 checklist.*$", re.M)
IMG_PREFIX_RE = re.compile(r"(!\[[^\]]*\]\()(?=(?:output|assets|tmp)/)")
IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")


def digest(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()[:10]


def copy(src: pathlib.Path, dst: pathlib.Path, dry: bool) -> str:
    """返回 NEW / UPD / SAME；只在新文件或内容不同时才写。"""
    if not src.is_file():
        return f"MISS({src})"
    if dst.is_file() and digest(src) == digest(dst):
        return "SAME"
    tag = "UPD" if dst.is_file() else "NEW"
    if not dry:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    return tag


def src_stem(n: int, kind: str) -> str:
    return f"{kind}-article.md" if n == 1 else f"{kind}-article-{n}.md"


def blog_body(text: str) -> str:
    """去掉文末 checklist 整节，图片路径加前缀；结尾保持「---」+ 空行。"""
    m = CHECKLIST_RE.search(text)
    if not m:
        raise SystemExit("源稿里找不到「发布前 checklist」节，拒绝生成 blog 稿")
    body = text[: m.start()].rstrip()
    if not body.endswith("---"):
        raise SystemExit("checklist 前一行不是 ---，切点和旧稿不一致，先人工看")
    return IMG_PREFIX_RE.sub(r"\1../8gb-lora-lab/", body) + "\n\n"


def main() -> None:
    args = sys.argv[1:]
    dry = "--dry-run" in args
    do_lab = "--no-lab" not in args
    adds = []
    if "--add" in args:
        i = args.index("--add")
        adds = args[i + 1:]
        args = args[:i]
    args = [a for a in args if not a.startswith("--")]
    if len(args) < 2:
        raise SystemExit(__doc__)
    n, slug = int(args[0]), args[1]

    # 1) blog 稿
    for kind in ("zhihu", "wechat"):
        src = ROOT / src_stem(n, kind)
        dst = BLOG / "articles" / f"8gb-lora-{n:02d}-{slug}-{kind}.md"
        text = blog_body(src.read_text(encoding="utf-8"))
        if dry:
            print(f"[DRY] would write {dst} ({len(text)} chars)")
        else:
            dst.write_text(text, encoding="utf-8")   # Windows 下写成 CRLF，与旧稿一致
            print(f"[WROTE] {dst.name}  {len(text)} chars")

    # 2) notes 稿 + 清单 + 文章引用的图
    for rel in [src_stem(n, "zhihu"), src_stem(n, "wechat"), "PUBLISH-CHECKLIST.md"]:
        print(f"notes {rel:<34} {copy(ROOT / rel, NOTES / rel, dry)}")
    refs = set()
    for p in NOTES.glob("*-article*.md"):
        refs.update(IMG_RE.findall(p.read_text(encoding="utf-8")))
    changed = 0
    for rel in sorted(refs):
        r = copy(ROOT / rel, NOTES / rel, dry)
        if r != "SAME":
            changed += 1
            print(f"notes img {rel:<48} {r}")
    print(f"notes images: {len(refs)} refs, {changed} new/updated")

    # 3) blog 实验副本：已有文件刷新 + 显式新增
    if do_lab:
        upd = miss = 0
        for f in sorted(p for p in LAB.rglob("*") if p.is_file()
                        and ".git" not in p.parts):
            rel = f.relative_to(LAB)
            src = ROOT / rel
            if not src.is_file():
                miss += 1
                continue
            if digest(src) != digest(f):
                upd += 1
                print(f"lab UPD {rel.as_posix()}")
                if not dry:
                    shutil.copyfile(src, f)
        new = 0
        for rel in adds:
            r = copy(ROOT / rel, LAB / rel, dry)
            if r.startswith("MISS"):
                raise SystemExit(f"--add 的文件在 test4 不存在：{rel}")
            new += r != "SAME"
            print(f"lab ADD {rel:<48} {r}")
        print(f"lab: {upd} refreshed, {new} added, {miss} only-in-lab (untouched)")


if __name__ == "__main__":
    main()
