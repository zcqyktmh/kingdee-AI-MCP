# 金蝶云星空旗舰版 / 金蝶 AI 套件 MCP（KingdeeAI MCP）

面向金蝶云星空旗舰版 / 金蝶 AI 套件环境，提供业务 API 和灵基元数据能力的 MCP 服务与 API 目录快照。此目录作为主仓库中的独立模块，避免覆盖仓库现有 `code/`、`datamodel/`、`ks/` 和 `webapp/` 工程内容。

详见[功能与验收边界](docs/MCP_CAPABILITIES.md)，工具注册、接口开通和业务实测须分别核实。

## 快速查找

- 第一次安装、配置 MCP 客户端：[仓库首页安装与连接](../../README.md#安装与连接)。
- 查询销售、采购、库存和查找 API：[业务查询工具索引](../../README.md#业务查询与-api)。
- DCS 仓库绑定、分支与工程目录规范：[DCS 仓库与工程规范校验](../../README.md#dcs-仓库与工程规范校验)。
- 功能开发、Java 插件和二次开发：[功能开发与二次开发](../../README.md#功能开发与二次开发)。
- 表单字段、布局、规则和插件：[表单与元数据开发](../../README.md#表单与元数据开发)。
- 报表字段、过滤和数据插件：[报表开发说明](docs/REPORT_DEVELOPMENT.md)。
- 库存策略：[库存策略说明](docs/INVENTORY_STRATEGY.md)。
- 历史验证、接口细节：[能力清单](docs/KingdeeAI_MCP能力清单.md)和[元数据验证记录](docs/元数据能力验证记录.md)。历史记录里的工具数量、环境和结论需按日期理解。

## 功能

- 从 `api_catalog.json` 动态注册已导入 REST API 工具，支持 API 搜索、参数说明、查询和受确认保护的写操作。
- 使用 `official_standard_catalog.json` 提供官方标准 API 检索/查询调用。
- 灵基元数据读取、写入预览与确认提交工具；标准表单另有只读扩展就绪检查，具体范围见 `docs/KingdeeAI_MCP能力清单.md`。
- 本地 AI 套件/灵基开发知识检索。
- 物料库存信息制造策略：只读批量核对；按社区帖子生成目标数据处理 KingScript；并提供带发布状态与显式确认校验的数据集成执行工具。实际执行仍取决于目标租户已配置并发布集成方案及执行路由。
- 独立人员查询 MCP（`people_server.py`）。
- PLM 标准 API：发现支持的操作，按官方参数执行查询及需确认的写操作。见下方 [PLM 使用说明](#plm-使用说明)。

## 销售汇总口径

`sales_summary` 的 `period_order_minus_outbound_qty` 是所选期间下单数量减同期间发货数量，不是按源订单追踪的未出库余额。旧字段 `unshipped_qty` 已移除，使用旧字段的调用方需要更新。按物料筛选时，订单和出库只累计匹配的明细；如果接口未返回可识别的物料明细，工具报错，不能据此输出汇总。跨期、退货、单位或币种不同等情况还须另行核对。

标准 API 返回的顶层 `status=false`、`success=false` 或非零 `errorCode` 会报业务失败；批量接口的逐条结果和部分失败仍须按该接口响应结构检查。

## 文件

- `flagship_api_server.py`：主 MCP 服务入口。
- `kingdeeai_metadata_extension.py`：元数据工具扩展。
- `kingdeeai_dev_knowledge.py`：本地开发知识检索工具。
- `kingdeeai_plm.py`：PLM 操作目录、查询目标检查和写入确认。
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

## PLM 使用说明

[查看 PLM 实机能力与验证方式](docs/KingdeeAI_MCP能力清单.md#9-plm-实机验收)。

[查看项目云与高级项目管理实机验收](docs/KingdeeAI_MCP能力清单.md#10-项目云与高级项目管理实机验收)。清单按实测范围列出已通过项，并区分只读预检、业务写入和仍未跑通的环节。 指定 [LOCAL_ENV] 项目已实测通过正式验收单草稿新增和独立回读；独立的只读状态查询也已用 MCP 实机回读该草稿。不含提交、审核、附件或终验。

1. 调用 `kingdee_plm_capabilities` 获取操作名、读写标识和官方 API ID。
2. 用 `get_official_standard_api_spec` 按 API ID 核对参数、版本和数据结构；确认目标测试账套已同步相应接口，并已按最小权限授权。
3. 用 `kingdee_plm_execute` 提交 `operation` 和 `body`。写操作另外传 `confirm_write`，其值必须与 `operation` 完全一致。该参数不是业务审批，也不能替代服务端权限。写后用受支持的查询回读，结果不明时不要直接重试。

| 类别 | 工具支持的操作名 |
| --- | --- |
| 查询 | `query_bom`、`query_materials`（已列出但暂不可执行）、`query_documents`、`query_class_attributes`、`query_cad` |
| 写入 | `create_product_library`、`update_product_library`、`create_materials`、`create_documents` |

例如，读取测试 BOM：`{"operation":"query_bom","body":{"bomCode":"TEST-EBOM-001"}}`，将示例编码换成测试账套里已授权的记录。用 `fid` 也可指定目标。研发文档和分类属性查询必须传非空 `data.ids`。官方批量接口把 `data` 声明为必填数组时，应在请求顶层传非空对象数组；不要在每条记录内再包装 `data`。

**验收边界：** 独立物料标准批量查询在测试环境因缺少服务端权限插件而未通过。物料查询在发送前阻断；目录和接口规格仍可查看。另行试验的替代查询没有通过产品库权限反向验收，不随本仓库发布，也不会作为回退。必须用同组织的授权与无库权限账号对同一测试样本做对照，确认后者读不到，再考虑生产接入。BOM 创建、ERP 下推和 ECR/ECN 不属于这个快捷工具的操作清单。

## 测试

```powershell
python -m unittest discover -p "test_*.py"
```

PLM 专项测试：`python -m unittest test_plm_tools test_plm_standard_validation`。

测试为本地单元测试，不代表已经连接金蝶环境或执行了在线写操作。

## 目录快照维护

使用 `import_dts.py` 根据经授权导出的 API 描述更新 `api_catalog.json`。官方标准目录需由对应同步流程更新。更新目录后检查变更差异、参数和 API 状态，并重新运行单元测试；不得将凭据、用户数据或运行时导出日志加入目录文件。

## 报表创建预览

`kingdee_meta_plan_create_report` 生成 PC 报表创建预览，校验开发商前缀、现有编码和当前环境公共报表模板；应用 ID 与功能分组 ID 应先通过 `kingdee_meta_query_forms` 等只读结果核对。使用预览返回的 `operation`、`request_body` 和 `confirm_write` 调用 `kingdee_meta_commit_write`，之后独立回读。测试环境已验证 `ReportFormModel` + `bos_rpttpl` 创建和 schema 回读；空报表不代表配置了查询插件、数据源或业务结果。未知写入结果先回读，禁止盲重试。

## 两类 API 的请求方式

MCP 同时保留 `/kapi/v3` RESTful 目录接口和 `/kapi/v2` 官方标准接口；它们的 HTTP 方法、认证头和请求体可能不同，按各自目录使用，不自动将写请求切换重放。v2 分页参数可在根层、业务字段放在 `data`；必填校验按官方表格层级分别检查。v3 返回 404 时应核对目标环境是否发布该路由及应用授权，不能仅凭 v2 可用认定 v3 已修复。

本地二开前请阅读 [本地操作手册](../../docs/LOCAL_MCP_DEVELOPMENT.md)，核对仓库、解决方案和源码位置。
