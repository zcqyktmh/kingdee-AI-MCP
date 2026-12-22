"""Standalone MCP for Kingdee Flagship APIs exported from the local tenant."""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from mcp.server.fastmcp import FastMCP
from kingdeeai_metadata_extension import register_metadata_tools
from kingdeeai_dev_knowledge import register_dev_knowledge_tool
from kingdeeai_plm import register_plm_tools, require_verified_plm_read
from kingdeeai_config import CONFIG_PATH, load_config
from kingdeeai_dev_workspace import register_workspace_tool
from kingdeeai_sales_summary import merge_stages, sum_sales_rows
from kingdeeai_standard_validation import validate_required
from kingdeeai_inventory_strategy import (
    register_data_integration_executor,
    register_inventory_strategy_tools,
    validate_inventory_strategy_write,
)

_CONFIG = load_config()
BASE_URL = _CONFIG["base_url"]
API_PREFIX = "/kapi/v3"
STANDARD_API_PREFIX = "/kapi/v2"
APP_ID = _CONFIG["app_id"]
MANIFEST = Path(__file__).with_name("api_catalog.json")
STANDARD_MANIFEST = Path(__file__).with_name("official_standard_catalog.json")
MAX_RESPONSE_BYTES = 1_000_000
mcp = FastMCP("kingdee-flagship-existing-apis", instructions=(
    "金蝶二开：收到需求后，助手必须在每次修改本地 Java 源码前主动调用 get_local_development_workspace，不等用户触发。"
    "从工作区和已确认上下文取参；仅在缺项或有歧义时请用户确认，由助手继续检查。核对实际环境的 DCS 项目仓库、本地权限、解决方案、模块和确切文件。"
    "仅 ready_for_local_development=true 时才可在返回路径动手，不得绕过。"
    "未识别解决方案时先明确新建名称和应用，并使用金蝶开发助手；不自动发布。"
))
register_workspace_tool(mcp, _CONFIG, CONFIG_PATH.parent)
register_dev_knowledge_tool(mcp, Path(__file__).with_name("docs") / "AI_SUITE_DEVELOPMENT_KNOWLEDGE.md")
_APIS: list[dict[str, Any]] = json.loads(MANIFEST.read_text(encoding="utf-8"))
_BY_NUMBER = {str(api["number"]): api for api in _APIS}
_STANDARD_APIS: list[dict[str, Any]] = json.loads(STANDARD_MANIFEST.read_text(encoding="utf-8")) if STANDARD_MANIFEST.exists() else []
_STANDARD_BY_ID = {str(api["id"]): api for api in _STANDARD_APIS}
_cached_token: str | None = None
_token_expires_at = 0.0


def _credentials() -> dict[str, str]:
    return _CONFIG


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
    response = await client.post(f"{BASE_URL}/kapi/oauth2/getToken", json=payload)
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if response.is_error:
        raise RuntimeError(f"金蝶 Token 接口返回 HTTP {response.status_code}")
    data = payload.get("data", payload) if isinstance(payload, dict) else {}
    token = data.get("access_token") if isinstance(data, dict) else None
    if not token:
        message = payload.get("message") or payload.get("msg") or payload.get("description_cn") or "未返回 access_token"
        raise RuntimeError(f"获取金蝶 Token 失败：{message}")
    try:
        expires_in = int(data.get("expires_in", 7200))
    except (TypeError, ValueError):
        expires_in = 7200
    _cached_token = str(token)
    _token_expires_at = time.time() + max(60, expires_in)
    return _cached_token


def _invalidate_access_token() -> None:
    """Clear the shared OAuth cache so a failed read can obtain a fresh token."""
    global _cached_token, _token_expires_at
    _cached_token = None
    _token_expires_at = 0.0


def _validate_required(api: dict[str, Any], path_params: dict[str, Any], query_params: dict[str, Any], body: Any) -> None:
    for field in api.get("path_params", []):
        if field["name"] not in path_params and field["placeholder"] not in path_params:
            raise ValueError(f"缺少路径参数 {field['name']}（占位符 {field['placeholder']}）")
    for field in api.get("query_params", []):
        if field.get("required") and field.get("name") and field["name"] not in query_params:
            raise ValueError(f"缺少必填 Query 参数 {field['name']}（{field.get('description') or ''}）")
    if isinstance(body, dict):
        for field in api.get("body_params", []):
            if field.get("parent", 0) in (0, "0") and field.get("required") and field.get("name") and field["name"] not in body:
                raise ValueError(f"缺少必填 Body 字段 {field['name']}（{field.get('description') or ''}）")


def _tool_name(api: dict[str, Any]) -> str:
    slug = re.sub(r"[^A-Za-z0-9_]+", "_", str(api["number"])).strip("_") or "item"
    suffix = hashlib.sha1(str(api["number"]).encode("utf-8")).hexdigest()[:6]
    return f"kd_api_{slug[:44]}_{suffix}"


def _is_published(api: dict[str, Any]) -> bool:
    """DTS 导出用 enabled 标记接口是否在租户发布；0 表示未发布，调用只会得到 404/405。"""
    return str(api.get("enabled", "")).strip() not in ("0", "")


def _make_endpoint_tool(api: dict[str, Any]):
    method = api["method"]
    writes = method != "GET"
    schema_hint = []
    for field in api.get("path_params", []):
        schema_hint.append(f"路径 {field['name']}（{field['placeholder']}）")
    for field in api.get("query_params", []):
        schema_hint.append(f"Query {field.get('name')}{' 必填' if field.get('required') else ''}")
    for field in api.get("body_params", []):
        if field.get("parent", 0) in (0, "0") and field.get("name"):
            schema_hint.append(f"Body {field['name']}{' 必填' if field.get('required') else ''}")
    desc = f"API {api['number']} | {method} {api['path']} | {api['cloud_name']} / {api['app_name']}。"
    if api.get("description"):
        desc += f" {api['description']}"
    if schema_hint:
        desc += " 参数：" + "；".join(schema_hint[:24])
        if len(schema_hint) > 24:
            desc += f"；另有 {len(schema_hint)-24} 项，使用 list_existing_apis 按编码查看完整结构。"
    if writes:
        desc += f" 写操作保护：必须显式传 confirm_write='{api['number']}' 才会发送请求；本 MCP 不会自动调用写接口。"
    else:
        desc += " 只读 GET。"
    if not _is_published(api):
        desc += " 注意：该接口在 DTS 目录中标记为未发布（enabled=0），当前租户调用会返回 404/405；请改用官方标准 API（search_official_standard_apis / call_official_standard_api）。"

    async def endpoint_tool(
        path_params: dict[str, Any] | None = None,
        query_params: dict[str, Any] | None = None,
        body: Any = None,
        confirm_write: str = "",
    ) -> Any:
        require_verified_plm_read(api_id=str(api.get("id", "")), number=str(api["number"]), path=str(api["path"]))
        if writes and confirm_write != str(api["number"]):
            raise ValueError(f"这是 {method} 写接口。确认执行时将 confirm_write 设为 API 编码 {api['number']}；未发送任何请求。")
        path_values = path_params or {}
        query_values = query_params or {}
        _validate_required(api, path_values, query_values, body)
        route = api["path"]
        for field in api.get("path_params", []):
            value = path_values.get(field["name"], path_values.get(field["placeholder"]))
            route = route.replace("{" + field["placeholder"] + "}", quote(str(value), safe=""))
        if re.search(r"\{[^}]+\}", route):
            raise ValueError("路径中仍有未填写的参数")
        require_verified_plm_read(path=route)
        if not route.startswith("/") or ".." in route.split("/"):
            raise ValueError("API 路径无效")
        credentials = _credentials()
        timeout = httpx.Timeout(60.0, connect=10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            token = await _access_token(client, credentials)
            # DTS route_unique_key already contains the full route namespace
            # (for example /sm/sm_salorder or /deey/... for a developer API).
            # Do not force every API through the legacy v2/deey namespace:
            # system RESTful APIs are served from /kapi/v3/<route>.
            url = f"{BASE_URL}{API_PREFIX}{route}"
            headers = {
                "access_token": token,
                "x-acgw-identity": credentials["gateway_identity"],
                "Content-Type": "application/json;charset=utf-8",
            }
            response = await client.request(method, url, params=query_values, json=body, headers=headers)
            if response.status_code == 401 and method == "GET":
                global _cached_token, _token_expires_at
                _cached_token = None
                _token_expires_at = 0.0
                token = await _access_token(client, credentials)
                headers["access_token"] = token
                response = await client.request(method, url, params=query_values, json=body, headers=headers)
        if len(response.content) > MAX_RESPONSE_BYTES:
            raise RuntimeError("金蝶响应超过 1 MB，已停止返回；请缩小查询范围或分页。")
        try:
            payload = response.json()
        except ValueError:
            payload = response.text[:4000]
        if response.is_error:
            if isinstance(payload, dict):
                code = payload.get("errorCode") or payload.get("code") or response.status_code
                message = payload.get("message") or payload.get("msg") or "请求失败"
                raise RuntimeError(f"金蝶 API {api['number']} 返回 HTTP {response.status_code} / {code}: {message}")
            raise RuntimeError(f"金蝶 API {api['number']} 返回 HTTP {response.status_code}")
        if isinstance(payload, dict):
            code = payload.get("errorCode")
            if code not in (None, 0, "0"):
                message = payload.get("message") or payload.get("msg") or f"金蝶错误码 {code}"
                raise RuntimeError(f"金蝶 API {api['number']} 业务失败：{message}")
        return payload

    endpoint_tool.__name__ = _tool_name(api)
    endpoint_tool.__doc__ = desc
    return endpoint_tool, desc


@mcp.tool()
def list_existing_apis(keyword: str = "", method: str = "", api_number: str = "", page: int = 1, page_size: int = 30, published_only: bool = False) -> dict[str, Any]:
    """搜索当前导入的 RESTful API。传 api_number 可查看完整路径、请求参数、必填项及字段说明；published_only=True 只看租户已发布的接口。"""
    if page < 1 or page_size < 1 or page_size > 100:
        raise ValueError("page 必须大于 0，page_size 必须为 1-100")
    if api_number:
        api = _BY_NUMBER.get(api_number)
        if not api:
            raise ValueError("当前目录中没有该 API 编码")
        return {**api, "published": _is_published(api)}
    term = keyword.strip().casefold()
    verb = method.strip().upper()
    filtered = [api for api in _APIS if (not verb or api["method"] == verb) and (not term or term in " ".join(str(api.get(k) or "") for k in ("number", "name", "path", "app_name", "cloud_name")).casefold())]
    published_count = sum(1 for api in filtered if _is_published(api))
    if published_only:
        filtered = [api for api in filtered if _is_published(api)]
    start = (page - 1) * page_size
    result = {
        "total": len(filtered),
        "published_total": published_count,
        "page": page,
        "page_size": page_size,
        "apis": [{"number": a["number"], "name": a["name"], "method": a["method"], "path": a["path"], "cloud": a["cloud_name"], "app": a["app_name"], "kind": a["kind"], "published": _is_published(a)} for a in filtered[start:start+page_size]],
    }
    if published_count == 0 and filtered:
        result["note"] = "当前租户未发布这些 DTS 路由，调用会返回 404/405；请改用官方标准 API：search_official_standard_apis 搜索、call_official_standard_api 调用。"
    return result


for _api in _APIS:
    _fn, _desc = _make_endpoint_tool(_api)
    mcp.add_tool(_fn, name=_tool_name(_api), title=_api["name"][:120], description=_desc)

_integration_api = _BY_NUMBER.get('/cm/integration/execute')
if _integration_api:
    _integration_execute, _ = _make_endpoint_tool(_integration_api)
    register_data_integration_executor(mcp, _integration_execute, lambda: _is_published(_integration_api))


@mcp.tool(name="search_official_standard_apis")
def search_official_standard_apis(keyword: str = "", method: str = "", page: int = 1, page_size: int = 30) -> dict[str, Any]:
    """搜索金蝶官方标准 OpenAPI 目录，覆盖查增改删等操作；先按关键词找接口，再用详情工具查看官方参数。"""
    if page < 1 or page_size < 1 or page_size > 100:
        raise ValueError("page 必须大于 0，page_size 必须为 1-100")
    term, verb = keyword.strip().casefold(), method.strip().upper()
    # The catalog comes from the official Chinese portal; Windows locales can
    # otherwise mangle these terms when this script is launched by stdio MCP.
    if term:
        try:
            term = term.encode("gbk").decode("utf-8").casefold()
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    found = [a for a in _STANDARD_APIS if (not term or term in " ".join(str(a.get(k) or "") for k in ("number", "name", "fullname", "path", "method")).casefold()) and (not verb or a.get("method", "").upper() == verb)]
    start = (page - 1) * page_size
    return {"total": len(found), "page": page, "page_size": page_size, "apis": [{"id": a["id"], "number": a["number"], "name": a["name"], "method": a.get("method"), "path": a.get("path"), "category": a.get("fullname"), "write": a.get("write", True)} for a in found[start:start+page_size]]}


@mcp.tool(name="get_official_standard_api_spec")
def get_official_standard_api_spec(api_id_or_number: str) -> dict[str, Any]:
    """查看官方标准 API 的请求方式、路径、参数及原始官方说明。可传官方目录 ID 或 API 编码。"""
    api = _STANDARD_BY_ID.get(api_id_or_number)
    if not api:
        matches = [a for a in _STANDARD_APIS if str(a.get("number")) == api_id_or_number]
        if len(matches) > 1:
            return {"ambiguous": True, "hint": "该 API 编码在不同业务对象下重复，请改传 search_official_standard_apis 返回的唯一 ID。", "matches": [{"id": a["id"], "name": a["name"], "path": a["path"]} for a in matches]}
        api = matches[0] if matches else None
    if not api:
        raise ValueError("官方标准目录中没有该 ID/编码")
    return dict(api)


@mcp.tool(name="call_official_standard_api")
async def call_official_standard_api(api_id_or_number: str, body: Any = None, query_params: dict[str, Any] | None = None, confirm_write: str = "") -> Any:
    """按官方目录调用已同步且已授权的金蝶标准 API。所有非 GET/查询类接口要求 confirm_write 精确等于 API 编码；不会自动补授权或云更新。"""
    api = _STANDARD_BY_ID.get(api_id_or_number)
    if not api:
        matches = [a for a in _STANDARD_APIS if str(a.get("number")) == api_id_or_number]
        if len(matches) > 1:
            raise ValueError("该 API 编码重复对应多个业务对象；请先搜索并使用唯一的官方目录 ID 调用")
        api = matches[0] if matches else None
    if not api:
        raise ValueError("官方标准目录中没有该 ID/编码；先用 search_official_standard_apis 查找")
    method, path, number = str(api.get("method") or "POST").upper(), str(api.get("path") or ""), str(api["number"])
    require_verified_plm_read(api_id=str(api.get("id", "")), number=number, path=path)
    if not path.startswith("/v2/") or ".." in path.split("/"):
        raise ValueError("官方目录中的 API 路径无效")
    write = bool(api.get("write", True))
    if write and confirm_write != number:
        raise ValueError(f"该接口按官方目录归为写操作。确认执行时将 confirm_write 设为 API 编码 {number}；未发送请求。")
    validate_inventory_strategy_write(path, body)
    validate_required(api.get("detail_tag"), body)
    credentials = _credentials()
    timeout = httpx.Timeout(60.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        token = await _access_token(client, credentials)
        headers = {"accesstoken": token, "x-acgw-identity": credentials["gateway_identity"], "Content-Type": "application/json;charset=utf-8"}
        url = f"{BASE_URL}/kapi{path}"
        response = await client.request(method, url, params=query_params or {}, json=body if method not in ("GET", "HEAD") else None, headers=headers)
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise RuntimeError("金蝶响应超过 1 MB；请缩小查询范围或分页。")
    try:
        payload = response.json()
    except ValueError:
        payload = response.text[:4000]
    if response.is_error:
        msg = payload.get("message") or payload.get("msg") or "请求失败" if isinstance(payload, dict) else "请求失败"
        raise RuntimeError(f"官方 API {number} HTTP {response.status_code}: {msg}")
    if isinstance(payload, dict) and payload.get("errorCode") not in (None, "", 0, "0"):
        raise RuntimeError(f"官方 API {number} 业务失败：{payload.get('message') or payload.get('msg') or payload['errorCode']}")
    return payload


register_inventory_strategy_tools(mcp, call_official_standard_api)


register_plm_tools(mcp, call_official_standard_api)


async def _post_standard_api(path: str, request_body: dict[str, Any], label: str) -> Any:
    credentials = _credentials()
    timeout = httpx.Timeout(60.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        token = await _access_token(client, credentials)
        url = f"{BASE_URL}{STANDARD_API_PREFIX}{path}"
        headers = {
            "accesstoken": token,
            "x-acgw-identity": credentials["gateway_identity"],
            "Content-Type": "application/json",
        }
        response = await client.post(url, json=request_body, headers=headers)
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise RuntimeError("金蝶响应超过 1 MB，请缩小查询范围或分页。")
    try:
        payload = response.json()
    except ValueError:
        payload = response.text[:2000]
    if response.is_error:
        if isinstance(payload, dict):
            code = payload.get("errorCode") or payload.get("code") or response.status_code
            message = payload.get("message") or payload.get("msg") or "请求失败"
            raise RuntimeError(f"{label}返回 HTTP {response.status_code} / {code}: {message}")
        raise RuntimeError(f"{label}返回 HTTP {response.status_code}")
    if isinstance(payload, dict):
        code = payload.get("errorCode")
        if code not in (None, 0, "0"):
            message = payload.get("message") or payload.get("msg") or f"金蝶错误码 {code}"
            raise RuntimeError(f"{label}业务失败：{message}")
    return payload


@mcp.tool(name="query_standard_sales_orders")
async def query_standard_sales_orders(
    pageSize: int,
    pageNo: int = 1,
    start_bizdate: str = "",
    end_bizdate: str = "",
    ids: list[str] | None = None,
    billno: list[str] | None = None,
    billstatus: list[str] | None = None,
    org_number: list[str] | None = None,
    start_createtime: str = "",
    end_createtime: str = "",
    start_modifytime: str = "",
    end_modifytime: str = "",
    start_auditdate: str = "",
    end_auditdate: str = "",
    customer_number: list[str] | None = None,
    customer_createorg_number: list[str] | None = None,
) -> Any:
    """调用金蝶官方销售订单查询标准 API POST /v2/sm/sm_salorder/query。只读。"""
    if pageSize < 1 or pageSize > 1000:
        raise ValueError("pageSize 必须为 1-1000")
    if pageNo < 1:
        raise ValueError("pageNo 必须大于 0")
    filters: dict[str, Any] = {}
    optional_values = {
        "start_bizdate": start_bizdate,
        "end_bizdate": end_bizdate,
        "id": ids,
        "billno": billno,
        "billstatus": billstatus,
        "org_number": org_number,
        "start_createtime": start_createtime,
        "end_createtime": end_createtime,
        "start_modifytime": start_modifytime,
        "end_modifytime": end_modifytime,
        "start_auditdate": start_auditdate,
        "end_auditdate": end_auditdate,
        "customer_number": customer_number,
        "customer_createorg_number": customer_createorg_number,
    }
    filters.update({key: value for key, value in optional_values.items() if value not in (None, "")})
    request_body: dict[str, Any] = {"pageSize": pageSize, "pageNo": pageNo, "data": filters}

    credentials = _credentials()
    timeout = httpx.Timeout(60.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        token = await _access_token(client, credentials)
        url = f"{BASE_URL}{STANDARD_API_PREFIX}/sm/sm_salorder/query"
        headers = {
            "accesstoken": token,
            "x-acgw-identity": credentials["gateway_identity"],
            "Content-Type": "application/json",
        }
        # Standard API metadata places pagination at the root and business
        # filters under `data`; imported v3 RESTful routes use a different shape.
        response = await client.post(url, json=request_body, headers=headers)
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise RuntimeError("金蝶响应超过 1 MB，请缩小查询范围或分页。")
    try:
        payload = response.json()
    except ValueError:
        payload = response.text[:2000]
    if response.is_error:
        if isinstance(payload, dict):
            code = payload.get("errorCode") or payload.get("code") or response.status_code
            message = payload.get("message") or payload.get("msg") or "请求失败"
            raise RuntimeError(f"官方销售订单查询返回 HTTP {response.status_code} / {code}: {message}")
        raise RuntimeError(f"官方销售订单查询返回 HTTP {response.status_code}")
    if isinstance(payload, dict):
        code = payload.get("errorCode")
        if code not in (None, 0, "0"):
            message = payload.get("message") or payload.get("msg") or f"金蝶错误码 {code}"
            raise RuntimeError(f"官方销售订单查询业务失败：{message}")
    return payload


@mcp.tool(name="query_standard_purchase_orders")
async def query_standard_purchase_orders(
    start_biztime: str,
    end_biztime: str,
    pageSize: int,
    pageNo: int = 1,
    billno: list[str] | None = None,
    billstatus: list[str] | None = None,
    org_number: list[str] | None = None,
    start_auditdate: str = "",
    end_auditdate: str = "",
    start_changedate: str = "",
    end_changedate: str = "",
) -> Any:
    """调用金蝶官方采购订单列表查询 POST /v2/pm/pm_purorderbill/getList。只读。"""
    if pageSize < 1 or pageSize > 1000:
        raise ValueError("pageSize 必须为 1-1000")
    if pageNo < 1:
        raise ValueError("pageNo 必须大于 0")
    filters: dict[str, Any] = {
        "start_biztime": start_biztime,
        "end_biztime": end_biztime,
    }
    optional_values = {
        "billno": billno,
        "billstatus": billstatus,
        "org_number": org_number,
        "start_auditdate": start_auditdate,
        "end_auditdate": end_auditdate,
        "start_changedate": start_changedate,
        "end_changedate": end_changedate,
    }
    filters.update({key: value for key, value in optional_values.items() if value not in (None, "")})
    request_body = {"pageSize": pageSize, "pageNo": pageNo, "data": filters}
    return await _post_standard_api("/pm/pm_purorderbill/getList", request_body, "官方采购订单列表查询")


@mcp.tool(name="query_standard_purchase_order_details")
async def query_standard_purchase_order_details(
    billno: str,
    pageSize: int = 100,
    pageNo: int = 1,
) -> Any:
    """调用金蝶官方采购订单详情查询 POST /v2/pm/pm_purorderbill/query。只读。"""
    if not billno.strip():
        raise ValueError("billno 不能为空")
    if pageSize < 1 or pageSize > 1000:
        raise ValueError("pageSize 必须为 1-1000")
    if pageNo < 1:
        raise ValueError("pageNo 必须大于 0")
    request_body = {"pageSize": pageSize, "pageNo": pageNo, "data": {"billno": billno.strip()}}
    return await _post_standard_api("/pm/pm_purorderbill/query", request_body, "官方采购订单详情查询")


@mcp.tool(name="sales_summary")
async def sales_summary(
    start_date: str,
    end_date: str,
    group_by: str = "customer",
    org_number: list[str] | None = None,
    bill_status: list[str] | None = None,
    customer_number: list[str] | None = None,
    material_number: list[str] | None = None,
    page_size: int = 500,
    max_pages: int = 20,
) -> Any:
    """只读销售汇总：按客户/物料/月份/日/客户+物料分组，汇总销售订单（下单）与销售出库（发货）两个阶段的数量、金额、价税合计及未出库差额。默认只统计已审核单据。"""
    group_by = (group_by or "customer").strip().lower()
    if group_by not in {"customer", "material", "month", "day", "customer_material", "none"}:
        raise ValueError("group_by 只能是 customer/material/month/day/customer_material/none")
    for value, label in ((start_date, "start_date"), (end_date, "end_date")):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
            raise ValueError(f"{label} 必须为 YYYY-MM-DD")
    if start_date > end_date:
        raise ValueError("start_date 不能晚于 end_date")
    if page_size < 1 or page_size > 1000:
        raise ValueError("page_size 必须为 1-1000")
    if max_pages < 1 or max_pages > 100:
        raise ValueError("max_pages 必须为 1-100")
    statuses = [str(x).strip().upper() for x in (bill_status or ["C"]) if str(x).strip()]
    if any(x not in {"A", "B", "C"} for x in statuses):
        raise ValueError("bill_status 只能是 A/B/C（暂存/已提交/已审核）")

    warnings: list[str] = []

    async def fetch(path: str, filters: dict[str, Any], label: str) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        page = 1
        truncated = False
        while page <= max_pages:
            payload = await _post_standard_api(path, {"pageSize": page_size, "pageNo": page, "data": dict(filters)}, label)
            data = payload.get("data") or {}
            chunk = data.get("rows") or []
            collected.extend(chunk)
            if data.get("lastPage") or len(chunk) < page_size:
                break
            if page == max_pages:
                truncated = True
            page += 1
        if truncated:
            warnings.append(f"{label}超过 {max_pages} 页（{max_pages * page_size} 条）已截断，汇总金额可能偏小；请缩小期间或调大 max_pages。")
        return collected

    order_filters: dict[str, Any] = {"start_bizdate": start_date, "end_bizdate": end_date, "billstatus": statuses}
    outbound_filters: dict[str, Any] = {"start_biztime": start_date, "end_biztime": end_date, "billstatus": statuses}
    if org_number:
        order_filters["org_number"] = list(org_number)
        outbound_filters["org_number"] = list(org_number)
    if customer_number:
        order_filters["customer_number"] = list(customer_number)
        outbound_filters["customer_number"] = list(customer_number)
    if material_number:
        warnings.append("material_number 过滤只作用于销售订单明细，销售出库列表接口不支持按物料过滤，发货数据仍为该期间全量。")
    orders = await fetch("/sm/sm_salorder/query", order_filters, "销售订单查询")
    outbounds = await fetch("/im/im_saloutbill/getList", outbound_filters, "销售出库列表查询")
    if material_number:
        wanted = {str(x) for x in material_number}
        orders = [row for row in orders if any(str(e.get("material_number") or e.get("material_masterid_number")) in wanted for e in (row.get("billentry") or []))]

    order_map = sum_sales_rows(orders, group_by)
    outbound_map = sum_sales_rows(outbounds, group_by)
    rows, totals = merge_stages(order_map, outbound_map)
    if totals.get("mixed_units"):
        warnings.append(f"汇总中同时存在多个计量单位（{'、'.join(totals['units'])}），数量直接相加没有业务意义，请按物料或按单位分别查看。")
    return {
        "start_date": start_date,
        "end_date": end_date,
        "group_by": group_by,
        "bill_status": statuses,
        "order_bills": len({str(row.get("billno") or "") for row in orders}),
        "outbound_bills": len({str(row.get("billno") or "") for row in outbounds}),
        "rows": rows,
        "totals": totals,
        "warnings": warnings,
        "note": "下单取销售订单（按订单日期）、发货取销售出库单（按出库业务日期）；默认只取已审核单据；数量按明细 qty 累加，金额取 amount（不含税）、价税合计取 amountandtax；未出库=下单-发货。字段为空按 0 处理。",
    }


@mcp.tool(name="list_convert_rule_ids")
async def list_convert_rule_ids(app_number: str) -> Any:
    """列出某应用下所有单据转换规则 ID（只读，走 /kapi/app/open/getConvertRuleIdsByAppNumber）。"""
    app_number = (app_number or "").strip()
    if not app_number:
        raise ValueError("app_number 不能为空，例如 sm、im、pm")
    credentials = _credentials()
    timeout = httpx.Timeout(60.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        token = await _access_token(client, credentials)
        response = await client.get(
            f"{BASE_URL}/kapi/app/open/getConvertRuleIdsByAppNumber",
            params={"appNumber": app_number},
            headers={"accesstoken": token, "x-acgw-identity": credentials["gateway_identity"]},
        )
    if response.is_error:
        raise RuntimeError(f"获取转换规则失败：HTTP {response.status_code}")
    payload = response.json()
    if isinstance(payload, dict) and payload.get("errorCode") not in (None, "", 0, "0"):
        raise RuntimeError(f"获取转换规则失败：{payload.get('message') or payload.get('errorCode')}")
    data = payload.get("data") if isinstance(payload, dict) else payload
    ids = data if isinstance(data, list) else []
    return {"app_number": app_number, "total": len(ids), "rule_ids": ids, "note": "返回的是规则内码，本身不带单据名称；可用 push_bill 逐个试推，或从「单据转换规则」界面核对。"}


@mcp.tool(name="push_bill")
async def push_bill(
    source_entity: str,
    target_entity: str,
    rule_id: str,
    bill_ids: list[str],
    entry_ids: list[str] | None = None,
    confirm_write: str = "",
) -> Any:
    """按转换规则执行单据下推并保存（/v2/msbd/pushAndSave）。写操作，确认执行时 confirm_write 传 'push'。"""
    if confirm_write != "push":
        raise ValueError("这是写操作（会生成目标单据）。确认执行时把 confirm_write 设为 'push'；未发送任何请求。")
    if not source_entity.strip() or not target_entity.strip() or not rule_id.strip():
        raise ValueError("source_entity、target_entity、rule_id 都不能为空")
    if not bill_ids:
        raise ValueError("bill_ids 不能为空")
    source_bills = [{"billId": str(bill_id), "entryIds": [str(x) for x in (entry_ids or [])] if entry_ids else []} for bill_id in bill_ids]
    body = {
        "sourceEntityNumber": source_entity.strip(),
        "targetEntityNumber": target_entity.strip(),
        "ruleId": rule_id.strip(),
        "sourceBills": source_bills,
    }
    payload = await _post_standard_api("/msbd/pushAndSave", body, "单据下推")
    data = payload.get("data") if isinstance(payload, dict) else None
    if isinstance(data, dict) and not data.get("pushSuccess"):
        message = data.get("pushFailMessage") or "下推失败"
        raise RuntimeError(f"下推失败：{message}")
    return payload


register_metadata_tools(
    mcp=mcp,
    base_url=BASE_URL,
    credentials=_credentials,
    token_provider=_access_token,
    max_response_bytes=MAX_RESPONSE_BYTES,
    invalidate_token=_invalidate_access_token,
)

if __name__ == "__main__":
    mcp.run(transport="stdio")
