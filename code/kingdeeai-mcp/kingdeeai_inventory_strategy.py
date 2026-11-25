"""只读核对库存制造策略，并阻止已实测不生效的官方更新路径。"""
from collections import Counter
import json
from typing import Any, Awaitable, Callable


_INVENTORY_INFO_ENTITY = 'bd_materialinventoryinfo'


def build_inventory_info_integration_script(
        entity_number: str = _INVENTORY_INFO_ENTITY,
        mapped_fields: list[str] | None = None) -> dict[str, Any]:
    """Build the KingScript target-data processor from the community batch-save pattern."""
    if entity_number != _INVENTORY_INFO_ENTITY:
        raise ValueError(f'仅支持 {_INVENTORY_INFO_ENTITY}，不生成其他目标对象脚本')
    required = {'masterid', 'createorg', 'manustrategy'}
    mapped = set(required if mapped_fields is None else mapped_fields)
    missing = sorted(required - mapped)
    if missing:
        raise ValueError('映射字段缺少：' + ', '.join(missing))

    script = '''var data = {"_tars": _tars};

var masteridList = [];
for (var i = 0; i < _tars.length; i++) {
    var masterid = _tars[i].masterid;
    masteridList[i] = masterid;
    if (_tars[i].id == null) {
        _tars[i].id = new_int_id();
    }
    _tars[i].type = "INSERT";
}

SELECT @@listm[] = (fid, fmasterid, fcreateorgid, fctrlstrategy)
FROM $tar.T_BD_MATERIALINVINFO@sys
WHERE fmasterid IN (@@masteridList :: BIGINT);

for (var i = 0; i < _tars.length; i++) {
    for (var j = 0; j < listm.length; j++) {
        if (listm[j].fmasterid == _tars[i].masterid &&
            listm[j].fcreateorgid == String(_tars[i].createorg)) {
            // Preserve the existing inventory control strategy while updating the mapped manufacturing strategy.
            _tars[i].ctrlstrategy = listm[j].fctrlstrategy;
            _tars[i].id = listm[j].fid;
            _tars[i].type = "UPDATE";
            continue;
        }
    }
}

var results = $batch_action(
    "bd_materialinventoryinfo",
    _tars,
    "id",
    {"$": ["masterid", "createorg"]},
    "save"
);'''
    return {
        'read_only': True,
        'target_entity': _INVENTORY_INFO_ENTITY,
        'mode': 'KingScript target data processor; generated only, not submitted or executed',
        'required_mapping_fields': sorted(required),
        'mapping_notes': [
            'masterid：物料主档主键；createorg：创建组织。二者共同定位现有库存信息记录。',
            'manustrategy：在集成方案映射中设置为目标制造策略（dydev 已核对 MTO20 的名称为“按订单生产，隔离库存”）；基础资料引用的实际映射值须由方案字段映射验证。',
            '脚本匹配到已有记录时沿用 fid 并标记 UPDATE，同时保留已有 ctrlstrategy。帖子示例会把未匹配项保留为 INSERT；执行前必须确认输入清单与目标组织下的库存信息逐条唯一匹配，避免意外新增。',
        ],
        'target_data_script': script,
        'execution_api': '/cm/integration/execute',
        'execution_status': '当前租户目录标记为未发布，MCP 无法执行集成方案；请先在平台发布路由并配置集成方案。',
        'verification': '集成执行后使用 kingdee_inventory_strategy_audit 按完整物料编码清单逐条回读；所有目标项都应为 match，且无 missing/ambiguous。',
    }


def register_data_integration_executor(mcp: Any, execute: Callable[..., Awaitable[Any]],
                                      is_published: Callable[[], bool]) -> None:
    """Expose the tenant's generic integration endpoint with explicit write and publication gates."""
    @mcp.tool(name='kingdee_data_integration_execute')
    async def execute_data_integration(param_json: str, confirm_write: str = '') -> Any:
        """执行已发布的数据集成方案。写操作；param_json 必须是平台方案要求的 JSON 字符串，确认时 confirm_write='/cm/integration/execute'。"""
        if confirm_write != '/cm/integration/execute':
            raise ValueError("这是会执行数据集成的写操作；确认执行时将 confirm_write 设为 '/cm/integration/execute'，未发送请求。")
        if not is_published():
            raise RuntimeError('当前租户 /cm/integration/execute 路由未发布（enabled=0）；未发送请求。先在租户发布该路由。')
        if not isinstance(param_json, str) or not param_json.strip():
            raise ValueError('param_json 不能为空，且必须是 JSON 字符串')
        try:
            json.loads(param_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f'param_json 不是有效 JSON：{exc.msg}') from exc
        return await execute(body={'param': param_json}, confirm_write='/cm/integration/execute')


def validate_inventory_strategy_write(path: str, body: Any) -> None:
    if path != '/v2/sbd/bd_materialinventoryinfo/batchUpdate':
        return
    def has_strategy(value: Any) -> bool:
        if isinstance(value, dict):
            return any(str(k).lower() in {'manustrategy', 'manustrategy_number', 'manustrategy_id'}
                       or has_strategy(v) for k, v in value.items())
        return isinstance(value, list) and any(has_strategy(x) for x in value)
    if has_strategy(body):
        raise ValueError('当前版本该官方更新接口不会保存制造策略，未发送请求；需使用验证过的保存方式并回读。')


async def audit_inventory_strategy(call: Callable[..., Awaitable[Any]], material_numbers: list[str],
                                   expected_strategy: str, createorg_id: str = '') -> dict[str, Any]:
    if not isinstance(material_numbers, list) or not material_numbers or len(material_numbers) > 1000:
        raise ValueError('material_numbers 须包含 1-1000 个物料编码')
    if any(not isinstance(x, str) or not x.strip() for x in material_numbers):
        raise ValueError('物料编码不能为空')
    codes = [x.strip() for x in material_numbers]
    if len(set(codes)) != len(codes):
        raise ValueError('物料编码不能重复')
    expected = (expected_strategy or '').strip()
    if not expected:
        raise ValueError('expected_strategy 不能为空')
    matches: dict[str, list[dict[str, Any]]] = {code: [] for code in codes}
    for start in range(0, len(codes), 50):
        batch = codes[start:start + 50]
        filters: dict[str, Any] = {'number': batch}
        if createorg_id:
            filters['createorg_id'] = [str(createorg_id)]
        response = await call(api_id_or_number='1859774633901840384', body={'data': filters, 'pageNo': 1, 'pageSize': 200})
        data = response.get('data') if isinstance(response, dict) else None
        if not isinstance(data, dict) or response.get('status') is False:
            raise RuntimeError('库存信息查询失败，不能将失败结果计为未找到')
        if data.get('lastPage') is not True:
            raise RuntimeError('库存信息查询分页未结束，不能判定全部结果；请缩小范围')
        for row in data.get('rows') or []:
            if isinstance(row, dict) and row.get('masterid_number') in matches:
                matches[row['masterid_number']].append(row)
    items = []
    for code in codes:
        rows = matches[code]
        state = ('missing' if not rows else 'ambiguous' if len(rows) != 1 else
                 'match' if rows[0].get('manustrategy_number') == expected else 'mismatch')
        items.append({'material_number': code, 'state': state,
                      'records': [{'id': x.get('id'), 'strategy_number': x.get('manustrategy_number'),
                                   'strategy_name': x.get('manustrategy_name'), 'status': x.get('status')}
                                  for x in rows]})
    counts = Counter(x['state'] for x in items)
    return {'read_only': True, 'expected_strategy': expected, 'createorg_id': createorg_id or None,
            'counts': {key: counts.get(key, 0) for key in ('match', 'mismatch', 'missing', 'ambiguous')},
            'items': items,
            'note': '同编码多条记录标为 ambiguous；未指定创建组织时，不能以单条结果代替对目标组织的确认。'}


def register_inventory_strategy_tools(mcp: Any, call: Callable[..., Awaitable[Any]]) -> None:
    @mcp.tool(name='kingdee_inventory_strategy_audit')
    async def audit(material_numbers: list[str], expected_strategy: str, createorg_id: str = '') -> dict[str, Any]:
        """只读批量核对物料库存制造策略；可按创建组织 ID 缩小范围，重复记录明确标记。"""
        return await audit_inventory_strategy(call, material_numbers, expected_strategy, createorg_id)

    @mcp.tool(name='kingdee_inventory_info_build_integration_script')
    def build_integration_script(entity_number: str = _INVENTORY_INFO_ENTITY,
                                 mapped_fields: list[str] | None = None) -> dict[str, Any]:
        """按金蝶云社区批量集成帖子生成物料库存信息目标数据处理 KingScript；只生成脚本，不执行或写入。"""
        return build_inventory_info_integration_script(entity_number, mapped_fields)
