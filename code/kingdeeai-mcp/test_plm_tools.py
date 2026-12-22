import unittest
from kingdeeai_plm import execute_plm_operation, list_plm_capabilities, require_verified_plm_read


class PlmToolsTest(unittest.IsolatedAsyncioTestCase):
    async def test_bom_query_forwards_exact_target(self):
        calls = []
        async def fake(**kwargs):
            calls.append(kwargs)
            return {'status': True, 'data': {'bomHead': {'number': 'TEST'}}}
        result = await execute_plm_operation(fake, 'query_bom', {'bomCode': 'TEST'})
        self.assertEqual(result['data']['bomHead']['number'], 'TEST')
        self.assertEqual(calls[0]['api_id_or_number'], '2499781773341251584')
        self.assertEqual(calls[0]['body'], {'bomCode': 'TEST'})

    async def test_writes_require_operation_confirmation(self):
        async def fake(**kwargs):
            self.fail('unconfirmed writes must not be sent')
        with self.assertRaises(ValueError):
            await execute_plm_operation(fake, 'create_product_library', {'name': {'zh_CN': '测试'}})

    async def test_confirmed_write_preserves_body_and_official_gate(self):
        calls = []
        async def fake(**kwargs):
            calls.append(kwargs)
            return {'status': True}
        body = {'template': {'number': 'T1'}, 'name': {'zh_CN': '测试'}}
        await execute_plm_operation(fake, 'create_product_library', body, 'create_product_library')
        self.assertEqual(calls[0]['body'], body)
        self.assertEqual(calls[0]['confirm_write'], 'productlib/add_xk')

    async def test_query_requires_a_target(self):
        async def fake(**kwargs):
            self.fail('empty query must not be sent')
        with self.assertRaises(ValueError):
            await execute_plm_operation(fake, 'query_bom', {})

    async def test_unknown_operation_is_rejected(self):
        async def fake(**kwargs):
            self.fail('unknown operations must not be sent')
        with self.assertRaises(ValueError):
            await execute_plm_operation(fake, 'arbitrary', {})

    def test_material_query_is_marked_as_unavailable_in_this_environment(self):
        caps = list_plm_capabilities()
        item = next(x for x in caps['operations'] if x['operation'] == 'query_materials')
        self.assertIn('插件', item['note'])
        self.assertFalse(item['execution_enabled'])
        bom = next(x for x in caps['operations'] if x['operation'] == 'query_bom')
        self.assertTrue(bom['execution_enabled'])

    async def test_material_shortcut_stops_before_dispatch(self):
        async def fake(**kwargs):
            self.fail('unaccepted material read must not be dispatched')
        with self.assertRaisesRegex(ValueError, '未发送任何请求'):
            await execute_plm_operation(fake, 'query_materials', {'materialList': [{'number': 'TEST'}]})

    def test_material_guard_matches_official_identity_and_route(self):
        for argument in (
            {'api_id': '2499781775388071936'},
            {'number': 'material/batch_query_details_xk'},
            {'path': '/v2/plmmm/material/batch_query_details'},
            {'path': '/kapi/v3/plmmm/material/batch_query_details/'},
        ):
            with self.subTest(argument=argument), self.assertRaisesRegex(ValueError, '未发送任何请求'):
                require_verified_plm_read(**argument)

    def test_material_guard_preserves_other_operations(self):
        require_verified_plm_read(number='material/batchAdd_xk')
        require_verified_plm_read(path='/v2/plm/bom/query_bom_detail')


if __name__ == '__main__':
    unittest.main()
