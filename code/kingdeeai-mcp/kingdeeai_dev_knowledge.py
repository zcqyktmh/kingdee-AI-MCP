"""Local, source-attributed development knowledge for the KingdeeAI MCP."""
from __future__ import annotations

from pathlib import Path
from typing import Any


def _sections(markdown: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = []
    title = "Overview"
    lines: list[str] = []
    for line in markdown.splitlines():
        if line.startswith("## "):
            if lines:
                sections.append((title, lines))
            title, lines = line[3:].strip(), []
        else:
            lines.append(line)
    if lines:
        sections.append((title, lines))
    return [(name, "\n".join(body).strip()) for name, body in sections]


def search_guide(markdown: str, query: str = "", max_sections: int = 6) -> dict[str, Any]:
    """Return relevant whole sections; empty query returns the compact index."""
    if max_sections < 1 or max_sections > 12:
        raise ValueError("max_sections 必须为 1-12")
    sections = _sections(markdown)
    if not query.strip():
        return {
            "title": "金蝶 AI 套件开发知识",
            "sections": [
                {"heading": heading, "preview": content[:500]}
                for heading, content in sections[:max_sections]
            ],
            "note": "传入关键词可检索完整相关章节；知识边界及来源见第 3、4 节。",
        }

    tokens = [token.casefold() for token in query.split() if token.strip()]
    # Include common Chinese terms as intact alternatives; matching is case-insensitive.
    needle = query.casefold()
    ranked: list[tuple[int, str, str]] = []
    for heading, content in sections:
        haystack = f"{heading}\n{content}".casefold()
        score = sum(haystack.count(token) for token in tokens)
        if needle in haystack:
            score += 5
        if score:
            ranked.append((score, heading, content))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return {
        "title": "金蝶 AI 套件开发知识",
        "query": query,
        "matches": [
            {"heading": heading, "content": content}
            for _, heading, content in ranked[:max_sections]
        ],
        "match_count": len(ranked),
        "note": "匹配为本地整理资料；具体规则请核对链接原文及目标环境版本。",
    }


def register_dev_knowledge_tool(mcp: Any, guide_path: Path) -> None:
    @mcp.tool(name="kingdee_ai_suite_dev_knowledge")
    def kingdee_ai_suite_dev_knowledge(query: str = "", max_sections: int = 6) -> dict[str, Any]:
        """只读检索本地金蝶 AI 套件/灵基开发知识。支持 KingScript、OpenAPI、ISV、插件、元数据、沙箱、发布、测试、注意事项等关键词；结果含来源与已知限制。"""
        try:
            content = guide_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise RuntimeError(f"开发知识文件读取失败：{guide_path}: {exc}") from exc
        return search_guide(content, query=query, max_sections=max_sections)

    @mcp.tool(name="kingdee_report_dev_knowledge")
    def kingdee_report_dev_knowledge(query: str = "", max_sections: int = 6) -> dict[str, Any]:
        """只读检索平台报表过滤、订单行关联、验证及部署规范；结果含当前测试范围与限制。"""
        report_path = guide_path.parent / "REPORT_DEVELOPMENT.md"
        try:
            content = report_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise RuntimeError(f"报表规范文件读取失败：{report_path}: {exc}") from exc
        result = search_guide(content, query=query, max_sections=max_sections)
        result["title"] = "金蝶 AI 报表开发与验证规范"
        result["note"] = "测试结论仅适用于所述环境与样本；未验证场景须单独验收。"
        return result
