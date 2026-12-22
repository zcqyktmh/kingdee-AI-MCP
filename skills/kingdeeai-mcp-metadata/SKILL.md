---
name: kingdeeai-mcp-metadata
description: 使用 KingdeeAI MCP 在金蝶苍穹开发平台查询或扩展标准应用、单据和字段时使用；适用于旧版开发平台与灵基元数据配合的工作流。
---

# KingdeeAI MCP 元数据扩展

先确认当前聊天可见 KingdeeAI MCP，调用前简述目标、参数、只读或写入边界及验证方式。优先使用用户指定平台；用户指定“开发平台”时不要选“开发平台（New）”。不扫描其他 MCP 代替用户选择。

## 标准单据加字段

1. 用 `kingdee_meta_query_forms` 查显示名称，记录真实 formNumber/formId；`get_developer_info` 读取开发商前缀。调用 `prepare_form_extension` 检查归属。查询 app 时按实际回包过滤；按编码查表单为空时改用显示名称，避免误认不存在。
2. 原厂表单拒绝读取时，先查是否已有当前开发商对目标应用的扩展，优先复用。没有时在旧版开发平台「应用管理 → 快速扩展继承 → 扩展应用」选原厂应用，核对编码/名称后创建。不要将通用新建页面等同扩展。
3. 进入扩展应用对应功能分组，在「源应用」目标页面卡片底部选择标题为“扩展”的操作，核对源页面编码、扩展页面编码并创建；从“本应用”回读源页面关系。用户指定 ego 时沿用同一 TaskSpace。
4. 用显示名称在扩展应用查询表单，取返回的 formId；读取 schema 确认主实体与明细实体，不猜 key。`plan_add_field` 预览名称、类型、字段键、列名及 parentScope；提交 `commit_write` 时原样传预览的 `operation`、`request_body`、`confirm_write`。本地参数校验失败可补参；网络超时或不明确写入结果时先回读，绝不盲目重试。
5. 回读 schema 和 `list_elements`，分别确认字段类型、实体 parentKey 和页面控件 parentKey；运行页面显示与保存测试仅在适当的测试环境/测试数据进行。报告元数据、控件与实际运行验证的不同状态。无须修改已有字段或原厂页面。

## 已验证示例（2026-11-19，[LOCAL_ENV]；仅作为例子，不跨环境复用 ID）

采购管理 `pm` → 扩展应用 `hbfy_pm_ext` → 源页面 `pm_purorderbill` → 扩展页面 `hbfy_pm_purorderbill_ext`。主实体键为该扩展表单编码；`采购备注` 字段键 `hbfy_purchase_note`、类型 `TextField`，控件回读 parentKey 为 `fs_baseinfo`。实际环境的账号、应用、编码、布局、权限都可能不同，必须重新查询。

密钥仅放现有配置，不输出或提交仓库。元数据回读不等于已发布或用户页面已验证；变更前记录现状并说明回滚边界。

## 制造企业销售测试数据

- 先确认目标是测试环境；查现有销售组织、客户、物料主档及销售/库存组织信息、单位、仓库、单据类型、业务类型和库存，再决定是否新增。物料按制造场景明确自制/外购、销售与库存属性，示例编码不能当成环境实值。
- 使用 KingdeeAI MCP `list_existing_apis` 搜索客户、物料、物料组织公共/销售/库存信息、仓库、销售订单及销售出库接口，再查看必填字段；API 目录包含接口不等于租户已发布或授权。2026-11-20 [LOCAL_ENV] 测试中客户、物料及物料销售信息 GET 返回 HTTP 404；不要无限重试或以空结果当成没有资料，应检查租户接口发布/授权，必要时通过业务界面核实。
- 订单页面可查看组织和客户选择列表；列表“暂无数据”仅证明当前组织与过滤条件下无可选记录。销售订单和销售出库应通过实际下推/来源明细关系关联并回读，独立新建出库不证明已回写订单。验证库存是否充足，未经确认不要通过负库存绕开。保存、提交、审核、库存变动分别回读，不盲重放写请求。

## 标准 OpenAPI 调用契约（2026-11-20 [LOCAL_ENV] 实测）

- 基础资料走官方 v2 路径：`/v2/basedata/bd_customer/query`、`/v2/basedata/bd_material/batchQuery`、`/v2/sbd/bd_warehouse/getList`。DTS 目录里 `/bd/bd_customer` 一类的 v3 路径在当前租户返回 404（`Cannot found OpenAPI(or disabled)`），属于路由未发布，不是参数写错；不要用 v3 猜路径，改用官方目录接口。
- 同一个 v2 网关内有三种请求体层级，按官方 `detail_tag` 的「请求结构示例」照抄：
  - 查询：`{"pageSize":N,"pageNo":1,"data":{...}}`
  - 批量新增：`{"data":[{...}]}`
  - 批量提交/审核/撤销：`{"data":{"ids":[...]}}`（销售订单）或 `{"data":{"number":[...]}}`（仓库）；传数组会报 `JSONArray cannot be cast to Map`。
- HTTP 200 也可能是业务失败，必须检查 `status` 和 `errorCode`，不能只看状态码。
- 单据写法：`batchAdd` → `batchSubmit` → `batchAudit`；已审核单据要改字段先 `batchUnaudit`（`batchUnsubmit` 会提示“单据状态必须是已提交才能撤销”）。销售订单 `batchUpdate` 明细必须带 `orderdeliverentry`（id + d_planqty）。

## 测试环境基础资料自检顺序（2026-11-20 [LOCAL_ENV]）

1. 组织：`/v2/base/bos_org/getList`，确认 `fisinventory`。
2. 客户/物料：`/v2/basedata/bd_customer/query`、`/v2/basedata/bd_material/batchQuery`，用 `data.number` 精确查，先查后建。
3. 仓库：`getList` 必填 `data.createorg_number`；没有就 `batchAdd`（`isopenlocation` 等四个布尔必填）→ `batchSubmit` → `batchAudit`。
4. 汇率表：销售出库必填 `exratetable_number`；`/v2/base/bd_exratetable/getByNumber` 查不到时先 `/v2/base/bd_exratetable/add`（number/name/expirydate/cur_number），新增后即为已审核状态。
5. 库存：`/v2/im/getInventorySum` 的 params 键是 `org`。任何出入库前先确认库存组织**已结束初始化**，否则销售出库报“库存组织‘X’未结束初始化，不允许进行库存业务”，其他入库直接抛 `startedInvOrgs is null` 的 NPE。结束初始化没有 OpenAPI，必须由人在「供应链 → 库存管理 → 初始化」操作，不要用负库存绕过。

## 销售订单 → 销售出库 全链路（2026-11-20 [LOCAL_ENV] 已跑通）

请求体一律是官方 v2 标准接口，字段照抄官方 `detail_tag`，不要自创字段名。

- 销售订单：`POST /v2/sm/sm_salorder/batchAdd`，body `{"data":[{bizdate, org_number, customer_number, billtype_number:'sm_SalesOrder_STD_BT_S', biztype_number:'210', settlecurrency_number:'CNY', billentry:[{linetype_number:'010', material_number, unit_number, e_stockorg_number, entrysettleorg_number, qty, price}]}]}`。提交/审核用 `{"data":{"ids":[<单据id>]}}`；改价要 `batchUnaudit` 后 `batchUpdate`，且明细必须带 `orderdeliverentry`（id + d_planqty），否则报“billentry.orderdeliverentry 必填”。
- 销售出库：`POST /v2/im/im_saloutbill/batchAdd`，必填 `org_number, billtype_number:'im_SalOutBill_STD_BT_S', biztype_number:'210', invscheme_number:'210', biztime, customer_number, bizorg_number, currency_number, settlecurrency_number, exratetable_number, exratedate, exchangerate, paymode, istax`，明细必填 `linetype_number, material_number, qty, warehouse_number, discounttype:'NULL', entrysettleorg_number`，出库属性用 `outinvtype_number/outinvstatus_number/outownertype/outowner_number/outkeepertype/outkeeper_number`。
- 关联来源订单：明细加 `srcbillentity:'sm_salorder'`、`srcbillid:<订单id>`、`srcbillentryid:<订单行id>`、`srcbillnumber`、`srcbillentryseq`，保存后回读能确认来源关系。出库提交/审核用 `{"data":{"billno":[...]}}`。
- 其他入库提交要求“业务部门和供应商不能同时为空”，其他出库要求“领用部门和客户不能同时为空”，采购入库必须给 `trdbillno`（第三方业务编码）并用 `billtype im_PurInBill_STD_BT_S` + `biztype/invscheme 110`。
- 库存记账不可靠：2026-11-20 [LOCAL_ENV] 上入库单审核成功后余额表不更新，需要“反审核 → 提交 → 审核”再触发一次才会记账；记账后即时库存数值与单据数量对不上（同一时刻出现 7/100/200 kg），出库审核的可用量校验读到的值与 `getInventorySum` 查到的也不一致。因此**库存类结论必须以系统界面为准**，接口数值只能作为参考。

## 路由选择（2026-11-20 [LOCAL_ENV] 实测）

- DTS 导出的 1198 条 v3 路由在当前租户 `enabled` 全为 0，即未发布：调用只会得到 404/405（`路径为【/x】的API可能被禁用了或不存在`）。`list_existing_apis` 现在会返回 `published` 标记并给出提示，看到 `published:false` 就不要硬试。

## 报表过滤元数据注意事项（2026-11-27 实测）

- 报表过滤项必须同时写入 `reportfilterap.ShowFilterFields` 与 `ReportFilterFieldConfig.reportFilterFields`，字段键和顺序一致；仅写 `ShowFilterFields` 可能导致筛选项不显示。
- 当前销售订单通知明细报表过滤顺序为“开始日期、结束日期、客户、物料”；日期为 `DateField`，客户/物料为 `BasedataField`。对应控件需在 `reportcommfilterpanelap` 下且 `Invisible=false`，展示列控件应从过滤区域移出并隐藏。
- 该环境的 `/property/setReportFilters` 返回 404；使用受支持的 `/property/setProperties` 设置两项属性。平台可能在写入成功后仍返回“所有属性设置未生效”，必须分别回读两个属性后判断，避免盲目重试。
- 自定义查询插件场景不要猜 `dataSourceId`、`compareTypeId`；插件消费的过滤键必须与两个过滤元数据配置完全一致。基础资料字段的资料类型必须从字段定义或元数据回读确认，无法确认时要求显式提供，不要按名称推断。
- 元数据回读不等于运行页面筛选验证。用户要求自己测试时，不打开浏览器；交代已验证的元数据状态及页面尚待用户验证的边界。

## 报表页面（2026-11-20 实测）

- 报表（`ReportFormModel`，源页面 `bos_rpttpl`）**没有纯元数据的数据源**：根节点 69 个属性里只有 `Plugins / FilterForm / AsynQuery`，布局是进度条 + 报表过滤控件 + 工具栏 + 报表列表 + 空数据提示，没有数据集或 SQL 属性。
- 行数据必须由报表数据插件提供，接口是 `kd.bos.entity.report.IReportListDataPlugin#query(ReportQueryParam, Object) → kd.bos.algo.DataSet`；KingScript 的目标类型（BILL_FORM/LIST_FORM/MOBILE_*/OPERATION/BASEDATA_CONTROLLER）不含报表数据，不能代替。
- 插件的 JAR 必须由 mservice 加载，MCP 只能做元数据（字段、列、过滤控件、插件注册），不能上传或部署 JAR。
- 相关工具：`kingdee_meta_describe_report` 检查字段/列/过滤/插件是否齐备，`kingdee_meta_plan_report_fields` 批量加字段，`kingdee_meta_plan_plugin(target_type="REPORT_FORM")` 注册数据插件，`kingdee_meta_set_plugin_enabled` 启用/停用；`kingdee_meta_plan_create_report` 建空报表页面。
- 插件注册接口 `/plugin/register`、`/plugin/update` **只接受表单编码**（`application/x-www-form-urlencoded`），发 JSON 会报 `targetType 不能为空`；报表页面的数据插件在平台上的目标类型枚举值是 `BILL_FORM`（页面插件），不是 `REPORT_FORM`，MCP 会自动转换。
- 没有数据插件时，报表点查询只会显示“请先点击查询按钮查询数据”，不要把它当成取数失败去反复改过滤条件。

## 单据下推（2026-11-20 [LOCAL_ENV] 已跑通）

- 规则 ID 获取：`GET {base}/kapi/app/open/getConvertRuleIdsByAppNumber?appNumber=sm`。注意前缀是 `/kapi/app`（集成云 1.0 网关），换成 `/kapi/v2/...` 会 404；返回的是规则内码数组，不带单据名称。
- 本租户 `sm` 有 66 条规则；**销售订单 → 销售出库单**的规则 ID 是 `[REDACTED_ID]`（2026-11-20 实测，成功把 `[TEST_ORDER]` 推成 `XSCK-261120-000007`）。规则 ID 跨环境不通用，换环境要重新取。
- 执行下推：`POST /v2/msbd/pushAndSave`，body `{"sourceEntityNumber":"sm_salorder","targetEntityNumber":"im_saloutbill","ruleId":"<规则ID>","sourceBills":[{"billId":"<源单id>","entryIds":["<分录id>"]}]}`。返回 `data.pushSuccess`、`targetBills[].sourceBills`；失败时 `pushFailMessage` 为“无匹配规则”说明规则不对，可换下一条 ID 试。
- 下推生成的是**暂存**单据，且不会带 仓库、业务类型、库存事务、本位币、结算币种、汇率表、汇率日期、出库库存状态 —— 必须 `batchUpdate` 补齐后再 `batchSubmit` → `batchAudit`。
- `/v2/botp/push/execute` 和 `linktracker/*` 在本环境仍返回 406（`BotpPushController / LinkTrackerController not find`），所以下推关系只能用 `pushAndSave` 的返回值证明，不能用 linktracker 回查。
- 不要用 `batchAdd` 手写 `srcbill*` 冒充下推：这样既不占订单可出数量，也不回写已出库数量，且 `srcbill*` 字段在 BOTP 下推出来的单据里本来就是空的（关联关系存在 BOTP 关联表里）。
- MCP 里对应两个工具：`list_convert_rule_ids(app_number)` 取规则 ID，`push_bill(source_entity, target_entity, rule_id, bill_ids, entry_ids, confirm_write='push')` 执行下推。

## 销售汇总（MCP 内置）

要按客户/物料/日期出销售汇总时，直接用只读工具 `sales_summary(start_date, end_date, group_by, org_number=None, bill_status=None, customer_number=None, material_number=None)`，`group_by` 取 `customer / material / month / day / customer_material / none`；它同时汇总下单（销售订单）和发货（销售出库单）、给出“未出库数量”，不用再逐张单据拉取后在对话里手工加总。

口径与限制：

- `bill_status` 默认 `["C"]`（只统计已审核）；要看草稿或已提交传 `["A","B"]`。
- 日期口径：下单按**订单日期**、发货按**出库业务日期**；跨月出库会落在出库月份，不会回填到订单月份。要统一按订单日期，需要额外做订单—出库关联。
- 金额取明细 `amount`（不含税）与 `amountandtax`（价税合计），字段为空按 0 处理；客户或物料缺失会落到 `UNKNOWN` 分组。
- 每行带 `units`，合计带 `mixed_units`；多单位混算时工具会在 `warnings` 里提示，数量没有可比性。
- 分页上限默认 `max_pages=20 × page_size=500`，超出会截断并写入 `warnings`。
- `material_number` 只过滤销售订单明细，销售出库列表接口不支持按物料过滤。
- 可用的是官方标准目录的 v2 接口（1392 条），路径形如 `/v2/basedata/...`、`/v2/sm/...`、`/v2/im/...`、`/v2/sbd/...`、`/v2/base/...`，通过 `search_official_standard_apis` 搜、`call_official_standard_api` 调。
