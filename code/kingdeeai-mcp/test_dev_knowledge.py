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
        self.assertIn("875422756559856128", self.markdown)

    def test_section_limit_is_validated(self):
        with self.assertRaises(ValueError):
            search_guide(self.markdown, "插件", 99)


if __name__ == "__main__":
    unittest.main()
