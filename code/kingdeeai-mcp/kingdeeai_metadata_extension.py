"""Metadata design tools for the existing KingdeeAI MCP server.

Drop-in extension: call register_metadata_tools(...) from
flagship_api_server.py so all requests reuse that server's credential store
and OAuth token provider. This module deliberately stores no credentials.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Callable

import httpx

MetaCredentialLoader = Callable[[], dict[str, str]]
MetaTokenProvider = Callable[[httpx.AsyncClient, dict[str, str]], Any]

META_ROOT = "/kapi/v2/devportal/ai-meta"
_WRITE_ROUTES = {
    "modifyMeta": ("POST", f"{META_ROOT}/modifyMeta"),
    "setProperties": ("POST", f"{META_ROOT}/property/setProperties"),
    "buildMeta": ("POST", f"{META_ROOT}/buildMeta"),
    "setComplexProperty": ("POST", f"{META_ROOT}/property/setComplexProperty"),
    "setReportFilterProperties": ("POST", f"{META_ROOT}/property/setProperties"),
    "addOperation": ("POST", f"{META_ROOT}/operation/addOperation"),
    "updateOperation": ("POST", f"{META_ROOT}/operation/updateOperation"),
    "addRule": ("POST", f"{META_ROOT}/rule/addRule"),
    "updateRule": ("POST", f"{META_ROOT}/rule/updateRule"),
    "registerPlugin": ("POST", f"{META_ROOT}/plugin/register"),
    "updatePlugin": ("POST", f"{META_ROOT}/plugin/update"),
    "createScript": ("POST", f"{META_ROOT}/plugin/createScript"),
    "createPage": ("POST", f"{META_ROOT}/createPage"),
    "setComboItems": ("POST", f"{META_ROOT}/property/setComplexProperty"),
}

_READ_ROUTES = {
    "listOperationTypes": ("POST", "operation/listOperationTypes"),
    "getOperationTypeSchema": ("POST", "operation/getOperationTypeSchema"),
    "listOperations": ("POST", "operation/listOperations"),
    "getOperation": ("POST", "operation/getOperation"),
    "queryEditablePlugins": ("GET", "plugin/queryEditable"),
    "listParameterForms": ("POST", "property/listParameterForms"),
    "searchBasedata": ("POST", "basedata/search"),
    "getBasedataEntityId": ("POST", "basedata/getEntityId"),
    "queryPublicTemplates": ("POST", "form/template/public"),
    "queryBizTemplates": ("POST", "form/template/biz"),
    "listRules": ("POST", "rule/listRules"),
    "canAddFilterColumn": ("GET", "canAddFilterColumn"),
    "canAddToolbarItem": ("GET", "canAddToolbarItem"),
    "queryAvailableScripts": ("GET", "plugin/queryAvailableScripts"),
    "getEntityFields": ("GET", "getEntityFields"),
    "getFormMetadata": ("GET", "getFormMetadata"),
    "getFormConfig": ("GET", "getFormConfig"),
    "getEntityType": ("GET", "getEntityType"),
    "listAsstTypes": ("POST", "basedata/listAsstTypes"),
    "listBaseEntityTypes": ("POST", "basedata/listBaseEntityTypes"),
    "listOrgFuncs": ("POST", "basedata/listOrgFuncs"),
    "listOrgViewSchemes": ("POST", "basedata/listOrgViewSchemes"),
    "listRefLayouts": ("POST", "basedata/listRefLayouts"),
}


def _digest(value: Any) -> str:
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _report_filter_layout(rows: list[dict[str, Any]], form_number: str, allowed: list[str]) -> dict[str, Any]:
    """Enumerate input controls; listElements alone does not establish runtime visibility."""
    allowed_set = set(allowed)
    candidates = [
        {"key": x.get("key"), "name": x.get("name"), "parent_key": x.get("parentKey"),
         "visibility": "unknown"}
        for x in rows if x.get("category") == "control" and x.get("type") == "FieldAp"
        and x.get("parentKey") in {form_number, "reportcommfilterpanelap", "reportmorefilterpanelap"}
    ]
    return {"candidates": candidates,
            "outside_allowlist": [x for x in candidates if x["key"] not in allowed_set],
            "notice": "候选控件并不代表实际可见；需读取 Invisible 属性并刷新运行页面验证。ShowFilterFields 不能单独保证隐藏其他控件。"}


def _check_payload(response: httpx.Response, limit: int) -> Any:
    if len(response.content) > limit:
        raise RuntimeError(f"金蝶元数据接口响应超过 {limit} 字节，已停止读取")
    try:
        data = response.json()
    except ValueError:
        data = response.text[:4000]
    if response.is_error:
        detail = data.get("message") or data.get("msg") if isinstance(data, dict) else ""
        raise RuntimeError(f"元数据接口 HTTP {response.status_code}: {detail or '请求失败'}")
    if isinstance(data, dict) and data.get("errorCode") not in (None, "", 0, "0"):
        raise RuntimeError(f"金蝶元数据业务错误: {data.get('message') or data.get('msg') or data['errorCode']}")
    if isinstance(data, dict) and (data.get("status") is False or data.get("success") is False):
        raise RuntimeError(f"金蝶元数据业务错误: {data.get('message') or data.get('errorMessage') or data.get('errorCode') or '请求失败'}")
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        nested = data["data"]
        if nested.get("success") is False or (isinstance(nested.get("failedCount"), int) and nested["failedCount"] > 0):
            failures = [str(x.get("message")) for x in nested.get("entityResults", []) if isinstance(x, dict) and x.get("success") is False and x.get("message")]
            raise RuntimeError("金蝶元数据业务错误: " + (nested.get("message") or nested.get("errorMessage") or "; ".join(failures) or "服务端报告操作失败"))
    return data


def _editable_properties(schema: Any) -> dict[str, dict[str, Any]]:
    """Index property definitions from the API's nested schema response."""
    found: dict[str, dict[str, Any]] = {}

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            name = node.get("propertyName")
            if isinstance(name, str) and name:
                found[name] = node
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(schema)
    return found


def _assert_properties_editable(schema: Any, requested: dict[str, Any]) -> None:
    definitions = _editable_properties(schema)
    for name in requested:
        definition = definitions.get(name)
        if definition is None:
            raise ValueError(f"属性 {name} 未出现在服务端属性定义中，拒绝写入")
        editable = definition.get("editable")
        if editable not in (True, 1, "true", "True"):
            raise ValueError(f"属性 {name} 未被服务端标记为可编辑，拒绝写入")


def _is_developer_ownership_error(error: Exception) -> bool:
    message = str(error)
    return "表单不属于当前开发商" in message and "不允许读取" in message


def _standard_form_extension_workflow() -> list[str]:
    return [
        "在开发平台按表单所属应用定位原始应用；若扩展应用已存在，先使用现有扩展应用，避免重复创建。",
        "在原始应用上执行‘扩展应用’，进入扩展应用后找到目标单据，再执行页面/表单扩展。",
        "打开扩展后的单据，确认扩展表头实体仍可用；记录扩展表单查询结果中的 formNumber、formId 和实体 key。",
        "把扩展表单的 formNumber 与实体 key 交给 MCP 的 kingdee_meta_prepare_form_extension 检查；通过后再调用 kingdee_meta_plan_add_field 预览新增字段。",
        "审核预览后再显式提交；提交后重新读取 Schema 和元素列表，确认字段存在且未重复。",
    ]


def register_metadata_tools(
    mcp: Any,
    base_url: str,
    credentials: MetaCredentialLoader,
    token_provider: MetaTokenProvider,
    max_response_bytes: int = 1_000_000,
    invalidate_token: Callable[[], None] | None = None,
) -> None:
    """Register read and guarded-write tools on the existing MCP instance."""

    async def request(route: str, method: str = "GET", *, params: dict[str, Any] | None = None,
                      body: Any = None) -> Any:
        if not route.startswith(META_ROOT + "/") or ".." in route.split("/"):
            raise ValueError("元数据 API 路径不在允许范围内")
        creds = credentials()
        timeout = httpx.Timeout(60.0, connect=10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            token = await token_provider(client, creds)
            headers = {
                "access_token": token,
                "x-acgw-identity": creds["gateway_identity"],
                "Content-Type": "application/json;charset=utf-8",
            }
            # plugin/register 与 plugin/update 只接受表单编码参数；发 JSON 时服务端会把 targetType 判成空。
            send_form = route.endswith(("/plugin/register", "/plugin/update")) and isinstance(body, dict)
            if send_form:
                form_headers = {k: v for k, v in headers.items() if k.lower() != "content-type"}
                response = await client.request(method, f"{base_url.rstrip('/')}{route}",
                                                params=params, data={k: str(v).lower() if isinstance(v, bool) else v for k, v in body.items()},
                                                headers=form_headers)
            else:
                response = await client.request(method, f"{base_url.rstrip('/')}{route}",
                                                params=params, json=body, headers=headers)
            write_routes = {path for _, path in _WRITE_ROUTES.values()}
            if response.status_code == 401 and route not in write_routes:
                if invalidate_token is None:
                    raise RuntimeError("金蝶元数据只读接口返回 401；当前 MCP 未配置令牌失效回调，请刷新登录令牌后重试")
                invalidate_token()
                token = await token_provider(client, creds)
                headers["access_token"] = token
                response = await client.request(method, f"{base_url.rstrip('/')}{route}",
                                                params=params, json=body, headers=headers)
            elif response.status_code == 401:
                raise RuntimeError("金蝶元数据写接口返回 401；为避免重复提交，MCP 未自动重放写请求。刷新令牌后请先检查写入状态，再重新预览/提交。")
        return _check_payload(response, max_response_bytes)

    @mcp.tool(name="kingdee_meta_query_apps")
    async def query_apps(keyword: str = "") -> Any:
        """查询当前账套可访问的灵基/苍穹业务应用。"""
        return await request(f"{META_ROOT}/bizApps", params={"keyword": keyword} if keyword else None)

    @mcp.tool(name="kingdee_meta_query_forms")
    async def query_forms(keyword: str = "", app_number: str = "", cloud_number: str = "") -> Any:
        """按名称查询表单；指定 app_number 时改用应用范围查询。"""
        if app_number:
            params = {"appNumber": app_number}
            if cloud_number:
                params["cloudNumber"] = cloud_number
            if keyword:
                params["keyword"] = keyword
            return await request(f"{META_ROOT}/queryFormsByApp", params=params)
        return await request(f"{META_ROOT}/queryForms", params={"keyword": keyword} if keyword else None)

    @mcp.tool(name="kingdee_meta_get_form_schema")
    async def get_form_schema(form_id: str) -> Any:
        """读取表单元数据结构。请使用查询结果中的 formId。"""
        if not form_id.strip():
            raise ValueError("form_id 不能为空")
        return await request(f"{META_ROOT}/getFormSchema", params={"formId": form_id})

    @mcp.tool(name="kingdee_meta_get_developer_info")
    async def get_developer_info() -> Any:
        """读取当前开发商/ISV 信息，用于生成自定义字段标识。"""
        return await request(f"{META_ROOT}/getDevInfo")

    @mcp.tool(name="kingdee_meta_prepare_form_extension")
    async def prepare_form_extension(form_number: str, entity_key: str = "",
                                     field_key: str = "") -> dict[str, Any]:
        """只读检查当前表单能否由当前开发商继续做字段扩展；标准表单被拒时返回官方扩展步骤，不执行写入。"""
        if not isinstance(form_number, str) or not form_number.strip():
            raise ValueError("form_number 不能为空")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number.strip()})
        hits = [x for x in forms.get("data", [])
                if isinstance(x, dict) and x.get("formNumber") == form_number.strip()]
        if len(hits) != 1:
            raise ValueError("未找到唯一匹配的表单编码；请先用 kingdee_meta_query_forms 确认目标")
        form = hits[0]
        dev = await request(f"{META_ROOT}/getDevInfo")
        developer = dev.get("data") or {}
        form_info = {key: form.get(key) for key in ("formNumber", "formId", "formName", "appNumber", "appName", "appId")
                     if form.get(key) is not None}
        developer_info = {key: developer.get(key) for key in ("isvNumber", "standard")
                          if developer.get(key) is not None}
        try:
            result = await request(f"{META_ROOT}/property/listElements", "POST",
                                   body={"formNumber": form_number.strip()})
        except RuntimeError as exc:
            if not _is_developer_ownership_error(exc):
                raise
            return {
                "status": "extension_required",
                "form": form_info,
                "developer": developer_info,
                "reason": str(exc),
                "workflow": _standard_form_extension_workflow(),
                "references": [
                    "https://developer.kingdee.com/article/247520243793362944",
                    "https://developer.kingdee.com/article/125313705486328064",
                    "https://developer.kingdee.com/article/247792237579296256",
                ],
                "writes_performed": False,
                "next_step": "先通过开发平台扩展应用和目标页面，再把扩展表单编码及实体 key 交给本工具复查。",
            }
        elements = [x for x in (result.get("data") or []) if isinstance(x, dict)]
        entity_present = (not entity_key or any(x.get("category") == "entity" and x.get("key") == entity_key
                                                for x in elements))
        field_present = (any(str(x.get("key", "")).casefold() == field_key.casefold()
                             for x in elements) if field_key else None)
        if entity_key and not entity_present:
            status = "entity_not_found"
            next_step = "请从扩展表单的元素列表复制准确的实体 key 后重试；当前没有写入。"
        elif field_present:
            status = "field_already_present"
            next_step = "目标字段已在元素列表中；不要重复创建，改为读取字段属性和布局核验。"
        else:
            status = "metadata_readable"
            next_step = "当前表单元素可读；若目标字段未存在，可调用 kingdee_meta_plan_add_field 生成预览，提交前仍以该工具的服务端校验为准。"
        return {
            "status": status,
            "form": form_info,
            "developer": developer_info,
            "entity_key": entity_key or None,
            "entity_present": entity_present if entity_key else None,
            "field_key": field_key or None,
            "field_present": field_present,
            "element_count": len(elements),
            "writes_performed": False,
            "next_step": next_step,
        }

    @mcp.tool(name="kingdee_meta_list_elements")
    async def list_elements(form_number: str, element_key: str = "") -> Any:
        """读取表单元素列表；element_key 可用于缩小查询范围。"""
        if not form_number.strip():
            raise ValueError("form_number 不能为空")
        result = await request(f"{META_ROOT}/property/listElements", "POST",
                               body={"formNumber": form_number})
        if element_key and isinstance(result, dict) and isinstance(result.get("data"), list):
            result = {**result, "data": [item for item in result["data"]
                                        if isinstance(item, dict) and item.get("key") == element_key]}
        return result

    @mcp.tool(name="kingdee_meta_get_property_schema")
    async def get_property_schema(form_number: str, element_key: str) -> Any:
        """读取某个元数据元素的属性定义、可编辑标记及选项约束。"""
        if not form_number.strip() or not element_key.strip():
            raise ValueError("form_number 和 element_key 均不能为空")
        return await request(f"{META_ROOT}/property/getPropertySchema", "POST",
                             body={"formNumber": form_number, "elementKey": element_key})

    @mcp.tool(name="kingdee_meta_get_properties")
    async def get_properties(form_number: str, element_key: str, property_names: list[str]) -> Any:
        """读取指定元素属性。建议一次只传一个属性名，以规避部分版本的批量读取异常。"""
        if not form_number.strip() or not element_key.strip() or not property_names:
            raise ValueError("必须提供 form_number、element_key 和 property_names")
        if len(property_names) > 1:
            raise ValueError("为保证兼容性，请每次只读取一个属性")
        return await request(f"{META_ROOT}/property/getProperties", "POST", body={
            "formNumber": form_number, "elementKey": element_key,
            "propertyNames": property_names,
        })

    @mcp.tool(name="kingdee_meta_read_capability")
    async def read_capability(operation: str, parameters: dict[str, Any]) -> Any:
        """查询操作类型、已有操作、规则、插件、模板、基础资料或按钮/筛选预检查。operation 从错误提示列出的白名单选择；parameters 按灵基接口传入。"""
        if operation not in _READ_ROUTES:
            raise ValueError("支持的只读 operation: " + ", ".join(sorted(_READ_ROUTES)))
        method, suffix = _READ_ROUTES[operation]
        return await request(f"{META_ROOT}/{suffix}", method,
                             params=parameters if method == "GET" else None,
                             body=parameters if method == "POST" else None)

    @mcp.tool(name="kingdee_meta_plan_add_field")
    async def plan_add_field(form_number: str, entity_key: str, name: str,
                             biz_word: str, field_type: str = "TextField",
                             basedata_number: str = "", combo_options: list[dict[str, str]] | None = None) -> dict[str, Any]:
        """预览新增字段；支持常用简单字段、下拉字段及基础资料字段。下拉须提供选项，基础资料须提供编码。"""
        supported = {"TextField", "TextAreaField", "IntegerField", "DecimalField", "DateField", "DateTimeField", "CheckBoxField", "ComboField", "BasedataField"}
        if not form_number.strip() or not entity_key.strip() or not name.strip():
            raise ValueError("form_number、entity_key、name 均不能为空")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,14}", biz_word):
            raise ValueError("biz_word 需为小写字母开头、最多 15 位小写字母/数字/下划线")
        if field_type not in supported:
            raise ValueError("支持的字段类型: " + ", ".join(sorted(supported)))
        if field_type == "BasedataField" and not basedata_number.strip():
            raise ValueError("BasedataField 必须提供 basedata_number")
        if field_type == "ComboField":
            if not combo_options or any(not isinstance(x, dict) or not x.get("label") or not x.get("value") for x in combo_options):
                raise ValueError("ComboField 必须提供含 label、value 的选项")
            if len({x["value"] for x in combo_options}) != len(combo_options):
                raise ValueError("下拉选项 value 不可重复")
        if field_type != "BasedataField" and basedata_number or field_type != "ComboField" and combo_options:
            raise ValueError("字段类型与附加参数不匹配")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
        hits = [x for x in forms.get("data", []) if x.get("formNumber") == form_number]
        if len(hits) != 1:
            raise ValueError("未找到唯一匹配的表单编码")
        dev = await request(f"{META_ROOT}/getDevInfo")
        info = dev.get("data") or {}
        isv = info.get("isvNumber")
        if not isinstance(isv, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", isv) or info.get("standard") is not False:
            raise ValueError("仅支持明确非标准开发商前缀；请先确认开发商信息")
        key, column = f"{isv}_{biz_word}", f"fk_{isv}_{biz_word}"
        try:
            elements = await request(f"{META_ROOT}/property/listElements", "POST", body={"formNumber": form_number})
        except RuntimeError as exc:
            if _is_developer_ownership_error(exc):
                raise ValueError(
                    "当前表单不属于本开发商，不能直接在原始标准单据上新增字段；"
                    "先调用 kingdee_meta_prepare_form_extension 获取应用/页面扩展步骤，"
                    "再对扩展表单重试。"
                ) from exc
            raise
        rows = elements.get("data") or []
        if not any(x.get("category") == "entity" and x.get("key") == entity_key for x in rows):
            raise ValueError("entity_key 未出现在目标表单的实体列表中")
        if any(x.get("key", "").lower() == key.lower() for x in rows):
            raise ValueError("字段标识已存在，不重复添加")
        op = {"op": "add", "target": {"treeType": "entity", "elementType": "field", "parentScope": entity_key, "value": key},
              "value": {"bizWord": biz_word, "fieldType": field_type, "name": name, "fieldKey": key, "columnName": column}}
        if field_type == "BasedataField": op["value"]["basedataNumber"] = basedata_number
        if field_type == "ComboField": op["value"]["comboOptions"] = combo_options
        body = {"formId": hits[0]["formId"], "ops": [op]}
        return {"operation": "modifyMeta", "request_body": body, "field_key": key,
                "confirm_write": _digest({"operation": "modifyMeta", "body": body}),
                "next_step": "核对后调用 commit_write；写入后读取字段及控件验证。"}

    @mcp.tool(name="kingdee_meta_plan_form_changes")
    async def plan_form_changes(form_number: str, ops: list[dict[str, Any]]) -> dict[str, Any]:
        """预览单据实体、界面布局和列表列的结构变更；form_number 精确匹配。仅接受灵基 MetaOp 支持的新增、修改或移动；不执行写入。"""
        if not form_number.strip() or not ops:
            raise ValueError("必须提供表单编码和非空 ops")
        for op in ops:
            if not isinstance(op, dict) or op.get("op") not in {"add", "modify", "move"}:
                raise ValueError("仅支持 add、modify、move；删除需单独处理")
            target = op.get("target") or {}
            tree, element = target.get("treeType"), target.get("elementType")
            if tree not in {"entity", "form"} or element not in {"entity", "field", "control", "widget", "tab", "button", "listbutton", "listcolumn", "listconfig", "listgridview", "commonfiltercolumn", "schemefiltercolumn"}:
                raise ValueError("无效的树或元素类型")
            if op["op"] == "modify" and tree == "entity" and element in {"entity", "field"}:
                raise ValueError("实体及字段属性请使用 setProperties")
            if op["op"] == "move" and not (op.get("extra") or {}).get("destination"):
                raise ValueError("移动操作必须指定 extra.destination")
            if op["op"] == "move" and element not in {"field", "entity", "control", "widget"}:
                raise ValueError("此元素类型的移动操作不受支持")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
        hits = [x for x in forms.get("data", []) if x.get("formNumber") == form_number]
        if len(hits) != 1:
            raise ValueError("未找到唯一匹配的表单")
        body = {"formId": hits[0]["formId"], "ops": ops}
        return {"operation": "modifyMeta", "request_body": body,
                "confirm_write": _digest({"operation": "modifyMeta", "body": body}),
                "next_step": "核对目标和变更后提交；写后读取结构和界面布局核验。"}

    @mcp.tool(name="kingdee_meta_plan_layout")
    async def plan_layout(form_number: str, action: str, element_key: str,
                          parent_key: str, name: str = "", index: int = 0) -> dict[str, Any]:
        """预览布局：add_panel、add_flex_panel、add_tab、add_tab_page 或 move_control；parent_key 从表单布局中读取。"""
        if not all(isinstance(x, str) and x.strip() for x in (form_number, element_key, parent_key)):
            raise ValueError("表单、元素标识和父容器均不能为空")
        if action == "move_control":
            if index < 0: raise ValueError("index 不能为负数")
            op = {"op": "move", "target": {"treeType": "form", "elementType": "control", "value": element_key},
                  "extra": {"destination": parent_key, "index": index}}
        else:
            kinds = {"add_panel": ("control", "FieldsetPanelAp"), "add_flex_panel": ("control", "FlexPanelAp"), "add_tab": ("control", "TabAp"), "add_tab_page": ("tab", "TabPageAp")}
            if action not in kinds or not name.strip():
                raise ValueError("新增布局需要有效 action 和名称")
            element_type, container_type = kinds[action]
            op = {"op": "add", "target": {"treeType": "form", "elementType": element_type,
                                            "value": element_key, "parentScope": parent_key},
                  "value": {"containerType": container_type, "name": name}}
        return await plan_form_changes(form_number, [op])

    @mcp.tool(name="kingdee_meta_plan_operation")
    async def plan_operation(form_number: str, operation_key: str, operation_name: str,
                             operation_type: str = "donothing") -> dict[str, Any]:
        """预览新增单据操作；先查询已有操作和平台支持的操作类型。按钮绑定是后续独立操作，需单独预览和核验。"""
        if not all(isinstance(v, str) and v.strip() for v in (form_number, operation_key, operation_name, operation_type)):
            raise ValueError("表单、操作标识、名称和类型不能为空")
        existing = await request(f"{META_ROOT}/operation/listOperations", "POST", body={"formNumber": form_number})
        types = await request(f"{META_ROOT}/operation/listOperationTypes", "POST", body={"formNumber": form_number})
        body = {"formNumber": form_number, "operationKey": operation_key,
                "operationName": operation_name, "operationType": operation_type}
        return {"operation": "addOperation", "request_body": body,
                "existing_operations": existing, "available_types": types,
                "confirm_write": _digest({"operation": "addOperation", "body": body}),
                "next_step": "核对操作标识未存在且类型有效；写后通过 listOperations 回读。"}

    @mcp.tool(name="kingdee_meta_plan_rule")
    async def plan_rule(form_number: str, rule: dict[str, Any]) -> dict[str, Any]:
        """预览新增界面或业务规则。修改现有表单时请根据实际结构同时提供 itemId 和 mountPoint。"""
        if not form_number.strip() or not isinstance(rule, dict):
            raise ValueError("必须提供表单编码和规则对象")
        if rule.get("ruleType") not in {"formRule", "bizRule"} or not rule.get("itemId") or not rule.get("mountPoint"):
            raise ValueError("需要有效的 ruleType、itemId 和 mountPoint")
        if not isinstance(rule.get("trueActions"), list) or not rule["trueActions"]:
            raise ValueError("trueActions 必须为非空数组")
        body = {**rule, "formNumber": form_number}
        if rule["ruleType"] == "formRule":
            for group in ("trueActions", "falseActions"):
                if group in body:
                    if not isinstance(body[group], list) or any(not isinstance(item, dict) for item in body[group]):
                        raise ValueError(f"{group} 必须为对象数组")
                    normalized = []
                    for index, item in enumerate(body[group], 1):
                        action = dict(item)
                        action_type = action.pop("actionType", None) or action.get("ActionType")
                        if not action_type:
                            raise ValueError("规则动作缺少 ActionType")
                        action["ActionType"] = action_type
                        targets = action.pop("fields", None) or action.get("Fields")
                        if action_type in {"LockFieldAction", "UnlockFieldAction", "ShowFieldAction", "HideFieldAction", "LockControlAction", "UnlockControlAction", "ShowControlAction", "HideControlAction"}:
                            if not isinstance(targets, list) or not targets:
                                raise ValueError("字段或控件动作必须提供 fields（实际元数据 ID）")
                        if targets is not None:
                            if not isinstance(targets, list) or any(not isinstance(x, (str, dict)) for x in targets):
                                raise ValueError("fields 必须为 ID 字符串或对象数组")
                            action["Fields"] = [{"_Type_": "FieldId", "Id": x} if isinstance(x, str) else x for x in targets]
                        action.setdefault("RET", 251)
                        action.setdefault("Seq", index)
                        normalized.append(action)
                    body[group] = normalized
        return {"operation": "addRule", "request_body": body,
                "confirm_write": _digest({"operation": "addRule", "body": body}),
                "next_step": "核对条件和动作后提交；写后使用 listRules 回读。"}

    @mcp.tool(name="kingdee_meta_plan_script")
    async def plan_script(form_number: str, biz_app_id: str, script_number: str,
                          script_name: str, target_type: str, script_content: str = "") -> dict[str, Any]:
        """预览创建 KingScript 记录；空 script_content 使用平台模板。提交后必须按脚本列表回查，不盲目重试。"""
        targets = {"BILL_FORM", "LIST_FORM", "MOBILE_BILL_FORM", "MOBILE_LIST_FORM", "OPERATION", "BASEDATA_CONTROLLER"}
        if not all(isinstance(x, str) and x.strip() for x in (form_number, biz_app_id, script_number, script_name)) or target_type not in targets:
            raise ValueError("需要表单、应用 ID、脚本编号、名称及有效目标类型")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", script_number):
            raise ValueError("脚本编号应以字母开头，最多 64 个字母、数字或下划线")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
        matches = [x for x in forms.get("data", []) if x.get("formNumber") == form_number and x.get("appId") == biz_app_id]
        if len(matches) != 1:
            raise ValueError("表单编码与应用 ID 未唯一匹配")
        existing = await request(f"{META_ROOT}/plugin/queryAvailableScripts", params={"formNumber": form_number, "targetType": target_type})
        if any(str(x.get("scriptNumber", "")).casefold() == script_number.casefold() for x in existing.get("data", []) if isinstance(x, dict)):
            raise ValueError("同编号脚本已存在，先核对后再操作")
        body = {"bizAppId": biz_app_id, "formNumber": form_number, "scriptNumber": script_number,
                "scriptName": script_name, "targetType": target_type}
        if script_content:
            body["scriptContent"] = script_content
        return {"operation": "createScript", "request_body": body,
                "confirm_write": _digest({"operation": "createScript", "body": body}),
                "next_step": "写入后通过 queryAvailableScripts 回读，并核对编译状态。"}

    @mcp.tool(name="kingdee_meta_plan_complex_property")
    async def plan_complex_property(form_number: str, element_key: str,
                                    complex_type: str, data: Any) -> dict[str, Any]:
        """预览 features、comboItems、filter 或 displayProp；读取当前服务端属性定义。comboItems 是全量替换。"""
        properties = {"features": "Features", "comboItems": "Items", "filter": "Filter", "displayProp": "DisplayProp"}
        if not form_number.strip() or not element_key.strip() or complex_type not in properties:
            raise ValueError("需要表单、元素和支持的 complex_type: features、comboItems、filter、displayProp")
        if complex_type == "comboItems":
            if not isinstance(data, list) or not data or any(not isinstance(x, dict) or not x.get("value") or not x.get("caption") for x in data):
                raise ValueError("comboItems 需要非空数组，每项含 value 和 caption；此操作全量替换")
            if len({str(x["value"]) for x in data}) != len(data):
                raise ValueError("下拉选项 value 不可重复")
        elif complex_type == "displayProp":
            if not isinstance(data, str) or not data.strip():
                raise ValueError("displayProp 需要非空字段标识")
        elif not isinstance(data, dict) or not data:
            raise ValueError("features 和 filter 需要非空对象")
        schema = await request(f"{META_ROOT}/property/getPropertySchema", "POST", body={"formNumber": form_number, "elementKey": element_key})
        _assert_properties_editable(schema, {properties[complex_type]: data})
        definition = _editable_properties(schema)[properties[complex_type]]
        body = {"formNumber": form_number, "elementKey": element_key, "complexType": complex_type, "data": data}
        digest = _digest(definition)
        return {"operation": "setComplexProperty", "request_body": body, "property_schema": definition,
                "schema_digest": digest,
                "confirm_write": _digest({"operation": "setComplexProperty", "body": body, "schema": digest}),
                "next_step": "核对当前值和目标值后提交；写后读取对应属性验证。"}

    @mcp.tool(name="kingdee_meta_plan_business_control")
    async def plan_business_control(form_number: str, entity_key: str, changes: dict[str, bool]) -> dict[str, Any]:
        """预览单据主实体的业务控制属性；提交后应回读 BusinessControl 逐项确认。"""
        allowed = {"CodeNumber", "BOTP", "EnableImport", "IsPrint"}
        if not form_number.strip() or not entity_key.strip() or not changes or not set(changes).issubset(allowed) or any(not isinstance(v, bool) for v in changes.values()):
            raise ValueError("需要表单、主实体和非空布尔属性；支持 CodeNumber、BOTP、EnableImport、IsPrint")
        elements = await request(f"{META_ROOT}/property/listElements", "POST", body={"formNumber": form_number})
        if not any(x.get("key") == entity_key and x.get("category") == "entity" and x.get("type") in {"BillEntity", "BaseEntity"} for x in elements.get("data", []) if isinstance(x, dict)):
            raise ValueError("目标不是表单主实体")
        schema = await request(f"{META_ROOT}/property/getPropertySchema", "POST", body={"formNumber": form_number, "elementKey": entity_key})
        _assert_properties_editable(schema, {"BusinessControl": changes})
        definition = _editable_properties(schema)["BusinessControl"]
        body = {"formNumber": form_number, "complexType": "businessControl", "data": changes}
        return {"operation": "setComplexProperty", "request_body": body, "property_schema": definition,
                "confirm_write": _digest({"operation": "setComplexProperty", "body": body}),
                "next_step": "主实体业务控制无并发版本校验；提交前核对当前值，提交后读取 BusinessControl。"}

    @mcp.tool(name="kingdee_meta_plan_plugin")
    async def plan_plugin(form_number: str, class_name: str, target_type: str,
                          plugin_type: str = "JAVA", fpk: str = "", operation_key: str = "",
                          enabled: bool = False, description: str = "") -> dict[str, Any]:
        """预览插件注册；默认禁用。KingScript 必须提供 fpk，操作插件必须提供 operation_key。"""
        targets = {"BILL_FORM", "LIST_FORM", "MOBILE_BILL_FORM", "MOBILE_LIST_FORM", "OPERATION", "BASEDATA_CONTROLLER", "REPORT_FORM"}
        if not form_number.strip() or not class_name.strip() or target_type not in targets or plugin_type not in {"JAVA", "KINGSCRIPT"}:
            raise ValueError("表单、类名、目标类型或插件类型无效")
        if target_type == "REPORT_FORM":
            forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
            hits = [x for x in forms.get("data", []) if str(x.get("formNumber", "")).casefold() == form_number.casefold()]
            if len(hits) != 1 or hits[0].get("modelType") != "ReportFormModel":
                raise ValueError("REPORT_FORM 插件只能注册到已确认的报表页面")
        if plugin_type == "KINGSCRIPT" and not fpk.strip():
            raise ValueError("KingScript 插件必须提供 fpk")
        if target_type == "OPERATION" and not operation_key.strip():
            raise ValueError("操作插件必须提供 operation_key")
        if target_type == "BASEDATA_CONTROLLER":
            forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
            hits = [x for x in forms.get("data", []) if x.get("formNumber") == form_number]
            if len(hits) != 1 or hits[0].get("modelType") != "BaseFormModel":
                raise ValueError("基础资料控制器仅可注册到已确认的基础资料表单")
        if plugin_type == "KINGSCRIPT":
            scripts = await request(f"{META_ROOT}/plugin/queryAvailableScripts", params={"formNumber": form_number, "targetType": target_type})
            if not any(x.get("className") == class_name and str(x.get("fpk") or "") == fpk for x in scripts.get("data", []) if isinstance(x, dict)):
                raise ValueError("脚本路径和 fpk 未在目标表单及目标类型的可用脚本列表中匹配")
        existing = await request(f"{META_ROOT}/plugin/queryEditable", params={"formNumber": form_number})
        if any(x.get("className") == class_name and x.get("location") == target_type and (x.get("operationKey") or "") == operation_key for x in existing.get("data", []) if isinstance(x, dict)):
            raise ValueError("插件已存在，先回读确认")
        registered = await request(f"{META_ROOT}/getFormPlugins", params={"formNumber": form_number})
        if any(str(x.get("className")) == class_name for x in (registered.get("data") or []) if isinstance(x, dict)):
            raise ValueError("该插件类已注册到目标表单，先回读确认；调整启用状态请用插件修改接口")
        # 报表页面的数据插件在平台上按“页面插件”注册，接口枚举值为 BILL_FORM。
        wire_target = "BILL_FORM" if target_type == "REPORT_FORM" else target_type
        body = {"formNumber": form_number, "className": class_name, "targetType": wire_target,
                "pluginType": plugin_type, "enabled": str(bool(enabled)).lower(), "description": description}
        if fpk: body["fpk"] = fpk
        if operation_key: body["operationKey"] = operation_key
        return {"operation": "registerPlugin", "request_body": body,
                "confirm_write": _digest({"operation": "registerPlugin", "body": body}),
                "next_step": "提交后查询可编辑插件，核对类型、目标、启用状态和脚本标识。"}

    @mcp.tool(name="kingdee_meta_plan_create_report")
    async def plan_create_report(app_id: str, unit_id: str, form_number: str, name: str,
                                 template_number: str = "bos_rpttpl") -> dict[str, Any]:
        """预览创建报表；校验开发商前缀、已有页面和模板；应用/分组标识须由调用方核对。"""
        app_id, unit_id, form_number, name = (v.strip() for v in (app_id, unit_id, form_number, name))
        if not all((app_id, unit_id, form_number, name, template_number)):
            raise ValueError("应用、功能分组、编码、名称和模板均不能为空")
        dev = await request(f"{META_ROOT}/getDevInfo")
        prefix = str((dev.get("data") or {}).get("isvNumber") or "").strip()
        if not prefix or not form_number.casefold().startswith(prefix.casefold() + "_"):
            raise ValueError("报表编码必须使用当前开发商前缀")
        if len(form_number) > 25 or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", form_number):
            raise ValueError("报表编码须为不超过25位的字母、数字、下划线")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
        if any(str(x.get("formNumber", "")).casefold() == form_number.casefold() for x in forms.get("data") or [] if isinstance(x, dict)):
            raise ValueError("报表编码已存在，请勿重复创建")
        templates = await request(f"{META_ROOT}/form/template/public", "POST", body={"modelType": "ReportFormModel"})
        if not any(x.get("number") == template_number and x.get("modelType") == "ReportFormModel" for x in (templates.get("data") or {}).get("templates", []) if isinstance(x, dict)):
            raise ValueError("报表模板未出现在当前环境公共模板列表")
        body = {"bizAppId": app_id, "bizUnitId": unit_id, "modelType": "ReportFormModel",
                "formNumber": form_number, "formName": name, "device": "pc", "templateNumber": template_number}
        return {"operation": "createPage", "request_body": body,
                "confirm_write": _digest({"operation": "createPage", "body": body}),
                "warning": "应用和功能分组归属须以当前环境已读回的标识核对；创建后需独立回读，空报表不具备查询能力。"}

    @mcp.tool(name="kingdee_meta_set_plugin_enabled")
    async def set_plugin_enabled(form_number: str, class_name: str, enabled: bool, target_type: str = "BILL_FORM") -> Any:
        """启用或停用已注册的插件；报表数据插件用 BILL_FORM（页面插件）。"""
        form_number, class_name = (form_number or "").strip(), (class_name or "").strip()
        if not form_number or not class_name:
            raise ValueError("form_number、class_name 均不能为空")
        if target_type not in {"BILL_FORM", "LIST_FORM", "MOBILE_BILL_FORM", "MOBILE_LIST_FORM", "OPERATION", "BASEDATA_CONTROLLER"}:
            raise ValueError("target_type 无效")
        registered = await request(f"{META_ROOT}/getFormPlugins", params={"formNumber": form_number})
        if not any(str(x.get("className")) == class_name for x in (registered.get("data") or []) if isinstance(x, dict)):
            raise ValueError("该插件类未注册在目标表单上，先调用 kingdee_meta_plan_plugin 注册")
        body = {"formNumber": form_number, "className": class_name,
                "enabled": str(bool(enabled)).lower(), "targetType": target_type}
        result = await request(f"{META_ROOT}/plugin/update", "POST", body=body)
        return {"form_number": form_number, "class_name": class_name, "enabled": bool(enabled), "result": result}

    @mcp.tool(name="kingdee_meta_describe_report")
    async def describe_report(form_number: str, expected_filter_fields: list[str] | None = None) -> dict[str, Any]:
        """只读检查报表页面：实体字段、列表列、过滤控件、已挂插件，并给出取数能力缺口提示。"""
        form_number = (form_number or "").strip()
        if not form_number:
            raise ValueError("报表编码不能为空")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
        hits = [x for x in forms.get("data", []) if str(x.get("formNumber", "")).casefold() == form_number.casefold()]
        if len(hits) != 1:
            raise ValueError("未找到唯一匹配的报表页面")
        form = hits[0]
        if form.get("modelType") != "ReportFormModel":
            raise ValueError("目标页面不是报表（ReportFormModel）")
        elements = await request(f"{META_ROOT}/property/listElements", "POST", body={"formNumber": form_number})
        rows = elements.get("data") or []
        fields = [x for x in rows if x.get("category") == "field"]
        controls = [x for x in rows if x.get("category") == "control"]
        entities = [x for x in rows if x.get("category") == "entity"]
        props = await request(f"{META_ROOT}/property/getProperties", "POST", body={"formNumber": form_number, "elementKey": form_number})
        plugin_value = ((props.get("data") or {}).get("Plugins")) or "[]"
        try:
            plugins = json.loads(plugin_value) if isinstance(plugin_value, str) else plugin_value
        except ValueError:
            plugins = []
        class_names = [str(p.get("className") or "") for p in plugins if isinstance(p, dict)]
        readiness: list[str] = []
        if not fields:
            readiness.append("报表没有任何字段，先调用 kingdee_meta_plan_report_fields 增加列。")
        if not any(x.get("type") == "EntryFieldAp" for x in controls):
            readiness.append("未发现列表列控件；列也可能由查询插件 getColumns 动态提供，需运行页面验证。")
        if not any("ReportListDataPlugin" in c or "ReportDataPlugin" in c for c in class_names):
            readiness.append("无法仅凭插件类名确认数据插件；需核对 REPORT_QUERY_PLUGIN 注册及运行结果。")
        return {
            "form_number": form_number,
            "form_name": form.get("formName"),
            "app_number": form.get("appNumber"),
            "model_type": form.get("modelType"),
            "entities": [{"key": x.get("key"), "type": x.get("type"), "name": x.get("name")} for x in entities],
            "fields": [{"key": x.get("key"), "type": x.get("type"), "name": x.get("name")} for x in fields],
            "list_columns": [{"key": x.get("key"), "type": x.get("type")} for x in controls if x.get("type") == "EntryFieldAp"],
            "filter_controls": [{"key": x.get("key"), "type": x.get("type")} for x in controls if "Filter" in str(x.get("type"))],
            "filter_layout": _report_filter_layout(rows, form_number, expected_filter_fields or []),
            "plugins": class_names,
            "readiness": readiness,
        }

    @mcp.tool(name="kingdee_meta_plan_report_filters")
    async def plan_report_filters(form_number: str, filter_fields: list[str],
                                  filter_config: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """预览完整报表过滤配置；同时配置过滤字段定义和常用过滤控件，避免只写 ShowFilterFields 导致页面无筛选项。"""
        form_number = (form_number or "").strip()
        if not form_number or not isinstance(filter_fields, list):
            raise ValueError("需要报表编码及字段标识数组")
        keys = [str(x).strip() for x in filter_fields if str(x).strip()]
        if not keys or len(keys) != len(filter_fields) or len(set(keys)) != len(keys):
            raise ValueError("filter_fields 必须是无空项、无重复项的字段标识数组")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
        hits = [x for x in forms.get("data", []) if str(x.get("formNumber", "")).casefold() == form_number.casefold()]
        if len(hits) != 1 or hits[0].get("modelType") != "ReportFormModel":
            raise ValueError("未找到唯一匹配的报表页面")
        result = await request(f"{META_ROOT}/property/listElements", "POST", body={"formNumber": form_number})
        rows = result.get("data") or []
        known = {str(x.get("key") or "") for x in rows if x.get("category") == "field"}
        unknown = [key for key in keys if key not in known]
        if unknown:
            raise ValueError(f"以下标识不是该报表的字段：{'、'.join(unknown)}")
        if not any(x.get("type") == "ReportFilterAp" for x in rows):
            raise ValueError("该页面没有报表过滤控件（ReportFilterAp）")
        if filter_config is None:
            filter_config = []
            for key in keys:
                field = next(x for x in rows if x.get("category") == "field" and x.get("key") == key)
                item: dict[str, Any] = {"fieldPath": key, "displayName": field.get("name"), "fieldType": field.get("type")}
                filter_config.append(item)
        config_keys = [str(x.get("fieldPath") or "").strip() for x in filter_config if isinstance(x, dict)]
        if len(config_keys) != len(filter_config) or config_keys != keys:
            raise ValueError("filter_config 的 fieldPath 必须与 filter_fields 完全一致且顺序相同")
        supported_types = {"TextField", "IntegerField", "BigIntField", "DecimalField", "DateField", "DateTimeField",
                           "DateRangeField", "TimeField", "TimeRangeField", "CheckBoxField", "ComboField",
                           "MulComboField", "CheckBoxGroupField", "BasedataField", "MulBasedataField", "OrgField",
                           "UserField", "CurrencyField", "UnitField", "MaterielField", "CustomerField"}
        for item in filter_config:
            key = str(item.get("fieldPath") or "").strip()
            field = next((x for x in rows if x.get("category") == "field" and x.get("key") == key), None)
            if not field:
                raise ValueError(f"字段 {key} 不存在")
            if not item.get("displayName") or item.get("fieldType") not in supported_types:
                raise ValueError(f"字段 {key} 缺少 displayName 或 fieldType 不受支持")
            if item.get("fieldType") != field.get("type"):
                raise ValueError(f"字段 {key} 类型为 {field.get('type')}，与配置类型 {item.get('fieldType')} 不一致")
        filter_entries = []
        for item in filter_config:
            key = str(item["fieldPath"]).strip()
            label = str(item.get("displayName") or "").strip()
            filter_entries.append({
                "key": key, "fieldName": key, "keyCaption": label,
                "fieldCaption": label, "dataSourceId": "", "dataSourceCaption": "",
                "compareTypeId": "", "compareTypeCaption": "",
            })
        body = {"formNumber": form_number, "elementKey": "reportfilterap", "properties": {
            "ShowFilterFields": json.dumps(keys, ensure_ascii=False),
            "ReportFilterFieldConfig": {"reportFilterFields": filter_entries},
        }}
        schema = await request(f"{META_ROOT}/property/getPropertySchema", "POST", body={
            "formNumber": form_number, "elementKey": "reportfilterap"})
        _assert_properties_editable(schema, body["properties"])
        digest = _digest(schema)
        return {"operation": "setReportFilterProperties", "request_body": body,
                "schema_digest": digest,
                "confirm_write": _digest({"operation": "setReportFilterProperties", "body": body, "schema": digest}),
                "filter_layout": _report_filter_layout(rows, form_number, keys),
                "next_step": "提交后回读 ShowFilterFields 与 ReportFilterFieldConfig；若接口报告失败，先回读再决定是否重试。由用户刷新页面验证实际筛选。"}

    @mcp.tool(name="kingdee_meta_plan_report_fields")
    async def plan_report_fields(form_number: str, entity_key: str, fields: list[dict[str, Any]]) -> dict[str, Any]:
        """预览给报表批量加字段；fields 每项含 biz_word、name、field_type。只生成 modifyMeta 计划，不写入。"""
        supported = {"TextField", "TextAreaField", "IntegerField", "DecimalField", "DateField", "DateTimeField", "CheckBoxField"}
        form_number, entity_key = (form_number or "").strip(), (entity_key or "").strip()
        if not form_number or not entity_key:
            raise ValueError("form_number、entity_key 均不能为空")
        if not isinstance(fields, list) or not fields:
            raise ValueError("fields 必须是非空数组")
        forms = await request(f"{META_ROOT}/queryForms", params={"keyword": form_number})
        hits = [x for x in forms.get("data", []) if str(x.get("formNumber", "")).casefold() == form_number.casefold()]
        if len(hits) != 1 or hits[0].get("modelType") != "ReportFormModel":
            raise ValueError("未找到唯一匹配的报表页面")
        dev = await request(f"{META_ROOT}/getDevInfo")
        info = dev.get("data") or {}
        isv = info.get("isvNumber")
        if not isinstance(isv, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", isv) or info.get("standard") is not False:
            raise ValueError("仅支持明确非标准开发商前缀；请先确认开发商信息")
        elements = await request(f"{META_ROOT}/property/listElements", "POST", body={"formNumber": form_number})
        rows = elements.get("data") or []
        if not any(x.get("category") == "entity" and x.get("key") == entity_key for x in rows):
            raise ValueError("entity_key 未出现在目标报表的实体列表中")
        existing = {str(x.get("key", "")).casefold() for x in rows}
        ops, added, seen = [], [], set()
        for item in fields:
            if not isinstance(item, dict):
                raise ValueError("fields 每一项必须是对象")
            biz_word = str(item.get("biz_word") or "").strip()
            name = str(item.get("name") or "").strip()
            field_type = str(item.get("field_type") or "TextField").strip()
            if not re.fullmatch(r"[a-z][a-z0-9_]{0,14}", biz_word):
                raise ValueError(f"biz_word 不合法：{biz_word}（小写字母开头，最多 15 位）")
            if not name:
                raise ValueError(f"字段 {biz_word} 缺少 name")
            if field_type not in supported:
                raise ValueError(f"不支持的字段类型：{field_type}")
            key = f"{isv}_{biz_word}"
            if key.casefold() in existing or key.casefold() in seen:
                raise ValueError(f"字段标识已存在或重复：{key}")
            seen.add(key.casefold())
            ops.append({"op": "add", "target": {"treeType": "entity", "elementType": "field", "parentScope": entity_key, "value": key},
                        "value": {"bizWord": biz_word, "fieldType": field_type, "name": name, "fieldKey": key,
                                  "columnName": f"fk_{isv}_{biz_word}"}})
            added.append({"key": key, "name": name, "type": field_type})
        body = {"formId": hits[0]["formId"], "ops": ops}
        return {"operation": "modifyMeta", "request_body": body, "fields": added,
                "confirm_write": _digest({"operation": "modifyMeta", "body": body}),
                "next_step": "提交后回读字段与列控件；报表列表是否需要单独加列控件以实际回读为准。"}

    @mcp.tool(name="kingdee_meta_plan_write")
    async def plan_write(operation: str, request_body: dict[str, Any]) -> dict[str, Any]:
        """生成结构、建模、属性、操作、规则或插件注册请求的预览；不执行写入。写后应读取核对。"""
        if operation not in _WRITE_ROUTES:
            raise ValueError("operation 不在支持的写入接口中")
        if not isinstance(request_body, dict) or not request_body:
            raise ValueError("request_body 必须是非空 JSON 对象")
        if operation in {"setProperties", "setReportFilterProperties"}:
            names = request_body.get("properties")
            if not isinstance(names, dict) or not names:
                raise ValueError("setProperties 的 properties 必须是非空对象")
            form_number, element_key = request_body.get("formNumber"), request_body.get("elementKey")
            if not form_number or not element_key:
                raise ValueError("setProperties 必须提供 formNumber 和 elementKey")
            schema = await request(f"{META_ROOT}/property/getPropertySchema", "POST", body={
                "formNumber": form_number, "elementKey": element_key,
            })
            _assert_properties_editable(schema, names)
            # Return the schema for human/model review. The write step requires
            # this exact schema digest to be supplied again as schema_digest.
            return {"operation": operation, "request_body": request_body,
                    "schema": schema, "schema_digest": _digest(schema),
                    "confirm_write": _digest({"operation": operation, "body": request_body,
                                               "schema": _digest(schema)})}
        return {"operation": operation, "request_body": request_body,
                "confirm_write": _digest({"operation": operation, "body": request_body})}

    @mcp.tool(name="kingdee_meta_commit_write")
    async def commit_write(operation: str, request_body: dict[str, Any], confirm_write: str,
                           schema_digest: str = "") -> Any:
        """执行已预览的元数据写入；确认摘要必须与 plan_write 返回值一致。"""
        if operation not in _WRITE_ROUTES:
            raise ValueError("operation 不在支持的写入接口中")
        if not confirm_write:
            raise ValueError("缺少 plan_write 返回的 confirm_write")
        if operation in {"setProperties", "setReportFilterProperties"}:
            form_number, element_key = request_body.get("formNumber"), request_body.get("elementKey")
            names = request_body.get("properties")
            if not form_number or not element_key or not isinstance(names, dict) or not names:
                raise ValueError("setProperties 请求体不完整")
            schema = await request(f"{META_ROOT}/property/getPropertySchema", "POST", body={
                "formNumber": form_number, "elementKey": element_key,
            })
            _assert_properties_editable(schema, names)
            current_digest = _digest(schema)
            expected = _digest({"operation": operation, "body": request_body, "schema": current_digest})
            if not schema_digest or schema_digest != current_digest:
                raise ValueError("属性定义已变化或未传 schema_digest；请重新 plan_write 并核对属性可编辑状态")
        elif operation == "setComplexProperty" and schema_digest:
            prop = {"features": "Features", "comboItems": "Items", "filter": "Filter", "displayProp": "DisplayProp"}.get(request_body.get("complexType"))
            if not prop or not request_body.get("formNumber") or not request_body.get("elementKey"):
                raise ValueError("复杂属性预览请求不完整")
            schema = await request(f"{META_ROOT}/property/getPropertySchema", "POST", body={
                "formNumber": request_body["formNumber"], "elementKey": request_body["elementKey"]})
            _assert_properties_editable(schema, {prop: request_body.get("data")})
            current_digest = _digest(_editable_properties(schema)[prop])
            if schema_digest != current_digest:
                raise ValueError("属性定义或当前值已变化，请重新预览")
            expected = _digest({"operation": operation, "body": request_body, "schema": current_digest})
        else:
            expected = _digest({"operation": operation, "body": request_body})
        if confirm_write != expected:
            raise ValueError("confirm_write 与当前请求不匹配；请重新 plan_write")
        method, route = _WRITE_ROUTES[operation]
        payload = request_body
        if operation == "setComboItems":
            if not request_body.get("formNumber") or not request_body.get("elementKey") or not isinstance(request_body.get("items"), list):
                raise ValueError("setComboItems 需要 formNumber、elementKey 和 items 数组")
            payload = {"formNumber": request_body["formNumber"], "elementKey": request_body["elementKey"],
                       "complexType": "comboItems", "data": request_body["items"]}
        api_error = ""
        try:
            result = await request(route, method, body=payload)
        except RuntimeError as exc:
            if operation != "setReportFilterProperties":
                raise
            api_error = str(exc)
            result = None
        if operation == "setReportFilterProperties":
            form_number, element_key = request_body.get("formNumber"), request_body.get("elementKey")
            expected_properties = request_body.get("properties") or {}
            actual_show = await request(f"{META_ROOT}/property/getProperties", "POST", body={
                "formNumber": form_number, "elementKey": element_key, "propertyNames": ["ShowFilterFields"]})
            actual_config = await request(f"{META_ROOT}/property/getProperties", "POST", body={
                "formNumber": form_number, "elementKey": element_key, "propertyNames": ["ReportFilterFieldConfig"]})
            show_value = ((actual_show.get("data") or {}).get("showFilterFields"))
            try:
                show_keys = json.loads(show_value) if isinstance(show_value, str) else show_value
            except ValueError:
                show_keys = None
            config_value = ((actual_config.get("data") or {}).get("reportFilterFieldConfig") or {})
            actual_entries = config_value.get("reportFilterFields") or []
            expected_entries = (expected_properties.get("ReportFilterFieldConfig") or {}).get("reportFilterFields") or []
            actual_signature = [(x.get("key"), x.get("fieldName"), x.get("keyCaption"), x.get("fieldCaption"))
                                for x in actual_entries if isinstance(x, dict)]
            expected_signature = [(x.get("key"), x.get("fieldName"), x.get("keyCaption"), x.get("fieldCaption"))
                                  for x in expected_entries if isinstance(x, dict)]
            if show_keys != expected_properties.get("ShowFilterFields") and show_keys != json.loads(expected_properties.get("ShowFilterFields", "[]")):
                raise RuntimeError(f"过滤字段回读不一致；写入接口信息：{api_error or '无错误'}")
            if actual_signature != expected_signature:
                raise RuntimeError(f"过滤配置回读不一致；写入接口信息：{api_error or '无错误'}")
            if api_error:
                result = {"status": True, "message": "写入接口返回失败提示，但目标过滤配置已通过回读确认。",
                          "api_message": api_error}
        return {"write_result": result, "verification_required": True,
                "readback_verified": operation == "setReportFilterProperties",
                "next_step": "写入后请重新读取表单结构/属性，核对实际结果；失败时先回读，避免重复写入。"}

    @mcp.tool(name="kingdee_meta_get_export_files")
    async def get_export_files(form_number: str) -> Any:
        """读取元数据导出结果（可能包含 Base64 文件内容）；不会写入本地目录。大文件可能超过响应上限。"""
        if not form_number.strip():
            raise ValueError("form_number 不能为空")
        return await request(f"{META_ROOT}/getMetadataExportFiles", params={"formNumber": form_number})
