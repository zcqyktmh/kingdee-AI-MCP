"""Local, review-first sync for KingdeeAI secondary-development source."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
from urllib.parse import urlsplit

BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\/-]{0,119}\Z")
EXTENSIONS = {".java", ".kt"}
SENSITIVE = re.compile(r"""-----BEGIN [^-]*PRIVATE KEY-----|\b(?:password|client_secret|access_token|api_key)\s*[:=]\s*["'][^"'\n]{4,}""", re.I)


def repository(value):
    u = urlsplit(value.strip())
    if (u.scheme != "https" or not u.hostname or u.username or u.password
            or u.query or u.fragment or not re.fullmatch(r"/[A-Za-z0-9._/-]+\.git", u.path)
            or any(i in ("", ".", "..") for i in u.path[1:].split("/"))):
        raise ValueError("请提供不带账号、密钥或参数的 GitLab HTTPS 克隆地址（以 .git 结尾）。")
    return u.geturl()


def git(cwd, *args):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    result = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c",
                             "http.followRedirects=false", *args], cwd=cwd,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, timeout=120, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError("Git 操作失败：" + args[0] + "。请检查 Git 凭据、网络和分支权限。")
    return result.stdout.strip()


def refs(remote):
    rows = git(None, "ls-remote", "--heads", remote)
    return {ref.removeprefix("refs/heads/"): sha for sha, ref in
            (row.split("\t", 1) for row in rows.splitlines()) if ref.startswith("refs/heads/")}


def snapshot(root, names):
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or not names or len(names) > 100:
        raise ValueError("请选择源码目录和 1–100 个源文件。")
    out = {}
    for name in names:
        p = Path(name)
        abs_p = p.resolve(strict=True)
        if not abs_p.is_relative_to(root):
            raise ValueError("所选文件必须在源码目录内。")
        rel = abs_p.relative_to(root)
        if (not re.fullmatch(r"[A-Za-z0-9_./-]+", rel.as_posix())
                or abs_p.suffix.lower() not in EXTENSIONS
                or any(x.startswith(".") or x.lower() in {"build", "target", "sdk", "testdata"} for x in rel.parts)
                or abs_p.stat().st_size > 500_000):
            raise ValueError("仅允许常规 Java/Kotlin 源文件，不含构建、SDK 或测试数据目录。")
        data = abs_p.read_bytes()
        content = data.decode("utf-8-sig")
        if SENSITIVE.search(content):
            raise ValueError("源文件疑似含明文凭据，已阻止同步。")
        if any(k.casefold() == rel.as_posix().casefold() for k in out):
            raise ValueError("存在重复文件路径。")
        out[rel.as_posix()] = data
    return out


def prefix_path(prefix):
    parts = prefix.split("/")
    if not prefix or any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", p) for p in parts):
        raise ValueError("请填仓库内源码目录，例如 custom/src/main/java。")
    return PurePosixPath(prefix)


def make_plan(remote, branch, prefix, root, names):
    if not BRANCH.fullmatch(branch):
        raise ValueError("请选择有效的现有分支。")
    git(None, "check-ref-format", "refs/heads/" + branch)
    pre = prefix_path(prefix) if prefix is not None else PurePosixPath('.')
    files = {str(pre / n): b for n, b in snapshot(root, names).items()}
    ref = "refs/heads/" + branch
    base = refs(remote).get(branch)
    if not base:
        raise ValueError("目标分支不存在，不会自动创建。")
    temp = tempfile.TemporaryDirectory(prefix="kingdeeai-review-")
    try:
        work = Path(temp.name)
        git(work, "init", "-q")
        git(work, "fetch", "--no-tags", "--depth=1", remote, ref)
        if git(work, "rev-parse", "FETCH_HEAD") != base:
            raise ValueError("远端分支已变化，请重新预览。")
        git(work, "checkout", "--detach", base)
        for name, data in files.items():
            p = work.joinpath(*PurePosixPath(name).parts)
            # Refuse symlink / junction chains from the target repository.
            for node in [p, *p.parents]:
                if node == work:
                    break
                if node.is_symlink() or getattr(node, "is_junction", lambda: False)():
                    raise ValueError("目标路径经过链接，已阻止写入。")
            if not p.resolve().is_relative_to(work.resolve()):
                raise ValueError("目标路径不在检出目录。")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            git(work, "add", "--", name)
        touched = git(work, "diff", "--cached", "--name-only", "--no-renames").splitlines()
        if not set(touched).issubset(files):
            raise ValueError("预览包含未选文件。")
        staged = git(work, "write-tree")
        diff = git(work, "diff", "--cached", "--no-ext-diff", "--no-textconv", "--no-renames")
        if len(diff) > 350_000:
            raise ValueError("差异过大，请拆分后逐批审阅。")
        return dict(temp=temp, work=work, remote=remote, branch=branch, ref=ref,
                    base=base, staged=staged, diff=diff, files=files,
                    fingerprint={n: hashlib.sha256(b).hexdigest() for n,b in files.items()})
    except BaseException:
        temp.cleanup()
        raise


def publish(plan, project):
    if not plan["diff"]:
        raise ValueError("没有变更。")
    remote, branch, work = plan["remote"], plan["branch"], plan["work"]
    if refs(remote).get(branch) != plan["base"]:
        raise ValueError("分支更新了，请重新预览，未推送。")
    if git(work, "write-tree") != plan["staged"] or git(work, "rev-parse", "HEAD") != plan["base"]:
        raise ValueError("暂存内容已变化，请重新预览。")
    commit = git(work, "commit-tree", plan["staged"], "-p", plan["base"],
                 "-m", "sync: secondary development source (" + project + ")")
    # Exact old-tip lease acts as compare-and-swap. The commit is always a direct child.
    git(work, "push", "--force-with-lease=" + plan["ref"] + ":" + plan["base"],
        remote, commit + ":" + plan["ref"])
    if refs(remote).get(branch) != commit:
        raise ValueError("推送已发出，但远端提交未能回读确认，请先刷新，不要重试。")
    return commit
