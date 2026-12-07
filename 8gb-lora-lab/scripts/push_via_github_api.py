# -*- coding: utf-8 -*-
"""github.com 不通时，经 GitHub Git Data API 把本地提交推到 origin（SHA 逐层核对）。

背景：本机对 github.com:443 时通时断（"Connection was reset" / "Empty reply"），
无 SSH 密钥、无代理；但 api.github.com 可达、`gh` 已登录（repo scope）。
git smart-HTTP 走 github.com，所以 `git push` 失败时用本脚本。

原理：Git 对象是内容寻址的——blob SHA = 内容哈希，tree/commit SHA 由条目与父提交决定。
只要用同样的字节上传 blob、以父提交的 tree 为 base_tree 重建 tree、用同样的
message / author / committer（含原时区偏移）创建 commit，远端对象的 SHA 就与本地完全相同，
本地与 origin 不会分叉。任何一层 SHA 对不上就在动 ref 之前中止。

用法（在仓库目录内执行；分支 = 当前分支；gh 已 `gh auth login`）：
    python 8gb-lora-lab/scripts/push_via_github_api.py            # 推 origin/<当前分支>..HEAD
    python 8gb-lora-lab/scripts/push_via_github_api.py --dry-run  # 只列提交与变更路径，不调 API

限制：只处理线性历史（每个提交的父提交 = 远端 ref）；commit 带 encoding 头则拒绝（API 不支持）；
不动 origin/main——只快进当前分支的 ref（force=False）。
"""
import base64
import datetime
import io
import json
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")


def git(*args, binary=False):
    r = subprocess.run(["git", *args], capture_output=True)
    if r.returncode:
        raise SystemExit(f"git {' '.join(args)} failed:\n{r.stderr.decode('utf-8', 'replace')}")
    return r.stdout if binary else r.stdout.decode("utf-8")


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    cmd = ["gh", "api", "-X", method, path] + (["--input", "-"] if body is not None else [])
    r = subprocess.run(cmd, input=data, capture_output=True)
    out = r.stdout.decode("utf-8", "replace")
    if r.returncode:
        # gh 只打印 "Validation Failed (HTTP 422)"，带 -i 重发一次拿响应体（blob/tree/commit 按内容寻址，重发幂等）
        detail = subprocess.run(cmd + ["-i"], input=data, capture_output=True)
        raise SystemExit(f"API {method} {path} failed (rc={r.returncode}):\n{r.stderr.decode('utf-8', 'replace')}"
                         f"\n--- response ---\n{detail.stdout.decode('utf-8', 'replace')[:2000]}"
                         f"\n{detail.stderr.decode('utf-8', 'replace')[:500]}")
    return json.loads(out) if out.strip() else None


def blob_exists(repo, sha):
    return subprocess.run(["gh", "api", f"/repos/{repo}/git/blobs/{sha}"], capture_output=True).returncode == 0


def person_to_api(s):
    """'Name <email> 1765000000 +0800' -> API 的 {name,email,date}（保留原时区偏移）。"""
    name_email, ts, tz = s.rsplit(" ", 2)
    name, email = name_email.rsplit(" <", 1)
    dt = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc)
    sign = 1 if tz[0] == "+" else -1
    off = sign * (int(tz[1:3]) * 3600 + int(tz[3:5]) * 60)
    dt = dt.astimezone(datetime.timezone(datetime.timedelta(seconds=off)))
    return {"name": name, "email": email.rstrip(">"), "date": dt.isoformat()}


def main():
    dry = "--dry-run" in sys.argv
    url = git("remote", "get-url", "origin").strip()
    repo = url.split("github.com/")[-1].removesuffix(".git")
    branch = git("rev-parse", "--abbrev-ref", "HEAD").strip()

    remote_sha = api("GET", f"/repos/{repo}/git/ref/heads/{branch}")["object"]["sha"]
    chain = git("rev-list", "--reverse", f"{remote_sha}..HEAD").split()
    print(f"{repo} {branch}: origin -> {remote_sha[:7]}, {len(chain)} local commit(s) to push")
    if not chain:
        print("nothing to push")
        return

    # 先解析全部提交，任何结构问题都在调写接口之前暴露
    plan = []
    for c in chain:
        raw = git("cat-file", "commit", c, binary=True)
        hdr, msg = raw.split(b"\n\n", 1)
        lines = hdr.decode().split("\n")
        tree = lines[0].split()[1]
        parents = [l.split()[1] for l in lines if l.startswith("parent ")]
        author = next(l for l in lines if l.startswith("author "))[7:]
        committer = next(l for l in lines if l.startswith("committer "))[10:]
        extra = [l for l in lines[4:] if l and not l.startswith("parent ")]
        if extra:
            raise SystemExit(f"{c[:7]}: unexpected commit header {extra}（API 不支持 encoding 等），中止")
        if len(parents) != 1:
            raise SystemExit(f"{c[:7]}: 非线性提交（parents={parents}），本脚本只推线性历史")
        entries = []
        for l in git("diff-tree", "-r", "--no-renames", c).splitlines()[1:]:
            meta, path = l.split("\t", 1)
            _old_mode, new_mode, _old_sha, new_sha, status = meta[1:].split(" ")
            entries.append((path, new_mode, None if status == "D" else new_sha, status))
        plan.append((c, parents[0], tree, author, committer, msg, entries))
        subject = msg.decode("utf-8").splitlines()[0]
        print(f"  {c[:7]} {subject}  [{len(entries)} path(s)]")
    for c, parent, *_ in plan:
        if parent != remote_sha:
            raise SystemExit(f"{c[:7]}: 父提交 {parent[:7]} != origin {remote_sha[:7]}，不是快进，中止")
    if dry:
        for c, _, _, _, _, _, entries in plan:
            for path, _m, sha, st in entries:
                print(f"    {st} {path}" + ("" if sha is None else f"  ({sha[:7]})"))
        print("[DRY] 未调用任何写接口")
        return

    parent_tree = api("GET", f"/repos/{repo}/git/commits/{remote_sha}")["tree"]["sha"]
    for c, parent, tree, author, committer, msg, entries in plan:
        uploaded = present = 0
        for path, _mode, sha, _st in entries:
            if sha is None or blob_exists(repo, sha):
                present += sha is not None
                continue
            content = git("cat-file", "blob", sha, binary=True)
            resp = api("POST", f"/repos/{repo}/git/blobs",
                       {"content": base64.b64encode(content).decode(), "encoding": "base64"})
            if resp["sha"] != sha:
                raise SystemExit(f"{c[:7]}: blob {path} SHA 不一致 {resp['sha']} != {sha}，中止")
            uploaded += 1
        print(f"  {c[:7]} blobs: {present} 已在远端, {uploaded} 上传")

        t = api("POST", f"/repos/{repo}/git/trees", {
            "base_tree": parent_tree,
            "tree": [{"path": p, "mode": m, "type": "blob", "sha": s} for p, m, s, _ in entries],
        })
        if t["sha"] != tree:
            raise SystemExit(f"{c[:7]}: tree SHA 不一致 {t['sha']} != {tree}，中止")
        print(f"  {c[:7]} tree {tree[:7]} 一致")

        cr = api("POST", f"/repos/{repo}/git/commits", {
            "message": msg.decode("utf-8"), "tree": tree, "parents": [parent],
            "author": person_to_api(author), "committer": person_to_api(committer),
        })
        if cr["sha"] != c:
            raise SystemExit(f"{c[:7]}: commit SHA 不一致 {cr['sha']} != {c}，中止（ref 未动）")
        print(f"  {c[:7]} commit 一致")
        parent_tree = tree

    api("PATCH", f"/repos/{repo}/git/refs/heads/{branch}", {"sha": chain[-1], "force": False})
    git("update-ref", f"refs/remotes/origin/{branch}", chain[-1])   # github.com 不通时 fetch 不了，手动对齐跟踪引用
    print(f"DONE: origin {branch} -> {chain[-1][:7]}；本地跟踪引用已对齐")


if __name__ == "__main__":
    main()
