"""Standalone read-only MCP for searching people in Kingdee Cloud Starry Sky Flagship."""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from datetime import datetime
from typing import Any

import httpx
import win32cred
from mcp.server.fastmcp import FastMCP

BASE_URL = os.environ.get("KINGDEE_PEOPLE_BASE_URL", "https://<KINGDEE_HOST>")
APP_ID = os.environ.get("KINGDEE_PEOPLE_APP_ID", "<APP_ID>")
API_PATH = os.environ.get("KINGDEE_PEOPLE_API_PATH", "<PEOPLE_API_PATH>")
CREDENTIAL_TARGET = "KingdeeFlagshipPeopleMCP"

mcp = FastMCP("kingdee-flagship-people")
_cached_token: str | None = None
_token_expires_at = 0.0


def _credentials() -> dict[str, str]:
    try:
        record = win32cred.CredRead(CREDENTIAL_TARGET, win32cred.CRED_TYPE_GENERIC)
        blob = record["CredentialBlob"]
        if isinstance(blob, bytes):
            # win32cred stores a Unicode CredentialBlob as UTF-16LE bytes.
            blob = blob.decode("utf-16-le").rstrip("\x00")
        values = json.loads(blob)
        required = ("client_secret", "username", "account_id", "gateway_identity")
        if any(not values.get(key) for key in required):
            raise ValueError("credentials incomplete")
        return values
    except Exception as exc:
        raise RuntimeError(
            "未配置本机金蝶凭据。请先运行 setup_credentials.py 并按提示在本机填写。"
        ) from exc


async def _access_token(client: httpx.AsyncClient, credentials: dict[str, str]) -> str:
    global _cached_token, _token_expires_at
    if _cached_token and time.time() < _token_expires_at - 60:
        return _cached_token

    payload = {
        "client_id": APP_ID,
        "client_secret": credentials["client_secret"],
        "username": credentials["username"],
        "accountId": credentials["account_id"],
        "language": "zh_CN",
        "nonce": uuid.uuid4().hex,
        "timestamp": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"),
    }
    # Kingdee Cloud Starry Sky Flagship uses getToken (not the newer
    # /oauth2/token route documented for some Kingdee AI deployments).
    response = await client.post(f"{BASE_URL}/kapi/oauth2/getToken", json=payload)
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.is_error:
        raise RuntimeError(f"金蝶 Token 接口返回 HTTP {response.status_code}")

    data = body.get("data", body) if isinstance(body, dict) else {}
    token = data.get("access_token") if isinstance(data, dict) else None
    if not token:
        message = body.get("message") or body.get("msg") or "未返回 access_token"
        raise RuntimeError(f"获取金蝶 Token 失败：{message}")
    expires_in = data.get("expires_in", 7200)
    try:
        expires_in = int(expires_in)
    except (TypeError, ValueError):
        expires_in = 7200
    _cached_token = str(token)
    _token_expires_at = time.time() + max(60, expires_in)
    return _cached_token


def _rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key in ("data", "rows", "items", "result"):
            child = payload.get(key)
            if isinstance(child, list):
                return [row for row in child if isinstance(row, dict)]
            if isinstance(child, dict):
                nested = _rows(child)
                if nested:
                    return nested
    return []


@mcp.tool()
async def search_people(name: str) -> list[dict[str, Any]]:
    """按明确姓名查询金蝶人员，仅返回工号、姓名、数据状态和使用状态。"""
    query = name.strip()
    if not query or query in {"*", "?", "%", "全部", "所有"} or len(query) > 50:
        raise ValueError("请提供具体姓名（1-50 字），不允许使用通配符或全员查询。")
    if re.search(r"[\x00-\x1f]", query):
        raise ValueError("姓名中包含不可用字符。")

    credentials = _credentials()
    timeout = httpx.Timeout(30.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        token = await _access_token(client, credentials)
        response = await client.get(
            f"{BASE_URL}{API_PATH}",
            # RYCX requires pagination even for a single-name lookup.
            params={"name": query, "pageSize": 50, "pageNo": 1},
            headers={
                "access_token": token,
                "x-acgw-identity": credentials["gateway_identity"],
                "Content-Type": "application/json;charset=utf-8",
            },
        )
    if response.status_code == 401:
        _cached_token = None
        _token_expires_at = 0.0
        raise RuntimeError("金蝶认证失效或应用未授权；请检查应用密钥和 RYCX API 授权。")
    if response.is_error:
        raise RuntimeError(f"人员查询接口返回 HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("人员查询接口返回的不是 JSON") from exc

    rows = _rows(payload)
    safe_rows = [
        {
            "number": row.get("number"),
            "name": row.get("name"),
            "status": row.get("status"),
            "enable": row.get("enable"),
        }
        for row in rows
    ]
    if not rows and isinstance(payload, dict):
        code = payload.get("errorCode")
        if code not in (None, 0, "0"):
            raise RuntimeError(str(payload.get("message") or payload.get("msg") or f"金蝶错误码 {code}"))
    return safe_rows


if __name__ == "__main__":
    mcp.run(transport="stdio")
