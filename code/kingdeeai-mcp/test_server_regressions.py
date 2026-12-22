"""离线验证业务失败处理与销售明细过滤。"""
import asyncio
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

config = types.ModuleType("kingdeeai_config")
config.CONFIG_PATH = Path("dummy")
config.load_config = lambda: {"base_url": "https://example.invalid", "app_id": "test", "client_secret": "test", "username": "test", "account_id": "test", "gateway_identity": "test"}
with patch.dict(sys.modules, {"kingdeeai_config": config}):
    server = importlib.import_module("flagship_api_server")


class ServerRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def test_standard_api_raises_on_explicit_business_failure(self):
        async def token(*args):
            return "dummy"
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"status": False, "message": "failed"}))
        client = httpx.AsyncClient
        api = {"method": "POST", "path": "/v2/mock/test", "number": "mock_number", "write": False}
        with patch.dict(server._STANDARD_BY_ID, {"mock": api}), patch.object(server, "_access_token", token), patch.object(server.httpx, "AsyncClient", side_effect=lambda **kw: client(transport=transport, **kw)):
            with self.assertRaisesRegex(RuntimeError, "业务失败"):
                await server.call_official_standard_api("mock")

    async def test_sales_summary_filters_both_stages_at_entry_level(self):
        async def fetch(path, body, label):
            entries = [{"material_number": "M1", "qty": 1, "amount": 100}, {"material_number": "M2", "qty": 2, "amount": 200}]
            return {"data": {"rows": [{"billno": label, "billentry": entries}], "lastPage": True}}
        with patch.object(server, "_post_standard_api", fetch):
            result = await server.sales_summary("2026-01-01", "2026-01-31", group_by="material", material_number=["M1"])
        self.assertEqual([r["key"] for r in result["rows"]], ["M1"])
        self.assertEqual(result["totals"]["order_qty"], 1)
        self.assertEqual(result["totals"]["outbound_qty"], 1)
        self.assertIn("不代表订单实际未出库余额", result["note"])
        self.assertNotIn("unshipped_qty", result["totals"])

    async def test_missing_outbound_details_does_not_return_misleading_totals(self):
        async def fetch(path, body, label):
            return {"data": {"rows": [{"billno": "one", "billentry": []}], "lastPage": True}}
        with patch.object(server, "_post_standard_api", fetch):
            with self.assertRaisesRegex(ValueError, "缺少物料明细"):
                await server.sales_summary("2026-01-01", "2026-01-31", material_number=["M1"])

    def test_explicit_failure_shapes(self):
        for payload in ({"success": False}, {"errorCode": "E123"}, {"status": False}):
            with self.subTest(payload=payload), self.assertRaises(RuntimeError):
                server._raise_business_failure(payload, "测试")
        server._raise_business_failure({"status": True, "errorCode": 0}, "测试")
