# KingdeeAI MCP

## KingdeeAI MCP 能力与验收

详见 [功能与验收边界](docs/MCP_CAPABILITIES.md)。工具注册、接口开通、业务实测是三个不同口径。先用只读工具验证连接；写入须经过目标账套的原生校验，按要求传入确认参数，并独立回读结果。

面向金蝶云苍穹/灵基环境的 MCP 服务代码与 API 目录快照。此目录作为主仓库中的独立模块，避免覆盖仓库现有 `code/`、`datamodel/`、`ks/` 和 `webapp/` 工程内容。

## 功能

- 从 `api_catalog.json` 动态注册已导入 REST API 工具，支持 API 搜索、参数说明、查询和受确认保护的写操作。
- 使用 `official_standard_catalog.json` 提供官方标准 API 检索/查询调用。
- 灵基元数据读取、写入预览与确认提交工具；标准表单另有只读扩展就绪检查，具体范围见 `docs/KingdeeAI_MCP能力清单.md`。
- 本地 AI 套件/灵基开发知识检索。
- 物料库存信息制造策略：只读批量核对；按社区帖子生成目标数据处理 KingScript；并提供带发布状态与显式确认校验的数据集成执行工具。实际执行仍取决于目标租户已配置并发布集成方案及执行路由。
- 独立人员查询 MCP（`people_server.py`）。

## 文件

- `flagship_api_server.py`：主 MCP 服务入口。
- `kingdeeai_metadata_extension.py`：元数据工具扩展。
- `kingdeeai_dev_knowledge.py`：本地开发知识检索工具。
- `kingdeeai_config.py`、`setup_credentials_gui.py`：本机配置读取与 Windows 配置窗口。
- `api_catalog.json`、`official_standard_catalog.json`：API 目录快照；目录可能随账套授权和 API 导入而变化。
- `docs/`：开发知识、能力清单和测试记录。

## 本地运行

要求 Python 3.10+；Windows 配置窗口及 Windows Credential Manager 功能需要 Windows。

```powershell
cd code/kingdeeai-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item kingdeeai_config.example.json kingdeeai_config.json
python setup_credentials_gui.py
python flagship_api_server.py
```

`kingdeeai_config.json` 包含连接凭据，已列入 `.gitignore`，不得提交到仓库。若没有桌面环境，可按模板在本机安全位置配置该文件；不要把实际密钥粘贴到版本库或日志中。

MCP 使用 stdio transport；将本地启动命令配置到 MCP 客户端即可。配置变更后需重启 MCP 客户端/服务。

## 写操作与验证

- 元数据工具按“预览 → 核对 → 以确认摘要提交 → 读回验证”工作。
- 元数据只读接口遇到 HTTP 401 时，MCP 清除本地 OAuth 缓存并自动重试一次（包括以 POST 承载的只读查询）；元数据写接口不自动重放，避免重复提交，需先核对状态再重新预览。
- 标准应用/表单需先走平台的应用与页面扩展流程；MCP 不会伪造扩展接口或跳过服务端归属校验。`kingdee_meta_prepare_form_extension` 只检查状态并返回后续步骤，不执行任何写入。
- REST 非 GET 调用要求显式传入对应 API 编码作为 `confirm_write`；该保护不替代账套权限、接口启用状态或业务数据校验。
- API 目录存在不等于目标环境已启用。本仓库中的目录是快照，实际写入前应检查 API 启用/授权、必填字段、组织、期间和关联基础资料。
- 业务单据创建、提交、审核通常是独立 API。上线前应在测试环境逐对象验证写入、回读和状态流转。
- 已有测试记录描述的是 [LOCAL_ENV] 测试环境；不能直接当作生产验证结论。

## 测试

```powershell
python -m unittest test_dev_knowledge.py test_metadata_extension.py
```

测试为本地单元测试，不代表已经连接金蝶环境或执行了在线写操作。

## 目录快照维护

使用 `import_dts.py` 根据经授权导出的 API 描述更新 `api_catalog.json`。官方标准目录需由对应同步流程更新。更新目录后检查变更差异、参数和 API 状态，并重新运行单元测试；不得将凭据、用户数据或运行时导出日志加入目录文件。

## 报表创建预览

`kingdee_meta_plan_create_report` 生成 PC 报表创建预览，校验开发商前缀、现有编码和当前环境公共报表模板；应用 ID 与功能分组 ID 应先通过 `kingdee_meta_query_forms` 等只读结果核对。使用预览返回的 `operation`、`request_body` 和 `confirm_write` 调用 `kingdee_meta_commit_write`，之后独立回读。测试环境已验证 `ReportFormModel` + `bos_rpttpl` 创建和 schema 回读；空报表不代表配置了查询插件、数据源或业务结果。未知写入结果先回读，禁止盲重试。

## 两类 API 的请求方式

MCP 同时保留 `/kapi/v3` RESTful 目录接口和 `/kapi/v2` 官方标准接口；它们的 HTTP 方法、认证头和请求体可能不同，按各自目录使用，不自动将写请求切换重放。v2 分页参数可在根层、业务字段放在 `data`；必填校验按官方表格层级分别检查。v3 返回 404 时应核对目标环境是否发布该路由及应用授权，不能仅凭 v2 可用认定 v3 已修复。
