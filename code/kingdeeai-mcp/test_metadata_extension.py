import unittest
from unittest.mock import patch

import httpx

import kingdeeai_metadata_extension as ext


class Registry:
    def __init__(self):
        self.tools = {}

    def tool(self, name):
        def register(fn):
            self.tools[name] = fn
            return fn
        return register


class MetadataTests(unittest.IsolatedAsyncioTestCase):
    def test_report_filter_layout_flags_unselected_controls_without_asserting_visibility(self):
        rows = [
            {'category': 'control', 'type': 'FieldAp', 'key': 'amount', 'parentKey': 'demo'},
            {'category': 'control', 'type': 'FieldAp', 'key': 'customer', 'parentKey': 'reportcommfilterpanelap'},
            {'category': 'control', 'type': 'EntryFieldAp', 'key': 'amount', 'parentKey': 'reportlistap'},
        ]
        result = ext._report_filter_layout(rows, 'demo', ['customer'])
        self.assertEqual([x['key'] for x in result['outside_allowlist']], ['amount'])
        self.assertEqual(result['outside_allowlist'][0]['visibility'], 'unknown')
        self.assertIn('运行页面', result['notice'])

    async def test_report_filter_plan_reports_extra_controls_without_writing(self):
        def handler(request):
            self.calls.append((request.method, request.url.path))
            if request.url.path.endswith('/queryForms'):
                data = [{'formNumber': 'demo', 'modelType': 'ReportFormModel'}]
            elif request.url.path.endswith('/listElements'):
                data = [{'category': 'field', 'key': 'customer', 'type': 'BasedataField', 'name': 'Customer'},
                        {'category': 'control', 'type': 'ReportFilterAp', 'key': 'reportfilterap'},
                        {'category': 'control', 'type': 'FieldAp', 'key': 'amount', 'parentKey': 'demo'}]
            elif request.url.path.endswith('/getPropertySchema'):
                data = [{'propertyName': 'ShowFilterFields', 'editable': True}, {'propertyName': 'ReportFilterFieldConfig', 'editable': True}]
            else:
                data = {}
            return httpx.Response(200, json={'status': True, 'data': data})
        self.client_patch.stop()
        self.client_patch = patch.object(ext.httpx, 'AsyncClient', side_effect=lambda **kw: self.original_async_client(transport=httpx.MockTransport(handler), **kw))
        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)
        plan = await self.registry.tools['kingdee_meta_plan_report_filters']('demo', ['customer'])
        self.assertEqual(plan['request_body']['properties']['ShowFilterFields'], '["customer"]')
        self.assertEqual(plan['request_body']['properties']['ReportFilterFieldConfig']['reportFilterFields'][0]['key'], 'customer')
        self.assertEqual(plan['operation'], 'setReportFilterProperties')
        with self.assertRaisesRegex(ValueError, 'DateField'):
            await self.registry.tools['kingdee_meta_plan_report_filters']('demo', ['customer'], [{'fieldPath': 'customer', 'fieldType': 'DateField', 'displayName': 'Customer'}])
        self.assertEqual(plan['filter_layout']['outside_allowlist'][0]['key'], 'amount')
        self.assertFalse(any(path.endswith('/setProperties') for _, path in self.calls))

    async def asyncSetUp(self):
        self.calls = []
        self.token_headers = []
        self.list_elements_error = None
        self.metadata_unauthorized_once = False

        def handler(request):
            self.calls.append((request.method, request.url.path))
            if request.url.path.endswith('/listElements'):
                self.token_headers.append(request.headers.get('access_token'))
            if request.url.path.endswith('/queryForms'):
                return httpx.Response(200, json={'status': True, 'data': [{'formNumber': 'demo', 'formId': 'id1', 'formName': '演示表单', 'appName': '采购管理', 'appNumber': 'pm', 'appId': 'app1'}]})
            if request.url.path.endswith('/form/template/public'):
                return httpx.Response(200, json={'status': True, 'data': {'templates': [{'number': 'bos_rpttpl', 'modelType': 'ReportFormModel'}]}})
            if request.url.path.endswith('/getDevInfo'):
                return httpx.Response(200, json={'status': True, 'data': {'isvNumber': 'abc', 'standard': False}})
            if request.url.path.endswith('/listElements'):
                if self.metadata_unauthorized_once:
                    self.metadata_unauthorized_once = False
                    return httpx.Response(401, json={'message': 'expired'}, request=request)
                if self.list_elements_error:
                    return httpx.Response(200, json={'status': False, 'message': self.list_elements_error})
                return httpx.Response(200, json={'status': True, 'data': [{'category': 'entity', 'key': 'demo', 'type': 'BillEntity'}]})
            if request.url.path.endswith('/getPropertySchema'):
                return httpx.Response(200, json={'status': True, 'data': [{'propertyName': 'Features', 'editable': True, 'currentValue': '{"copyable":true}'}, {'propertyName': 'DisplayProp', 'editable': True, 'currentValue': 'name'}, {'propertyName': 'BusinessControl', 'editable': True, 'currentValue': {'enableImport': True}}]})
            if request.url.path.endswith('/queryAvailableScripts') or request.url.path.endswith('/queryEditable'):
                return httpx.Response(200, json={'status': True, 'data': []})
            return httpx.Response(200, json={'status': True, 'errorCode': '0', 'data': {}})

        self.original_async_client = httpx.AsyncClient
        self.client_patch = patch.object(ext.httpx, 'AsyncClient', side_effect=lambda **kw: self.original_async_client(transport=httpx.MockTransport(handler), **kw))
        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)
        self.registry = Registry()

        async def token(client, creds):
            return 'fresh-token' if self.token_invalidations else 'test-token'

        self.token_invalidations = 0

        def invalidate_token():
            self.token_invalidations += 1

        ext.register_metadata_tools(self.registry, 'https://example.invalid', lambda: {'gateway_identity': 'test'}, token,
                                    invalidate_token=invalidate_token)

    async def test_read_only_post_retries_once_after_unauthorized_and_refreshes_token(self):
        self.metadata_unauthorized_once = True
        result = await self.registry.tools['kingdee_meta_list_elements']('demo')
        self.assertEqual(result['status'], True)
        self.assertEqual(sum(path.endswith('/listElements') for _, path in self.calls), 2)
        self.assertEqual(self.token_headers, ['test-token', 'fresh-token'])
        self.assertEqual(self.token_invalidations, 1)

    async def test_metadata_write_is_not_replayed_after_unauthorized(self):
        def unauthorized_handler(request):
            self.calls.append((request.method, request.url.path))
            return httpx.Response(401, json={'message': 'expired'}, request=request)

        self.client_patch.stop()
        self.client_patch = patch.object(ext.httpx, 'AsyncClient', side_effect=lambda **kw: self.original_async_client(transport=httpx.MockTransport(unauthorized_handler), **kw))
        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)
        plan = await self.registry.tools['kingdee_meta_plan_write']('addRule', {'formNumber': 'demo'})
        with self.assertRaisesRegex(RuntimeError, '写接口返回 401'):
            await self.registry.tools['kingdee_meta_commit_write']('addRule', plan['request_body'], plan['confirm_write'])
        self.assertEqual(sum(path.endswith('/rule/addRule') for _, path in self.calls), 1)
        self.assertEqual(self.token_invalidations, 0)

    async def test_report_plan_produces_validated_create_page_without_write(self):
        plan = await self.registry.tools["kingdee_meta_plan_create_report"]("app1", "unit1", "abc_report", "测试", "bos_rpttpl")
        self.assertEqual(plan["operation"], "createPage")
        self.assertEqual(plan["request_body"]["modelType"], "ReportFormModel")
        self.assertEqual(plan["request_body"]["templateNumber"], "bos_rpttpl")
        self.assertFalse(any(path.endswith("/createPage") for _, path in self.calls))

    async def test_report_plan_rejects_missing_template(self):
        with self.assertRaisesRegex(ValueError, "报表模板"):
            await self.registry.tools["kingdee_meta_plan_create_report"]("app1", "unit1", "abc_report", "测试", "bad_template")

    async def test_report_plan_rejects_wrong_prefix_before_network(self):
        with self.assertRaisesRegex(ValueError, "开发商前缀"):
            await self.registry.tools["kingdee_meta_plan_create_report"]("app1", "unit1", "bad_report", "测试", "bos_rpttpl")
        self.assertFalse(any(path.endswith("/createPage") for _, path in self.calls))

    async def test_add_field_plan_checks_identity_and_does_not_write(self):
        plan = await self.registry.tools['kingdee_meta_plan_add_field']('demo', 'demo', '备注', 'note')
        op = plan['request_body']['ops'][0]
        self.assertEqual(op['target']['value'], 'abc_note')
        self.assertEqual(op['value']['columnName'], 'fk_abc_note')
        self.assertFalse(any(path.endswith('/modifyMeta') for _, path in self.calls))

    async def test_standard_form_extension_readiness_returns_official_steps_without_write(self):
        self.list_elements_error = '表单不属于当前开发商，不允许读取'
        result = await self.registry.tools['kingdee_meta_prepare_form_extension']('demo', 'demo', 'abc_note')
        self.assertEqual(result['status'], 'extension_required')
        self.assertEqual(result['form']['formNumber'], 'demo')
        self.assertEqual(result['form']['appNumber'], 'pm')
        self.assertIn('扩展应用', ' '.join(result['workflow']))
        self.assertFalse(result['writes_performed'])
        self.assertFalse(any(path.endswith(('/modifyMeta', '/createPage')) for _, path in self.calls))

    async def test_add_field_plan_explains_standard_form_extension_requirement(self):
        self.list_elements_error = '表单不属于当前开发商，不允许读取'
        planner = self.registry.tools['kingdee_meta_plan_add_field']
        with self.assertRaisesRegex(ValueError, 'kingdee_meta_prepare_form_extension'):
            await planner('demo', 'demo', '备注', 'note')

    async def test_extension_readiness_reports_entity_and_existing_field(self):
        result = await self.registry.tools['kingdee_meta_prepare_form_extension']('demo', 'demo', 'abc_note')
        self.assertEqual(result['status'], 'metadata_readable')
        self.assertTrue(result['entity_present'])
        self.assertFalse(result['field_present'])
        self.assertIn('kingdee_meta_plan_add_field', result['next_step'])

    async def test_structure_plan_rejects_unsupported_move(self):
        op = {'op': 'move', 'target': {'treeType': 'form', 'elementType': 'button'}, 'extra': {'destination': 'x'}}
        with self.assertRaises(ValueError):
            await self.registry.tools['kingdee_meta_plan_form_changes']('demo', [op])
        self.assertFalse(self.calls)

    async def test_commit_rejects_changed_body(self):
        plan = await self.registry.tools['kingdee_meta_plan_write']('addRule', {'formNumber': 'demo'})
        with self.assertRaises(ValueError):
            await self.registry.tools['kingdee_meta_commit_write']('addRule', {'formNumber': 'other'}, plan['confirm_write'])
        self.assertFalse(self.calls)

    async def test_backend_failure_is_not_reported_success(self):
        response = httpx.Response(200, json={'status': False, 'message': 'rejected'}, request=httpx.Request('GET', 'https://example.invalid'))
        with self.assertRaisesRegex(RuntimeError, 'rejected'):
            ext._check_payload(response, 10000)

    async def test_rule_plan_applies_platform_default_without_mutating_input(self):
        rule = {'ruleType': 'formRule', 'itemId': 'id', 'mountPoint': 'demo', 'trueActions': [{'actionType': 'HideFieldAction', 'fields': ['field-id']}]}
        plan = await self.registry.tools['kingdee_meta_plan_rule']('demo', rule)
        self.assertEqual(plan['request_body']['trueActions'][0]['RET'], 251)
        self.assertEqual(plan['request_body']['trueActions'][0]['Fields'], [{'_Type_': 'FieldId', 'Id': 'field-id'}])
        self.assertNotIn('RET', rule['trueActions'][0])
        self.assertFalse(self.calls)

    async def test_rule_without_mount_is_rejected(self):
        with self.assertRaises(ValueError):
            await self.registry.tools['kingdee_meta_plan_rule']('demo', {'ruleType': 'formRule', 'trueActions': [{}]})

    async def test_nested_backend_failure_is_rejected(self):
        response = httpx.Response(200, json={'status': True, 'data': {'success': False, 'entityResults': [{'success': False, 'message': 'missing table'}]}}, request=httpx.Request('GET', 'https://example.invalid'))
        with self.assertRaisesRegex(RuntimeError, 'missing table'):
            ext._check_payload(response, 10000)

    async def test_combo_items_use_complex_property_route(self):
        body = {'formNumber': 'demo', 'elementKey': 'choice', 'items': [{'value': 'A', 'caption': 'One'}]}
        plan = await self.registry.tools['kingdee_meta_plan_write']('setComboItems', body)
        await self.registry.tools['kingdee_meta_commit_write']('setComboItems', body, plan['confirm_write'])
        self.assertEqual(self.calls[-1], ('POST', '/kapi/v2/devportal/ai-meta/property/setComplexProperty'))

    async def test_complex_property_plan_and_commit(self):
        plan = await self.registry.tools['kingdee_meta_plan_complex_property']('demo', 'note', 'features', {'Copyable': False})
        await self.registry.tools['kingdee_meta_commit_write'](plan['operation'], plan['request_body'], plan['confirm_write'], plan['schema_digest'])
        self.assertEqual(self.calls[-1], ('POST', '/kapi/v2/devportal/ai-meta/property/setComplexProperty'))

    async def test_plugin_requires_script_identity(self):
        with self.assertRaises(ValueError):
            await self.registry.tools['kingdee_meta_plan_plugin']('demo', 'test.ts', 'BILL_FORM', 'KINGSCRIPT')

    async def test_layout_move_plan_uses_destination(self):
        plan = await self.registry.tools['kingdee_meta_plan_layout']('demo', 'move_control', 'panel', 'page', index=2)
        self.assertEqual(plan['request_body']['ops'][0]['extra'], {'destination': 'page', 'index': 2})
        self.assertFalse(any(path.endswith('/modifyMeta') for _, path in self.calls))

    async def test_flex_panel_plan_uses_platform_container_type(self):
        plan = await self.registry.tools['kingdee_meta_plan_layout']('demo', 'add_flex_panel', 'flex_test', 'page', name='Test')
        self.assertEqual(plan['request_body']['ops'][0]['value']['containerType'], 'FlexPanelAp')

    async def test_combo_field_requires_distinct_options(self):
        planner = self.registry.tools['kingdee_meta_plan_add_field']
        with self.assertRaises(ValueError):
            await planner('demo', 'demo', '状态', 'state', 'ComboField', combo_options=[{'label': '一', 'value': 'A'}, {'label': '二', 'value': 'A'}])

    async def test_combo_field_plan_includes_options(self):
        planner = self.registry.tools['kingdee_meta_plan_add_field']
        options = [{'label': '一', 'value': 'A'}, {'label': '二', 'value': 'B'}]
        plan = await planner('demo', 'demo', '状态', 'state', 'ComboField', combo_options=options)
        self.assertEqual(plan['request_body']['ops'][0]['value']['comboOptions'], options)

    async def test_basedata_controller_rejects_non_basedata_form(self):
        with self.assertRaisesRegex(ValueError, '基础资料表单'):
            await self.registry.tools['kingdee_meta_plan_plugin']('demo', 'example.Controller', 'BASEDATA_CONTROLLER')

    async def test_display_property_plan_validates_and_captures_schema(self):
        plan = await self.registry.tools['kingdee_meta_plan_complex_property']('demo', 'customer', 'displayProp', 'number')
        self.assertEqual(plan['request_body']['data'], 'number')
        self.assertEqual(plan['property_schema']['currentValue'], 'name')

    async def test_business_control_plans_only_boolean_known_properties(self):
        plan = await self.registry.tools['kingdee_meta_plan_business_control']('demo', 'demo', {'EnableImport': False})
        self.assertEqual(plan['request_body']['data'], {'EnableImport': False})
        with self.assertRaises(ValueError):
            await self.registry.tools['kingdee_meta_plan_business_control']('demo', 'demo', {'Unknown': True})


if __name__ == '__main__':
    unittest.main()
