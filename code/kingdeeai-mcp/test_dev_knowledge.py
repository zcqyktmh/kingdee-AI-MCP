import unittest
from pathlib import Path

from kingdeeai_dev_knowledge import search_guide, register_dev_knowledge_tool


GUIDE = Path(__file__).with_name("docs") / "AI_SUITE_DEVELOPMENT_KNOWLEDGE.md"


class DevKnowledgeTests(unittest.TestCase):
    def test_report_knowledge_is_registered_and_searchable(self):
        class Registry:
            def __init__(self): self.tools = {}
            def tool(self, name):
                def register(fn):
                    self.tools[name] = fn
                    return fn
                return register
        registry = Registry()
        register_dev_knowledge_tool(registry, GUIDE)
        result = registry.tools['kingdee_report_dev_knowledge']('订单')
        self.assertEqual(result['title'], '金蝶 AI 报表开发与验证规范')
        self.assertGreater(result['match_count'], 0)
        self.assertTrue(any('billentry_lk' in x['content'] for x in result['matches']))

    @classmethod
    def setUpClass(cls):
        cls.markdown = GUIDE.read_text(encoding="utf-8")

    def test_query_finds_king_script_and_ai_suite_stack(self):
        result = search_guide(self.markdown, "KingScript")
        self.assertGreater(result["match_count"], 0)
        self.assertTrue(any("KingScript" in match["content"] for match in result["matches"]))

    def test_query_finds_sandbox_metadata_cautions(self):
        result = search_guide(self.markdown, "沙箱 元数据 插件")
        text = "\n".join(match["content"] for match in result["matches"])
        self.assertIn("插件代码", text)
        self.assertIn("生产环境", text)

    def test_query_finds_standard_form_extension_workflow(self):
        result = search_guide(self.markdown, "标准应用 表单扩展")
        text = "\n".join(match["content"] for match in result["matches"])
        self.assertIn("扩展原始应用", text)
        self.assertIn("createPage", text)
        self.assertIn("不能通过低层写接口绕过", text)

    def test_empty_query_returns_index_and_sources(self):
        result = search_guide(self.markdown)
        self.assertTrue(result["sections"])
        self.assertIn("来源", self.markdown)
        self.assertRegex(self.markdown, r"https://(?:vip|developer)\.kingdee\.com/")

    def test_dcs_natural_questions_route_to_stage_checklists(self):
        class Registry:
            def __init__(self): self.tools = {}
            def tool(self, name):
                def register(fn):
                    self.tools[name] = fn
                    return fn
                return register
        registry = Registry()
        register_dev_knowledge_tool(registry, GUIDE)
        tool = registry.tools["kingdee_ai_suite_dev_knowledge"]
        cases = {
            "已有 DCS 项目，怎么初始化 Gradle 工程": "local_gradle",
            "为什么在线构建依赖不一致": "build",
            "构建成功，推送时显示未查询到关联环境": "release",
            "字段做好了如何推送元数据": "metadata",
            "Fortify 质量扫描没过": "quality",
            "怎么创建 DCS 项目": "project",
            "DCS build failed on CI": "build",
        }
        for query, stage in cases.items():
            with self.subTest(query=query):
                result = tool(query, 1)
                flow = result["workflow"]
                self.assertEqual(flow["stage"], stage)
                self.assertFalse(flow["verified_live"])
                self.assertIn("MCP 优先", flow["execution_policy"]["primary"])
                self.assertIn("不静默切换网页", flow["execution_policy"]["gap"])
                self.assertTrue(flow["checks"] and flow["sources"] and flow["next_step"])
                self.assertLessEqual(len(result["matches"]), 1)
        self.assertIn("kingdee_meta_get_form_schema", tool("推送元数据")["workflow"]["mcp_tools"])
        self.assertEqual(tool("在线构建失败")["workflow"]["mcp_tools"], [])
        self.assertNotIn("workflow", tool("PLM 物料标准化"))
        self.assertEqual(len(tool()["workflow_topics"]), 6)
        self.assertEqual(len(registry.tools), 2)


    def test_section_limit_is_validated(self):
        with self.assertRaises(ValueError):
            search_guide(self.markdown, "插件", 99)


if __name__ == "__main__":
    unittest.main()
