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


# Keep DCS routing separate from business-tool registration. It does not run a
# browser, update external docs, inspect a tenant, or execute a release step.
_DCS = "https://vip.kingdee.com/knowledge/583705689415881984"
_FLOW = "https://vip.kingdee.com/knowledge/751105661492026880"
_IDEA = "https://vip.kingdee.com/knowledge/654256103479458816"
_META = "https://vip.kingdee.com/knowledge/592005636909247744"
_ROUTING = (
    ("release", "天梯发布与部署",
     ("未查询到关联环境", "未找到关联环境", "未关联租户", "部署失败", "发布失败",
      "部署成功但", "沙箱没生效", "天梯", "sandbox deployment", "deploy failed", "deployment failed"),
     ("检查 DCS 项目与目标租户的关联是否通过，确认选的是沙箱还是生产。",
      "核对制品编号、包含的代码和元数据、天梯工单状态；不要把构建成功当成部署成功。"),
     "若没有关联，先由对应项目管理员核实或申请关联；不要换个租户试发。",
     "脱敏后的制品编号、目标环境类型和天梯的第一条失败提示。", (_FLOW, _DCS)),
    ("quality", "质量扫描",
     ("质量扫描", "质量门禁", "fortify", "sonarqube", "sonar", "quality scan"),
     ("先区分质量扫描、代码安全扫描和普通编译错误。",
      "按规则编号、文件、行号和严重程度收集实际报告，再检查对应提交。"),
     "修正实际问题后重新构建并复查扫描结果，不跳过门禁。",
     "脱敏后的规则编号及一条代表性结果。", (_DCS,)),
    ("build", "DCS 在线构建",
     ("在线构建", "构建失败", "构建依赖", "编译失败", "构建补丁", "构建制品",
      "dcs构建", "dcs build", "build failed", "dependency error"),
     ("确认 DCS 读到的是预期 GitLab 分支和提交，模块与 Gradle 配置已提交。",
      "核对项目依赖产品及版本、目标环境版本，区分本地编译和 DCS 在线构建。"),
     "从日志的第一条实质错误查起，不要先重启或重新部署。",
     "脱敏后的分支、提交号以及第一条实质错误。", (_FLOW, _DCS)),
    ("metadata", "扩展元数据入库",
     ("推送元数据", "元数据推送", "只推了页面", "元数据入库", "插件绑定", "metadata push", "push metadata"),
     ("核对开发账套和 DCS 项目关系，选中本次改动涉及的扩展应用、页面和依赖。",
      "核对 GitLab 或构建选择中同时包含需要部署的 Java 代码及其元数据绑定。"),
     "通过金蝶元数据流程传输，不用 Git 手工拼装字段定义，也不要用业务单据写入替代。",
     "扩展应用和表单标识，以及本次构建选择的内容。", (_META, _FLOW)),
    ("local_gradle", "本地标准工程",
     ("gradle", "苍穹开发助手", "idea小助手", "idea 小助手", "插件代码目录", "初始化工程",
      "初始化项目工程", "只有初始化文件", "cosmic.json", "dev resources", "苍穹模板", "云标识", "2.4.5-ga"),
     ("确认本地仓库是所选 DCS 项目的 GitLab 仓库，开发分支与工作区一致。",
      "若只有初始化文件，用 IDEA 苍穹开发助手初始化标准 Gradle 工程；源码写进目标应用模块，而非 debug 模块。",
      "官方 2.4.5-GA 有按云和按应用两种模板。code 下一层是云标识，不是开发商标识；源码位于已确认应用的 Java 包。",
      "同步匹配版本的资源并核对 Gradle 模块；模板检查不等于执行金蝶扫描，本地缓存、凭据和制品不要提交。"),
     "先验证模块能在本地编译，再准备 DCS 在线构建。",
     "Git 仓库根目录的文件名和目标 Gradle 模块名；不需要凭据。", (_IDEA, _FLOW)),
    ("project", "协同开发项目与仓库",
     ("dcs项目", "dcs 项目", "协同开发项目", "协同开发平台", "创建dcs", "关联数据中心", "开发商标识",
      "gitlab仓库", "gitlab 仓库", "dcs project", "developer id"),
     ("区分客户交付项目和内部测试项目，核对开发商标识、产品版本、开发数据中心和目标租户。",
      "本地 GitLab 拉取及推送地址要与平台绑定仓库一致，分支按项目要求核实。"),
     "先确认项目和仓库都正确，再初始化工程或传输元数据。",
     "DCS 项目编号、产品版本和目标环境类型；不需要账号密码。", (_DCS, _FLOW)),
)


def _route_dcs(query: str) -> dict[str, Any] | None:
    prompt = query.casefold()
    for stage, title, terms, checks, next_step, evidence, sources in _ROUTING:
        if any(term in prompt for term in terms):
            result = {"stage": stage, "title": title, "checks": list(checks),
                    "next_step": next_step, "evidence_if_stuck": evidence,
                    "sources": list(sources), "verified_live": False,
                    "mode": "只读指引，不执行登录、写入、构建或部署",
                    "execution_policy": {
                        "primary": "MCP 优先：从实际可用的工具中核对对应能力；开发检查、业务写入和验收分别留证。",
                        "readback": "只有真实 MCP 调用及回读成功才记为 MCP 验收，不能用文档、页面或模拟返回代替。",
                        "gap": "没有已验证的 MCP 能力时标记未覆盖，不静默切换网页，也不自动发布。"
                    }}
            if stage == "metadata":
                result["mcp_tools"] = ["kingdee_meta_query_apps", "kingdee_meta_query_forms",
                                       "kingdee_meta_get_form_schema", "kingdee_meta_read_capability"]
                result["capability_gap"] = "这些 MCP 工具用于查询和核对元数据，不代表已验证 DCS 元数据推送。"
            else:
                result["mcp_tools"] = []
                result["capability_gap"] = "此阶段目前仅提供 MCP 指引；未在本工具中验证 DCS 或天梯的执行能力。"
            return result
    return None


def register_dev_knowledge_tool(mcp: Any, guide_path: Path) -> None:
    @mcp.tool(name="kingdee_ai_suite_dev_knowledge")
    def kingdee_ai_suite_dev_knowledge(query: str = "", max_sections: int = 6) -> dict[str, Any]:
        """只读检索本地金蝶 AI 套件/灵基开发知识。支持 KingScript、OpenAPI、ISV、插件、元数据、沙箱、发布、测试等关键词，并按 DCS 项目、Gradle、元数据、在线构建、扫描和天梯返回阶段检查；不执行操作。"""
        try:
            content = guide_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise RuntimeError(f"开发知识文件读取失败：{guide_path}: {exc}") from exc
        result = search_guide(content, query=query, max_sections=max_sections)
        workflow = _route_dcs(query)
        if workflow is not None:
            result["workflow"] = workflow
        elif not query.strip():
            result["workflow_topics"] = [title for _, title, *_ in _ROUTING]
        return result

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
