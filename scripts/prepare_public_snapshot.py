#!/usr/bin/env python3
"""Export tracked repository files to a sanitized public mirror snapshot."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path


EXCLUDED_NAMES = {"kingdeeai_config.json", ".env", ".env.local", "id_rsa", "id_ed25519"}
EXCLUDED_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}
TEXT_SUFFIXES = {
    ".md", ".json", ".py", ".java", ".ps1", ".txt", ".yml", ".yaml",
    ".toml", ".ini", ".cfg", ".xml", ".properties", ".sh", ".gitignore",
}

TOKEN_QUERY = re.compile(
    r"(?i)([?&](?:access_token|accesstoken|client_secret|clientsecret|"
    r"gateway_identity|x-acgw-identity|password|passwd)=)([^&#\s\"']+)"
)
UNREDACTED_TOKEN_QUERY = re.compile(
    r"(?i)[?&](?:access_token|accesstoken|client_secret|clientsecret|"
    r"gateway_identity|x-acgw-identity|password|passwd)=(?!\[REDACTED\])[^&#\s\"']+"
)
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PRIVATE_IPV4 = re.compile(
    r"(?<!\d)(?:10\.(?:\d{1,3}\.){2}\d{1,3}|"
    r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|"
    r"192\.168\.\d{1,3}\.\d{1,3})(?!\d)"
)
JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
JSON_SECRET_FIELD = re.compile(
    r'(?i)("(?:client_?secret|access_?token|accesstoken|gateway_identity|'
    r'x-acgw-identity|password|passwd|private_?key)"\s*:\s*")'
    r'([A-Za-z0-9_./+=-]{24,})(")'
)
BEARER = re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/=-]{20,}")
KNOWN_TOKEN = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16})\b")
KINGDEE_ID = re.compile(r"(?<!\d)\d{18,20}(?!\d)")
TEST_CODE = re.compile(r"\bMCP-(?:MFG|WH|ERT|TEST)-[A-Za-z0-9-]+\b", re.I)
TEST_ORDER = re.compile(r"\bXSDD-\d{6}-\d{6}\b", re.I)
TEST_NAME = re.compile(r"MCP测试-[^\s，。、；;,|]+")


def sanitize(text: str, markdown: bool) -> tuple[str, int]:
    substitutions = 0

    def replace(pattern: re.Pattern[str], replacement: str, source: str) -> str:
        nonlocal substitutions
        result, count = pattern.subn(replacement, source)
        substitutions += count
        return result

    text = replace(TOKEN_QUERY, r"\1[REDACTED]", text)
    text = replace(JSON_SECRET_FIELD, r"\1[REDACTED]\3", text)
    text = replace(JWT, "[REDACTED_TOKEN]", text)
    text = replace(KNOWN_TOKEN, "[REDACTED_TOKEN]", text)
    text = replace(BEARER, r"\1[REDACTED]", text)
    text = replace(EMAIL, "[REDACTED_EMAIL]", text)
    text = replace(PRIVATE_IPV4, "[REDACTED_PRIVATE_IP]", text)
    if markdown:
        text = replace(KINGDEE_ID, "[REDACTED_ID]", text)
        text = replace(TEST_CODE, "[TEST_CODE]", text)
        text = replace(TEST_ORDER, "[TEST_ORDER]", text)
        text = replace(TEST_NAME, "[TEST_OBJECT]", text)
        for value in ("dydev", "chengqian", "程前"):
            count = text.count(value)
            if count:
                text = text.replace(value, "[LOCAL_ENV]")
                substitutions += count
    return text, substitutions


def tracked_files(source: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(source), "ls-files", "-z"],
        check=True,
        stdout=subprocess.PIPE,
    )
    return [Path(item.decode("utf-8")) for item in result.stdout.split(b"\0") if item]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()

    source = args.source.resolve()
    destination = args.destination.resolve()
    if not (source / ".git").exists():
        raise SystemExit("source must be a Git checkout")
    if destination == source or source in destination.parents:
        raise SystemExit("destination must be outside the source checkout")
    if destination.exists() and any(destination.iterdir()):
        raise SystemExit("destination must be absent or an empty directory")
    destination.mkdir(parents=True, exist_ok=True)

    copied = 0
    excluded = 0
    redactions = 0
    for relative in tracked_files(source):
        if (
            relative.name in EXCLUDED_NAMES
            or relative.name.endswith(".local.json")
            or relative.suffix.lower() in EXCLUDED_SUFFIXES
        ):
            excluded += 1
            continue
        src = source / relative
        dst = destination / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in TEXT_SUFFIXES or src.name == ".gitignore":
            try:
                content = src.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                shutil.copy2(src, dst)
            else:
                content, count = sanitize(content, src.suffix.lower() == ".md")
                redactions += count
                if any(pattern.search(content) for pattern in (UNREDACTED_TOKEN_QUERY, JSON_SECRET_FIELD, JWT, BEARER, EMAIL, PRIVATE_IPV4, KNOWN_TOKEN)):
                    raise SystemExit(f"public snapshot safety scan failed: {relative}")
                dst.write_text(content, encoding="utf-8", newline="")
        else:
            shutil.copy2(src, dst)
        copied += 1

    print(f"Public snapshot prepared: files={copied}, excluded_sensitive_files={excluded}, redactions={redactions}, safety_scan=passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
