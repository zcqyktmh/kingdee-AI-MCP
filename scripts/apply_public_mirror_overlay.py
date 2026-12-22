"""Copy only reviewed blobs from the GitLab commit to a separate GitHub checkout."""
import argparse
import json
import re
import subprocess
from pathlib import Path

ALLOWED = {
    "docs/DCS_MCP_WORKFLOW.md",
    "code/kingdeeai-mcp/kingdeeai_dev_knowledge.py",
    "code/kingdeeai-mcp/test_dev_knowledge.py",
}
MANIFEST = "scripts/public_mirror_reviewed_blobs.json"
UNSAFE = re.compile(
    r"(?i)code\.kingdee\.com|dydev|chengqian|程前|mcpqa|kingdeeai_push_targets|"
    r"\b(?:glpat-|gh[pousr]_|github_pat_|AKIA)[A-Za-z0-9_-]{12,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"(?<!\d)(?:10\.(?:\d{1,3}\.){2}\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|"
    r"172\.(?:1[6-9]|2[0-9]|3[01])\.\d{1,3}\.\d{1,3})(?!\d)|"
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"
)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stdin=subprocess.DEVNULL)


def apply(source, destination):
    source, destination = source.resolve(strict=True), destination.resolve(strict=True)
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("source and mirror must be separate checkouts")
    for root in (source, destination):
        if Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != root:
            raise ValueError("expected checkout root")
    if git(destination, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("mirror checkout must be clean")
    entries = json.loads(git(source, "show", f"HEAD:{MANIFEST}"))
    if not isinstance(entries, dict) or set(entries) != ALLOWED:
        raise ValueError("unexpected public allowlist")
    checked = []
    for name, approved in sorted(entries.items()):
        row = git(source, "ls-tree", "HEAD", "--", name).decode().strip().split()
        if len(row) != 4 or row[0:2] != ["100644", "blob"] or row[2] != approved:
            raise ValueError(f"Public file requires fresh review: {name}")
        content = git(source, "cat-file", "blob", approved)
        if len(content) > 128_000 or UNSAFE.search(content.decode("utf-8")):
            raise ValueError(f"Public file failed content check: {name}")
        path = destination / name
        if path.resolve() != path or not path.is_relative_to(destination):
            raise ValueError(f"Nonstandard public destination: {name}")
        checked.append((path, content))
    for path, content in checked:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return len(checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    print("Reviewed public files:", apply(args.source, args.destination))

