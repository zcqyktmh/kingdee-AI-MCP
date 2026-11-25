import unittest
from unittest.mock import AsyncMock

from kingdeeai_inventory_strategy import (
    audit_inventory_strategy,
    build_inventory_info_integration_script,
    register_data_integration_executor,
    register_inventory_strategy_tools,
    validate_inventory_strategy_write,
)


class InventoryStrategyTests(unittest.IsolatedAsyncioTestCase):
    class ToolRegistry:
        def __init__(self):
            self.tools = {}

        def tool(self, name):
            def register(fn):
                self.tools[name] = fn
                return fn
            return register

    async def test_audit_reports_match_mismatch_missing_and_ambiguous(self):
        call = AsyncMock(return_value={'status': True, 'data': {'lastPage': True, 'rows': [
            {'masterid_number': 'A', 'manustrategy_number': 'MTO20'},
            {'masterid_number': 'B', 'manustrategy_number': 'MTS10'},
            {'masterid_number': 'D', 'manustrategy_number': 'MTO20'},
            {'masterid_number': 'D', 'manustrategy_number': 'MTO20'},
        ]}})
        result = await audit_inventory_strategy(call, ['A', 'B', 'C', 'D'], 'MTO20')
        self.assertEqual([r['state'] for r in result['items']], ['match', 'mismatch', 'missing', 'ambiguous'])
        self.assertEqual(result['counts'], {'match': 1, 'mismatch': 1, 'missing': 1, 'ambiguous': 1})
        self.assertTrue(result['read_only'])

    async def test_audit_rejects_truncated_response(self):
        call = AsyncMock(return_value={'status': True, 'data': {'lastPage': False, 'rows': []}})
        with self.assertRaisesRegex(RuntimeError, '分页'):
            await audit_inventory_strategy(call, ['A'], 'MTO20')

    def test_unsafe_update_is_blocked_before_network(self):
        with self.assertRaisesRegex(ValueError, '不会保存制造策略'):
            validate_inventory_strategy_write('/v2/sbd/bd_materialinventoryinfo/batchUpdate',
                                              {'data': [{'masterid_number': 'A', 'manustrategy_number': 'MTO20'}]})
        validate_inventory_strategy_write('/v2/sbd/bd_materialinventoryinfo/batchUpdate',
                                          {'data': [{'masterid_number': 'A', 'isallowneginv': False}]})
        validate_inventory_strategy_write('/v2/sbd/bd_materialinventoryinfo/batchAdd',
                                          {'data': [{'masterid_number': 'A', 'manustrategy_number': 'MTO20'}]})

    def test_integration_script_uses_article_batch_save_pattern_and_existing_row_keys(self):
        result = build_inventory_info_integration_script()
        script = result['target_data_script']
        self.assertIn('var data = {"_tars": _tars};', script)
        self.assertIn('$tar.T_BD_MATERIALINVINFO@sys', script)
        self.assertIn('fmasterid IN (@@masteridList :: BIGINT)', script)
        self.assertIn('"UPDATE"', script)
        self.assertIn('"bd_materialinventoryinfo"', script)
        self.assertIn('"$": ["masterid", "createorg"]', script)
        self.assertIn('"save"', script)
        self.assertIn('manustrategy', result['required_mapping_fields'])

    def test_integration_script_refuses_unsupported_entity_or_empty_mapping(self):
        with self.assertRaisesRegex(ValueError, '仅支持'):
            build_inventory_info_integration_script(entity_number='bd_material')
        with self.assertRaisesRegex(ValueError, '映射字段'):
            build_inventory_info_integration_script(mapped_fields=['masterid', 'createorg'])
        with self.assertRaisesRegex(ValueError, '映射字段'):
            build_inventory_info_integration_script(mapped_fields=[])

    def test_registers_script_builder_mcp_tool(self):
        registry = self.ToolRegistry()
        register_inventory_strategy_tools(registry, AsyncMock())
        tool = registry.tools['kingdee_inventory_info_build_integration_script']
        self.assertIn('不执行或写入', tool.__doc__)
        self.assertEqual(tool()['target_entity'], 'bd_materialinventoryinfo')

    async def test_data_integration_executor_requires_confirmation_and_published_route(self):
        registry = self.ToolRegistry()
        execute = AsyncMock(return_value={'status': True})
        register_data_integration_executor(registry, execute, lambda: False)
        tool = registry.tools['kingdee_data_integration_execute']
        with self.assertRaisesRegex(ValueError, 'confirm_write'):
            await tool('{"planId":"PLAN-1"}')
        with self.assertRaisesRegex(RuntimeError, '未发布'):
            await tool('{"planId":"PLAN-1"}', confirm_write='/cm/integration/execute')
        execute.assert_not_awaited()

    async def test_data_integration_executor_passes_exact_param_only_when_enabled(self):
        registry = self.ToolRegistry()
        execute = AsyncMock(return_value={'status': True})
        register_data_integration_executor(registry, execute, lambda: True)
        tool = registry.tools['kingdee_data_integration_execute']
        result = await tool('{"planId":"PLAN-1"}', confirm_write='/cm/integration/execute')
        self.assertEqual(result, {'status': True})
        execute.assert_awaited_once_with(body={'param': '{"planId":"PLAN-1"}'},
                                         confirm_write='/cm/integration/execute')
