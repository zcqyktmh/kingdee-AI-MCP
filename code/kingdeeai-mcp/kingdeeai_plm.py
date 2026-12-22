"""PLM actions backed by Kingdee's standard APIs; no direct database writes."""
from typing import Any, Awaitable, Callable
from urllib.parse import urlsplit

_BLOCKED_MATERIAL_ID = "2499781775388071936"
_BLOCKED_MATERIAL_NUMBER = "material/batch_query_details_xk"
_BLOCKED_MATERIAL_PATH = "/plmmm/material/batch_query_details"
_MATERIAL_GATE_MESSAGE = (
    "PLM 研发物料独立查询暂未开放：产品库读取权限尚未通过验收。"
    "未发送任何请求，也不会切换到其他接口。"
)


def require_verified_plm_read(*, api_id: str = "", number: str = "", path: str = "") -> None:
    """Block the unaccepted material read before authentication or transport."""
    route = urlsplit(path).path.rstrip("/").casefold()
    if (str(api_id).strip() == _BLOCKED_MATERIAL_ID
            or str(number).strip().casefold() == _BLOCKED_MATERIAL_NUMBER
            or route.endswith(_BLOCKED_MATERIAL_PATH)):
        raise ValueError(_MATERIAL_GATE_MESSAGE)

_OPERATIONS = {
    'query_bom': ('2499781773341251584', '查询产品 BOM 详情', False, 'bom/query_bom_detail_xk'),
    'query_materials': (_BLOCKED_MATERIAL_ID, '批量查询研发物料明细', False, _BLOCKED_MATERIAL_NUMBER),
    'query_documents': ('2274376519537144832', '按版本 ID 查询研发文档', False, 'getDocumentList_xk'),
    'query_class_attributes': ('2274376521214867456', '按 ID 查询分类属性', False, 'getClassAttributeList_xk'),
    'query_cad': ('2483836672769272832', '查询 CAD 文档信息', False, 'document/queryCadInfo_xk'),
    'create_product_library': ('2348303583746737152', '按模板新增产品库', True, 'productlib/add_xk'),
    'update_product_library': ('2348303586682750976', '修改产品库基本信息', True, 'productlib/update_xk'),
    'create_materials': ('2347578905835095040', '批量新增研发物料', True, 'material/batchAdd_xk'),
    'create_documents': ('2483836674472171520', '批量新增研发文档', True, 'document/batchAdd_xk'),
}


def list_plm_capabilities() -> dict[str, Any]:
    operations = []
    for key, (api_id, label, write, _) in _OPERATIONS.items():
        item = {'operation': key, 'name': label, 'write': write, 'official_api_id': api_id,
                'spec_tool': 'get_official_standard_api_spec',
                'execution_enabled': key != 'query_materials'}
        if key == 'query_materials':
            item['note'] = ('测试环境的标准批量查询缺少服务端权限插件 MaterialRevisionQueryPermPlugin；'
                            '执行入口暂时阻断，不自动回退。恢复前须验证产品库读权限正反例。')
        operations.append(item)
    return {'operations': operations,
            'note': '目录存在不代表本租户版本、发布或授权可用。先按 official_api_id 查看官方参数；'
                    '业务模型、分类维护、流程和权限未在此工具声明为可写。'}


async def execute_plm_operation(call: Callable[..., Awaitable[Any]], operation: str,
                                body: dict[str, Any], confirm_write: str = '') -> Any:
    if operation not in _OPERATIONS:
        raise ValueError('未知 PLM 操作；先调用 kingdee_plm_capabilities 查看支持范围')
    if not isinstance(body, dict) or not body:
        raise ValueError('body 必须是非空 JSON 对象；先查官方接口参数')
    api_id, _, write, api_number = _OPERATIONS[operation]
    if operation == 'query_bom' and not any(body.get(k) for k in ('fid', 'bomCode')):
        raise ValueError('查询 BOM 必须提供 fid 或 bomCode')
    require_verified_plm_read(api_id=api_id, number=api_number)
    if operation in ('query_documents', 'query_class_attributes'):
        data = body.get('data')
        if not isinstance(data, dict) or not data.get('ids'):
            raise ValueError('必须提供非空 data.ids，避免无目标查询')
    if write and confirm_write != operation:
        raise ValueError(f'写操作要求 confirm_write={operation}；请求未发送')
    args = {'api_id_or_number': api_id, 'body': body}
    if write:
        args['confirm_write'] = api_number
    return await call(**args)


def register_plm_tools(mcp: Any, call: Callable[..., Awaitable[Any]]) -> None:
    @mcp.tool(name='kingdee_plm_capabilities')
    def capabilities() -> dict[str, Any]:
        """列出 PLM 官方接口操作、接口 ID、写入边界和已知版本限制。"""
        return list_plm_capabilities()

    @mcp.tool(name='kingdee_plm_execute')
    async def execute(operation: str, body: dict[str, Any], confirm_write: str = '') -> Any:
        """直接调用支持的 PLM 官方 API；body 按官方规格填写，写入时 confirm_write 必须等于 operation。"""
        return await execute_plm_operation(call, operation, body, confirm_write)
