# KingdeeAI MCP 能力清单

> 初次盘点：2026-11-19；PLM 实机记录更新：2026-12-09
> 范围：本机 `D:\mcp\MCP服务\KingdeeAI` 中的 KingdeeAI MCP 工具注册、接口目录、元数据扩展及已有测试记录。
> 重要：本清单区分“工具/接口已注册”“曾在测试环境验证”“本轮未执行写入”，不把接口存在等同于业务已成功。

## 1. 能力总览

| 能力域 | 当前能力 | 验证情况 |
|---|---|---|
| Kingdee REST API | 搜索 API、查询参数/字段说明、调用已导入的标准 API、调用生成的单 API 工具 | 工具已注册；每个业务写接口须单独验证目标环境、权限、必填字段和返回结果 |
| 业务单据记录 | 有销售、采购、库存、应收应付等新增/保存及后续操作 API | 接口目录存在；本次没有创建业务单据 |
| 基础资料记录 | 有客户、供应商、物料、客户分类、地址等新增 API | 接口目录存在；本次没有新增基础资料 |
| 灵基/苍穹元数据读取 | 查询应用、表单、字段/布局、元素属性、属性 Schema、导出文件和若干元数据能力；新增标准表单扩展就绪检查 | `[LOCAL_ENV]` 测试环境曾做读取及部分读回验证；扩展就绪检查为只读诊断 |
| 灵基/苍穹元数据写入 | 新增字段、布局、操作、规则、插件/脚本记录、复杂属性等预览与提交 | 多项在测试表单 `hbfy_mcptest` 验证；不代表所有功能或生产可用 |
| 开发知识检索 | 搜索本地 AI 套件/灵基开发知识文档 | 工具已注册，结果带来源；覆盖度取决于本地知识库 |

| PLM | 产品库、研发文档、EBOM 及与内置制造和变更流程的协同 | 测试环境分项验证；见 [PLM 实机验收](#9-plm-实机验收) |

## 2. REST API 与业务记录

### 2.1 API 目录和调用工具

- `search_official_standard_apis`：按关键词查官方标准 API 目录。
- `get_official_standard_api_spec`：查看目录条目的路径、方法、参数和说明。
- `call_official_standard_api`：按目录 ID/编码调用标准 API；非查询类接口需传与 API 编码完全一致的 `confirm_write`。
- `list_existing_apis`：搜索当前已导入的 REST API，可按编码、关键词、方法分页查看字段及必填项。
- 大量 `kd_api_*` 单 API 工具：按导入目录生成，提供路径/查询/Body 参数；写操作需要显式 `confirm_write`，MCP 不会自动替用户提交写请求。

本轮工具清单中观察到约 1,198 个 `kd_api_*` API 工具。该数字是当前已注册工具快照，不代表所有 API 在目标账套都已启用。

### 2.2 已发现的业务单据新增/保存接口示例

| 对象 | API 编码 | 方法与路径 | 说明 |
|---|---|---|---|
| 销售订单 | `sm_salorder_batchAdd` | `POST /sm/sm_salorder/batch` | 批量新增；主体必填项包括销售组织、客户、单据类型、业务类型、日期及明细 |
| 采购订单 | `pm_purorderbill_add` | `POST /pm/pm_purorderbill/batch` | 新增采购订单；需供应商、组织、单据类型、业务类型、结算币别、明细等 |
| 发货通知单 | `delivernotice_save` | `POST /sm/sm_delivernotice/save` | 新增发货通知单 |
| 采购申请 | `pm_purapplybill_add` | `POST /pm/pm_purapplybill/batch` | 新增采购申请 |
| 退货申请 | `sm_returnapply_batchAdd` | `POST /sm/sm_returnapply/batch` | 新增退货申请 |
| 暂估应收/应付、财务应收/应付 | `ar_busbill_batchAdd` 等 | `POST /ar/.../batch`、`POST /ap/.../batch` | 对应应收应付单据新增 |

### 2.3 已发现的基础资料新增接口示例

| 对象 | API 编码 | 方法与路径 | 注意事项 |
|---|---|---|---|
| 客户 | `bd_customer_add` | `POST /basedata/bd_customer/batch` | 新增客户信息 |
| 供应商 | `bd_supplier_add` | `POST /basedata/bd_supplier/batch` | 需编码、创建组织、名称等 |
| 物料 | `bd_material_batchAdd` | `POST /basedata/bd_material/batch` | 官方说明提示：此接口只生成物料主数据，不包含物料组织公共信息和业务信息；优先核对推荐接口 `material/batchAddAl` |
| 客户地址 | `bd_address_addressAdd` | `POST /basedata/bd_address/batch` | 新增客户地址 |
| 客户分类/分类标准 | `bd_customergroup_add` 等 | `POST /basedata/.../batch` | 按接口定义传编码、名称、创建组织等 |

### 2.4 业务流程边界

- “新增/保存”与“提交、审核、反审核、删除”是独立操作；有对应接口时才可编排成业务流程。
- 上述例子只证明目录和工具中能找到对应接口，不代表已在 `[LOCAL_ENV]` 成功新增记录。
- 查询到的部分 REST API 目录项包含 `enabled: "0"`。实际调用前应核对 API 是否启用、权限/授权、账套版本与必填基础资料；不要把生成的工具名当作运行成功证据。
- 通过接口新增前应先查询目标基础资料编码、单据类型、组织、币别、期间等依赖；完成后用查询接口按 ID/编码回读，并单独验证状态流转。

## 3. 灵基/苍穹元数据能力

### 3.1 读取与分析

- 查询业务应用和表单。
- 读取表单 Schema、实体字段、界面元素/布局、指定元素属性。
- 读取属性定义、可编辑标记和选项约束。
- 读取已有操作、插件、规则、脚本及基础资料相关能力（具体参数以接口要求为准）。
- 读取元数据导出结果；大文件可能受响应大小限制。

### 3.2 预览和写入

MCP 提供先预览、再提交、写后回读的元数据工作方式。当前扩展工具覆盖：

- 添加常见简单字段、下拉字段、基础资料字段。
- 修改可编辑属性和复杂属性（`features`、`comboItems`、`filter`、`displayProp`）。
- 新增/修改单据操作、界面/业务规则。
- 新增面板、Flex 面板、页签/页签页、移动控件。
- 注册/修改插件，以及创建 KingScript 脚本记录。
- 查询/核对业务控制属性。
- `kingdee_meta_prepare_form_extension`：精确定位表单和所属应用；检查当前开发商能否读取其元素；遇到标准表单归属限制时返回扩展应用/页面的操作步骤，不写入元数据。

结构写入通过 `kingdee_meta_plan_*` 或 `kingdee_meta_plan_write` 生成预览，再由 `kingdee_meta_commit_write` 按确认摘要提交。当前 MCP 的表单结构变更预览明确支持新增、修改、移动；**删除元数据不在该预览工具的支持范围内**。

- 认证恢复：只读元数据请求收到 HTTP 401 时，清理共享 OAuth 缓存并自动重试一次（含 POST 只读查询）。写请求不自动重放；遇到 401 时先检查服务端状态，再重新预览/提交，避免潜在重复写入。

### 3.3 标准应用/单据扩展流程

- 标准表单被服务端拒绝读取/修改时，先调用 `kingdee_meta_prepare_form_extension`。它会返回原表单编码、表单 ID、应用信息、当前开发商标识和下一步；该工具只读，不会创建应用、页面或字段。
- 官方资料描述的支持路径是：开发平台定位原始应用 → 扩展应用 → 在扩展应用中定位并扩展目标页面/表单 → 在扩展后的表单上新增字段。原始应用若已有扩展，应先复用，不重复创建；官方快速入门指出同一原始应用只允许扩展一次。
- 取得扩展表单的精确 `formNumber`、`formId` 和表头/单据体实体 key 后，再调用 `kingdee_meta_prepare_form_extension` 检查元素读取情况；若目标字段不存在，使用 `kingdee_meta_plan_add_field` 预览，人工核对后再通过 `kingdee_meta_commit_write` 提交并回读验证。
- 本 MCP 不猜造“扩展应用/扩展页面”写入接口，也不绕过服务端归属检查。当前实现已知的 `createPage` 是通用创建页面路由，不能据此认定它等价于标准应用/表单继承扩展。
- 参考：金蝶开发者门户《[苍穹开发平台快速入门（一）](https://developer.kingdee.com/article/[REDACTED_ID])》《[苍穹拓展标准单据按需修改标准单据](https://developer.kingdee.com/article/[REDACTED_ID])》《[快速入门（三）——新增字段、界面规则、业务规则](https://developer.kingdee.com/article/[REDACTED_ID])》。

### 3.4 已有测试环境读回记录

项目记录显示，在 `[LOCAL_ENV]` 的独立测试表单 `hbfy_mcptest` 中曾验证：

- 文本、下拉、基础资料字段和单据体文本字段的写入及 Schema/元素回读。
- 简单属性、下拉选项、过滤/展示属性、布局容器/页签/移动控件的部分写入和回读。
- 测试操作、按钮绑定、列表列、规则的部分写入和回读。
- KingScript 与 Java 插件元数据注册及插件配置读取；脚本创建记录曾回读，但 `compiled=false`，不等于已编译或运行。
- Java 测试插件在测试环境页面操作中写入表头 `hbfy_testnote="123"`、明细 `test1="1"`、`test2="2"` 的行为有历史验证记录；这不代表所有插件类型或一般业务流程均验证通过。

上述记录只适用于注明的测试表单及当时测试环境；不要将其外推为生产环境验证。

## 4. 开发知识与本地项目能力

- `kingdee_ai_suite_dev_knowledge`：本地检索 AI 套件/灵基开发知识，返回命中内容、来源及已知限制。
- Java 插件测试工程位于 `java-plugin-test`，本机 JDK 路径为 `D:\android\jbr`，SDK JAR 位于 `java-plugin-test\sdk`，有独立 `build.ps1`。
- KingScript 编译：历史记录定位了平台内部编译类/调用链，但没有证据证明 MCP 已提供可直接调用且在目标环境可用的完整编译接口。
- Java 编译成功、JAR 存在或元数据注册成功，不等于平台实际部署、事件执行或重启后持久化成功；需分层验收。

## 5. 写操作保护与推荐执行顺序

对业务记录或元数据做写入时，建议依次执行：

1. 只读查询目标应用/表单、字段/API Schema、目标账套依赖与当前状态。
2. 生成并审核请求预览，确认业务对象、组织、必填字段和关联编码。
3. 仅对用户指定的目标调用写接口；标准 API 写入要求准确的 `confirm_write`。
4. 查询回读新增记录/元数据，核对 ID、编码、字段值和状态；需要时再调用独立提交/审核 API。
5. 记录请求结果和回读证据；未执行的环节标记为“未验证”。

## 6. 能力结论

**结论：**当前 KingdeeAI MCP 不只是元数据 MCP。工具目录里有业务单据和基础资料记录的创建/保存 API，也有对应查询及部分提交、审核等 API；另有灵基/苍穹元数据读写与开发知识检索工具。

**但本次盘点没有创建任何业务记录。**对任一具体单据或基础资料，仍需核对接口是否启用、授权和必填依赖，并在测试环境完成“写入 → 回读 → 状态验证”后，才能标记为该对象实际可用。

## 7. 主要本地依据

- `flagship_api_server.py`：API 搜索、参数校验、确认写入和调用逻辑。
- `api_catalog.json`、`official_standard_catalog.json`：已导入的 REST API 目录快照。
- `kingdeeai_metadata_extension.py`：灵基/苍穹元数据工具与写入预览/提交逻辑。
- `元数据能力验证记录.md`：测试表单、字段、布局、插件与事件验证记录。
- `docs/AI_SUITE_DEVELOPMENT_KNOWLEDGE.md`：本地 AI 套件/灵基开发知识库内容。

## 8. 标准 API 业务数据实测（2026-11-20，[LOCAL_ENV] 测试环境）

本次在 `http://[REDACTED_PRIVATE_IP]:31101/ierp`、组织 `[LOCAL_ENV]`（蝶云本机开发）上通过 KingdeeAI MCP 实际写入并回读：

| 对象 | 编码 | 状态 | 说明 |
| --- | --- | --- | --- |
| 客户 | `Cus-000001` | 已审核 | [TEST_OBJECT] |
| 物料 | `[TEST_CODE]` | 已审核 | [TEST_OBJECT]，产成品、启用销售与库存 |
| 供应商 | `MCP-SUP-001` | 已审核 | 其他入库/采购入库必填 |
| 仓库 | `[TEST_CODE]` | 已审核 | 原环境无任何仓库，需新建 |
| 汇率表 | `MCP-ERT` | 已审核 | 销售出库必填，原环境为空 |
| 销售订单 | `[TEST_ORDER]` | 已审核 | 10 kg，含税单价 113，价税合计 1130 |
| 销售出库 | `XSCK-261120-000005` | 已审核 | 7 kg，`srcbillentity=sm_salorder` 关联订单行 |
| 其他入库 | `QTRK-261120-000008` | 已审核 | 100 kg |
| 采购入库 | `MCP-PI-001` | 已审核 | 100 kg |

已验证的接口：`/v2/basedata/bd_customer/query`、`/v2/basedata/bd_material/batchQuery`、`/v2/basedata/bd_supplier/{add,query,batchSubmit,batchAudit}`、`/v2/sbd/bd_warehouse/{getList,query,batchAdd,batchSubmit,batchAudit,batchUpdate}`、`/v2/base/bd_exratetable/{add,getByNumber}`、`/v2/sm/sm_salorder/{batchAdd,batchUpdate,batchSubmit,batchAudit,batchUnaudit,batchUnsubmit,query}`、`/v2/im/im_saloutbill/{batchAdd,batchSubmit,batchAudit,batchUnSubmit,batchDelete,query}`、`/v2/im/im_otherinbill/{batchAdd,batchSubmit,billbatchAudit,batchUnaudit,batchDelete,query}`、`/v2/im/im_purinbill/{add,batchSubmit,batchAudit,query}`、`/v2/im/getInventorySum`、`/v2/im/getInventoryDetail`。

需要注意的环境事实：

- DTS 目录 1198 条 v3 路由 `enabled` 全为 0，当前租户未发布，调用只会 404/405；可用的是官方标准目录的 v2 接口。`list_existing_apis` 已增加 `published` 标记与提示。
- 库存记账不可靠：入库审核后余额不更新，需“反审核 → 提交 → 审核”再触发；记账后即时库存数值与单据数量不一致，出库审核的可用量校验与 `getInventorySum` 结果也不一致。库存相关结论以系统界面为准。
- 销售订单已出库数量等字段不在 `sm_salorder/query` 的返回视图中，只能通过销售出库单上的来源字段验证订单与出库的关联。

### 销售汇总工具 `sales_summary`

> 下述为 2026-11-20 历史记录。当前版本返回 `period_order_minus_outbound_qty`（期间下单减发货），不代表订单未出库余额；物料筛选要求订单和出库均有可识别的明细。旧字段 `unshipped_qty` 已移除。

新增只读工具 `sales_summary(start_date, end_date, group_by, org_number=None, page_size=500, max_pages=20)`，`group_by` 支持 `customer / material / month / day / customer_material / none`。下单取销售订单（`/v2/sm/sm_salorder/query`，按 `start_bizdate/end_bizdate`），发货取销售出库单（`/v2/im/im_saloutbill/getList`，按 `start_biztime/end_biztime`），返回每个分组的下单单据数、数量、不含税金额、价税合计，以及发货的同样指标和“未出库数量”（下单 − 发货）。

2026-11-20 在 [LOCAL_ENV] 用真实单据验证：客户/[TEST_OBJECT] 下单 1 张 10 kg、价税合计 1130，发货 1 张 7 kg，未出库 3 kg；六种分组口径结果一致。聚合逻辑拆在 `kingdeeai_sales_summary.py`，配套 `test_sales_summary.py` 7 项单元测试。

### 单据转换（下推）能力

新增两个工具：

- `list_convert_rule_ids(app_number)`：调用 `/kapi/app/open/getConvertRuleIdsByAppNumber`（注意是 `/kapi/app`，不是 `/kapi/v2`）列出某应用下的转换规则内码，例如 `sm` 返回 66 条。
- `push_bill(source_entity, target_entity, rule_id, bill_ids, entry_ids=None, confirm_write='push')`：调用 `/v2/msbd/pushAndSave` 执行下推并保存；返回 `pushSuccess`、`targetBills` 及来源单信息，失败时抛错并带 `pushFailMessage`。

2026-11-20 在 [LOCAL_ENV] 实测：`sm_salorder → im_saloutbill` 的规则 ID 为 `[REDACTED_ID]`，把 `[TEST_ORDER]` 下推生成 `XSCK-261120-000007`（10 kg），补齐仓库/币别/汇率表/业务类型/库存事务后提交、审核成功。下推生成的单据是暂存状态，字段映射不完整，必须回读补齐后再提交审核。

`/v2/botp/push/execute`、`/v2/botp/linktracker/*` 在该环境返回 406（BotpPushController / LinkTrackerController 未部署），因此下推关系不能用 linktracker 回查，只能以 `pushAndSave` 的返回值为准。

### 报表页面能力（2026-11-20 新增）

- `kingdee_meta_describe_report(form_number)`：只读检查报表页面，返回实体、字段、列表列、过滤控件、已挂插件，并给出 `readiness` 提示（缺字段、缺列控件、缺报表数据插件）。
- `kingdee_meta_plan_report_fields(form_number, entity_key, fields)`：批量给报表加字段，一次生成 `modifyMeta` 的多个 `add` 操作与确认摘要。
- `kingdee_meta_plan_plugin(..., target_type="REPORT_FORM")`：把报表数据插件注册到报表页面。

限制：金蝶苍穹报表没有纯元数据数据源，报表行数据必须由实现 `kd.bos.entity.report.IReportListDataPlugin#query(ReportQueryParam, Object)` 的插件提供，插件需编译成 JAR 并由 mservice 加载。报表页面本身只能配字段、列、过滤控件和插件注册。

配套文件：`java-plugin-test/src/SalesSummaryReportPlugin.java`（骨架）、`java-plugin-test/build-report-plugin.ps1`（编译打包脚本）。

### 报表数据插件注册（2026-11-20 实测）

- `/kapi/v2/devportal/ai-meta/plugin/register` 和 `/plugin/update` **只接受表单编码**（`application/x-www-form-urlencoded`）；用 JSON 提交时服务端会把 `targetType` 判成空，报 `registerPlugin.param.targetType: 不能为空`。
- 报表页面的数据插件在平台上的枚举值是 `BILL_FORM`（页面插件），不是 `REPORT_FORM`。实测 `hbfy.rpt.SalesSummaryReportPlugin` 以 `BILL_FORM` 注册成功，`getFormPlugins` 回读为「表单插件 / Java / isv=hbfy」。
- 新增工具 `kingdee_meta_set_plugin_enabled(form_number, class_name, enabled, target_type='BILL_FORM')`，用于启用或停用已注册插件；`-p` 插件未部署 JAR 时先保持停用。
- 当前 `hbfy_mcp_report_api_test` 已注册 `hbfy.rpt.SalesSummaryReportPlugin`（停用状态），等 JAR 进入 mservice 后启用即可。
- 插件源码 `java-plugin-test/src/SalesSummaryReportPlugin.java` 已用 Eclipse 编译器对 `sdk/*.jar` 编译通过，产物 `java-plugin-test/build/mcp-sales-report-plugin.jar`。

## 9. PLM 实机验收

验证日期：2026-12-08 至 2026-12-09。仅在测试账套使用合成样本，真实执行并回读；不代表生产环境验收。下表区分「端到端由 MCP 执行」和「MCP 配合系统原生功能」。

| 能力 | 已验证路径 | 实机结果与边界 |
|---|---|---|
| 创建产品库 | KingdeeAI MCP 写入，系统回查 | 测试产品库成功创建；未验证产品库角色与成员管理。 |
| 新建并查询研发文档 | KingdeeAI MCP 写入和读取 | 新建后按版本 ID 回读，编码、分类和版本一致。只验了文档记录，不含上传真实附件。 |
| 创建、修改并查询 EBOM | 专用 MCP 连接调用官方接口，MCP 回读 | 已验证单层测试 BOM 的父子物料、子项版本、数量和单位；修改后回读无重复行。当前快捷工具直接提供 `query_bom`，创建和修改未封装为快捷操作。 |
| EBOM 下推内置 ERP 制造 | PLM 原生下推，MCP 回读制造 BOM | 已验证目标组织内生成一张制造 BOM，子项和数量匹配；不代表独立 ERP、多组织或重试场景已验证。 |
| ECR 审批及转 ECN | MCP 发起或处理审批，原生流程回写，MCP 调用标准转换 | 审核状态已回写，生成的 ECN 与对应 ECR 关联正确。须有已配置的流程和转换规则。 |
| 已启用审批流的定义、节点与方案 | 通过真实 MCP 按 ECR 实体找到已启用的测试流程，按流程定义 ID 回读到开始、人工、审批、结束及同定义的唯一默认方案。按编码+版次读到同一个已启用版本 0003；版本 0001 能读到，但属历史版本且已停用。 | BOM/设计变更通知单在同一权限下未查到启用流程；仅验证配置回读，未配置、发布、启动新流程或推 ERP。 |
| ECN 生效与版本追溯 | 原生操作生效，独立回读 | 隔离测试文档由旧版变更为新版并归档；未改动或再次下推制造 BOM。不计为 MCP 独立执行生效。 |

### 9.1 补充验收：PLM 与内置制造侧

以下是隔离样本的实测结果。使用官方 API 的记录不表示相同操作已加入 PLM 快捷工具目录。

| 能力 | 实机验证 | 验收边界 |
|---|---|---|
| PLM 物料申请建单 | 用 MCP 调用已发布的新增物料申请接口，提交单张测试申请；按名称与生成单号各回读一条，同一主键，测试产品库与文件夹一致。 | 只通过了建单与主表回读；无分类对照用 `classifyId="0"`。未验证行级分类规则、审批、执行或优选。 |
| 两级研发 BOM 建立与回读 | 预先准备的测试主件通过 MCP 创建上层 EBOM；分别回读上层和子装配，3 套 × 每套 2 个 = 6 个。 | 测试主件由原生页面预置；BOM 创建、回读走 MCP。6 个为研发 BOM 回读计算，不是 ERP 多级展开。另经 MCP 确认父 BOM 指向子 BOM V1.5，指定 V1.5 和省略版本均返回 V1.5；同编码指定历史 V1.1 时返回 BOM_ERR_006，未静默返回 V1.5。物料行未锁版，升版后的子 BOM 引用稳定性仍未实测。 |
| 研发文档历史版次回读 | 经模型查询检出同一测试文档的 A.1、B.2，再按两个版次主键分别独立读取；对照 `latestOnly=true` 只返回 B.2。 | 只验追溯读取，不将历史原生生效算作 MCP 独立生效。 |
| BOM 查询参数优先级 | 在两份已知测试 BOM 上交叉传入冲突的 `fid` 和 `bomCode`，实际结果跟随 `fid`；省略版本时得到当前版。 | 调用端应核对返回编码与版次；不能据此承诺历史版都可查。 |
| CAD 规则读取 | MCP 读取到已启用规则：不生成物料/BOM 的图纸，在导入或检入时不校验物料索引。 | 仅验规则读取；未验实体 CAD 文件注册、上传、导入或检入。 |
| ERP 制造 BOM 生效日期及用量正查 | 对已存在的一层测试制造 BOM，生效前一秒无子项，生效时刻出现子项。需求从 1 件到 3 件时，BOM 单耗仍为 2，基础需求量从 2 变 6；另一测试 BOM 单耗 1，3 件展开为 3。 | 通过正式 `/v2/mpdm/getBomForwardExpandResult` 只读计算，独立回查原单耗 2 和 1 均未变；不代表重新下推、ECN 后的 ERP 变更、多层正查、反查或库存占用。 |
| ERP 制造 BOM 批量正查的来源分组 | 同一 BOM 在同一请求内按两个不同的来源标识分别展开 1 套和 3 套，返回基础需求 2 和 6 pcs，单耗均为 2。 | 按 expandsource 对齐返回结果，不按顺序或 BOM ID 接结果；同一制造行及来源 PLM 行保持一致，未重新下推。 |
| PLM 分类树组合筛选 | 按模型与实例类型组合实测：物料模型不限类型 1 条抽象根，仅实例型 0；文档模型对应 2 条与 1 条。 | 文档为筛选正对照。只说明当前授权范围可见的实例分类，尚未验物料分类规则或优选结果。 |
| 多级研发 BOM 的物料版次追溯 | 同一测试总成两层分录，分别用 targetId 命中独立物料模型查询的 A.1 版本；子装配 BOM 本身是 V1.5，BOM 表头主件 ID 不等于物料版本 ID。 | 两层锁版标记均为否；顶层无制造关联，只有子装配已有制造 BOM。未执行下推。 |
| PLM → ERP 子项双向追溯 | 两份现有测试制造 BOM 均可从研发侧 BOM 头和子项查到对应 ERP 头、行，再从 ERP 正查行定位同一 PLM 明细主键。 | 对照的单耗是 2 和 1，单位均为 pcs；只读取已存在的映射，未执行下推或工程变更。专用样本 V1.1 回读仍对应原制造 BOM，查预期 V1.2 明确返回不存在；其中一个子件内码尚不能与物料模型版次独立匹配。 |

另已通过官方比较入口对两件测试研发物料回读 38 项模型属性；两件样本的分类属性和优选属性均为空，只说明这两件样本未提供该数据，不代表分类规则或优选验收。物料申请不能用空结果或不可访问字段代替审批、分类和物料生成的业务证据。

**不计入已验证能力：** 标准研发物料批量查询在测试环境因服务端权限组件缺失未通过；试验性查询只通过了有权账号的正向读取，产品库权限反向对照未通过，不随仓库发布。CAD 查询、分类属性查询及目录中其他未实测的操作，不因工具已注册而标为通过。

工具参数、写入确认及入口见 [PLM 使用说明](../README.md#plm-使用说明)。

## 10. 项目云与高级项目管理实机验收

以下能力在测试账套通过实际 MCP 执行或回读；不代表项目云已全链路验收。

| 能力 | 实测通过范围 |
|---|---|
| 基础项目执行 | 测试项目立项、WBS 父子任务，以及单任务的开工、工时确认、完工均有独立回读；0.2 小时只确认一次。 |
| 计划依赖、正排与倒排 | 写入并回读一条零时滞 FS 依赖；正排、倒排均返回试算，试算未改原计划。另通过正式入口单独保存测试里程碑日期，从 12/14 到 12/15，基线仍为 12/14。未验整张甘特计划批量保存。 |
| 计划基线与任务变动对照 | 用任务号跨基线和当前计划比对 3 节点，只有测试里程碑的起止各晚 1 天；另两节点不变。依赖新增一条 FS，移除 0 条。正式执行快照只返回 2 个业务叶子，不含 WBS 根；需求分录 0，不能算齐套或发货。 |
| 任务执行快照日期 | 同一测试项目：项目建立前一天明确返回业务 404；随后两天各返回所请求日期，两份快照均有 2 个业务任务节点、0 条需求分录。无快照不等于有快照但需求为 0；样本任务日期未变，未验证重排后的快照历史冻结。 |
| 独立项目业务关闭 | 仅对无销售、采购、生产、验收或财务关联的样本，回读从未开始、进行中到业务关闭；不代表有业务项目可正常结项。 |
| 项目风险草稿与台账回读 | 已发布标准新增接口使用短唯一风险编号，在隔离测试项目新建并独立回读唯一一条低优先级风险，状态为未指派、应对人为空。测试项目的里程碑和验收就绪度未变；未指派、通知、审核或处理风险。另用正式部分更新接口仅改草稿名称，风险台账与项目关联清单双路回读一致；纳入核对的 19 个字段仅名称变化，未指派状态和优先级不变。 |
| 验收条件预检 | 有未完成里程碑的样本判为不通过；无里程碑、交付物和验收资料的空项目判为数据不足。未生成正式阶段/终验单。 |
| 里程碑完工与验收就绪度 | 同一隔离项目：无里程碑判数据不足；发布但未完工判不通过。缺任务业务类型时，状态调用外层成功但逐项未生效；仅补手工“其他类型”后，逐项开工和完工均成功，独立回读已完成、就绪度 100%、遗留 0。未修改任务负责人，未生成或提交正式验收单。 |
| 预算/工时快照与日期对照 | 正式按项目和日期回读：测试日总预算 1,000、已执行 0、剩余 1,000、实报 0.2 小时、成本 0；上一日缺快照，不视为金额 0。仅验证查询，未验占用或入账。 |
| 已确认工时明细 | 项目级同日窗口回读唯一已确认汇报 0.2 小时，与单据及快照一致；同一窗口加现用任务内码筛选返回空，不能当作零工时。使用授权项目和日期回读后按任务号核对。 |
| 正式项目验收单草稿（限 [LOCAL_ENV]） | 使用专用 MCP 保存入口仅新增 1 张非最终验收草稿；独立 MCP 精确回读同一单、状态 A、不含子项目。测试项目仍为进行中。服务器端对错项目请求拒绝写入。 |
| 草稿与就绪度口径对照 | 同一 [LOCAL_ENV] 测试项目：单据查询确认为唯一草稿，独立就绪度查询里程碑 1/1、结论通过，但已有验收单列表仍为 0，项目仍进行中。就绪度通过不等于正式验收完成；未执行附件、提交审批或终验。 |
| 阶段验收单精确状态查询（限 [LOCAL_ENV]） | Java 17 修正版部署后，使用签名 MCP 只读查询，仅返回指定测试项目的 1 张阶段验收单，状态 A（草稿）、非终验、不含子项目。该入口限单据和授权身份；只验证了状态 A，未实测 B/C 或写操作。 |

附件上传、正式验收提交/审批与终验、预算占用/成本入账以及项目销售发运闭环不在上列通过范围内。草稿试点仅限指定 [LOCAL_ENV] 项目和已授权连接，不是通用生产入口。


## 2026-12-12 本地工具盘点

- [当前功能与验收边界](MCP_CAPABILITIES.md)
- [内部工具入口及验收明细](KingdeeAI_MCP_RUNTIME_20261212.md)
