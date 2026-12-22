> 这是当日其他运行环境的历史工具快照，并非本仓库当前工具清单；请以本仓库服务实际注册结果为准。

# KingdeeAI MCP 现有功能清单
盘点日期：2026-12-12。范围：本机 `flagship_api_server.py` 主服务；通过实际启动本地 MCP 并调用 `tools/list` 枚举。不是公开 GitHub 镜像，不含独立人员查询 MCP，也不等于某个客户端当前启用了全部工具。

## 一句话结论
共 **135 个工具入口**：**57 个手工封装入口（含 31 个元数据入口）**、**78 个导入目录映射**。导入工具名存在，不代表 [LOCAL_ENV] 已发布或授权；很多是旧 DTS 条目。官方通用 API 调用工具覆盖可查的标准接口，不按每条接口再计一个 MCP 工具。PLM、项目云的聚合工具也是一个入口支持多个子操作。

## 按业务看现有能力

| 模块 | 已提供的工具或业务入口 | [LOCAL_ENV] 验证范围与限制 |
|---|---|---|
| PLM | 产品库新增和修改；研发物料与文档新增、查询；BOM、分类属性、CAD 元数据查询。另经已授权接口处理 EBOM、变更单与 ERP 下推。 | 产品库、研发文档、样本 EBOM 新增、改版、多级反查及一次 ERP 下推有验收证据。ECR 审批样本有 MCP 回读，ECN 生效路径含原生操作，不算全程 MCP。分类树可查；标准物料批量明细存在服务端插件缺失历史。锁版、ECN 后再下推、分类规格写入、物料优选、CAD 文件实流均未闭环。新分类接口按要求不建，插件未启用。 |
| 项目云 / 高级项目管理 | 立项新增、提交、审核、查询；任务新增、发布与明细、甘特树；项目销售创建与关联入口；可调用核算主体、项目工时及其它已授权业务接口。 | 立项审核、任务发布、工时汇报确认、里程碑／依赖／基线、任务单点改期、部分正排与倒排、阶段验收草稿和就绪度、项目关联采购查询、默认成本主体回读有样本证据。未完成：正式阶段提交／审核、完整正排及甘特批量保存、项目销售关联闭环、采购收料入库链、标准费率写入及成本过账。 |
| 销售、采购与库存 | 销售订单查询、采购订单列表和明细、下单与出库销售汇总、转换规则查询与下推保存、制造策略批量核对、期初库存计划／查询／保存／提交／审核。 | 查询、部分单据动作与下推已有样本；期初库存写入依赖目标租户的专用 OpenAPI，不能仅凭工具存在判为生产可用。制造策略脚本工具只生成脚本；执行需有已发布的数据集成方案与确认。 |
| 基础服务与组织 | 行政组织（部门）查询、新增；表单、应用与基础资料元数据查询；导入目录还包含岗位、用户、许可等条目。 | 行政组织不等于业务组织；导入的用户、岗位、许可条目不能视为已开通。 |
| 灵基元数据与二开 | 查应用、表单、字段、布局、操作、规则、插件；预览新增字段、按钮、布局、操作、规则；KingScript 创建、更新、编译、测试；Java／KingScript 插件注册预览与启停；报表创建、字段、过滤配置；确认提交及回读。 | 标准对象通常要先建扩展；查询、预览、落地是三件事。报表页面配置不代表已完成取数；项目／PLM 流程设计配置与发布未跑通。 |
| API、报表与集成 | 导入/官方 API 检索、规格查询、确认后调用；本地 AI 套件与报表开发知识；执行已发布的数据集成；导入目录有预算、多维模型、管理报表和合并报表等。 | 预算/报表的目录条目不能当作该账套业务验收；只有确认启用、授权并实际回读的接口才算可用。 |

## 实际工具名索引
### 57 个封装入口
- `kingdee_ai_suite_dev_knowledge` — 只读检索本地金蝶 AI 套件/灵基开发知识。支持 KingScript、OpenAPI、ISV、插件、元数据、沙箱、发布、测试、注意事项等关键词；结果含来源与已知限制。
- `kingdee_report_dev_knowledge` — 只读检索平台报表过滤、订单行关联、验证及部署规范；结果含当前测试范围与限制。
- `list_existing_apis` — 搜索当前导入的 RESTful API。传 api_number 可查看完整路径、请求参数、必填项及字段说明；published_only=True 只看租户已发布的接口。
- `kingdee_data_integration_execute` — 执行已发布的数据集成方案。写操作；param_json 必须是平台方案要求的 JSON 字符串，确认时 confirm_write='/cm/integration/execute'。
- `search_official_standard_apis` — 搜索金蝶官方标准 OpenAPI 目录，覆盖查增改删等操作；先按关键词找接口，再用详情工具查看官方参数。
- `get_official_standard_api_spec` — 查看官方标准 API 的请求方式、路径、参数及原始官方说明。可传官方目录 ID 或 API 编码。
- `call_official_standard_api` — 按官方目录调用已同步且已授权的金蝶标准 API。所有非 GET/查询类接口要求 confirm_write 精确等于 API 编码；不会自动补授权或云更新。
- `kingdee_admin_org_query` — 查询行政组织（部门）；不代表查询到全部业务组织。
- `kingdee_admin_org_create` — 新增行政组织（部门）；需提供实际形态、上级编码，confirm_write 固定为 create_admin_org。
- `kingdee_plm_capabilities` — 列出 PLM 官方接口操作、接口 ID、写入边界和已知版本限制。
- `kingdee_plm_execute` — 直接调用支持的 PLM 官方 API；body 按官方规格填写，写入时 confirm_write 必须等于 operation。
- `kingdee_inventory_strategy_audit` — 只读批量核对物料库存制造策略；可按创建组织 ID 缩小范围，重复记录明确标记。
- `kingdee_inventory_info_build_integration_script` — 按金蝶云社区批量集成帖子生成物料库存信息目标数据处理 KingScript；只生成脚本，不执行或写入。
- `kingdee_opening_stock_setup_guide` — 返回初始库存接口安装前置条件及已验证范围；其他环境必须先配置自定义 OpenAPI。
- `kingdee_opening_stock_plan` — 只读校验期初库存计划；每行提供 material_number、warehouse_number、quantity，可选 unit_cost 和 amount。不会写入或查询金蝶。
- `kingdee_opening_stock_query` — 按组织编码、单号精确回读初始库存；目标环境须先配置自定义 OpenAPI。
- `kingdee_opening_stock_save` — 保存指定单号的完整库存单模型；先精确回读，已有单据仅允许暂存状态。confirm_write=save。
- `kingdee_opening_stock_submit` — 按回读的单据 ID 提交暂存单；confirm_write=submit，操作后回读。
- `kingdee_opening_stock_audit` — 按已回读的单据 ID 审核；confirm_write=audit，审核后回读状态。
- `kingdee_project_cloud_execute` — 项目云官方 API：query_approval、query_task、query_task_tree、query_cost_accounts、linkable_sales_orders、link_sales_order、create_project_sales、create_approval、submit_appro
- `query_standard_sales_orders` — 调用金蝶官方销售订单查询标准 API POST /v2/sm/sm_salorder/query。只读。
- `query_standard_purchase_orders` — 调用金蝶官方采购订单列表查询 POST /v2/pm/pm_purorderbill/getList。只读。
- `query_standard_purchase_order_details` — 调用金蝶官方采购订单详情查询 POST /v2/pm/pm_purorderbill/query。只读。
- `sales_summary` — 只读销售汇总：按客户/物料/月份/日/客户+物料分组，汇总销售订单（下单）与销售出库（发货）两个阶段的数量、金额、价税合计及未出库差额。默认只统计已审核单据。
- `list_convert_rule_ids` — 列出某应用下所有单据转换规则 ID（只读，走 /kapi/app/open/getConvertRuleIdsByAppNumber）。
- `push_bill` — 按转换规则执行单据下推并保存（/v2/msbd/pushAndSave）。写操作，确认执行时 confirm_write 传 'push'。
- `kingdee_meta_query_apps` — 查询当前账套可访问的灵基/苍穹业务应用。
- `kingdee_meta_query_forms` — 按名称查询表单；指定 app_number 时改用应用范围查询。
- `kingdee_meta_get_form_schema` — 读取表单元数据结构。请使用查询结果中的 formId。
- `kingdee_meta_get_developer_info` — 读取当前开发商/ISV 信息，用于生成自定义字段标识。
- `kingdee_meta_prepare_form_extension` — 只读检查当前表单能否由当前开发商继续做字段扩展；标准表单被拒时返回官方扩展步骤，不执行写入。
- `kingdee_meta_list_elements` — 读取表单元素列表；element_key 可用于缩小查询范围。
- `kingdee_meta_get_property_schema` — 读取某个元数据元素的属性定义、可编辑标记及选项约束。
- `kingdee_meta_get_properties` — 读取指定元素属性。建议一次只传一个属性名，以规避部分版本的批量读取异常。
- `kingdee_meta_read_capability` — 查询操作类型、已有操作、规则、插件、模板、基础资料或按钮/筛选预检查。operation 从错误提示列出的白名单选择；parameters 按灵基接口传入。
- `kingdee_meta_plan_add_field` — 预览新增字段；支持常用简单字段、下拉字段及基础资料字段。下拉须提供选项，基础资料须提供编码。
- `kingdee_meta_plan_form_changes` — 预览单据实体、界面布局和列表列的结构变更；form_number 精确匹配。仅接受灵基 MetaOp 支持的新增、修改或移动；不执行写入。
- `kingdee_meta_plan_toolbar_button` — 预览向现有工具栏添加按钮并绑定已有操作，不执行写入。
- `kingdee_meta_plan_layout` — 预览布局：add_panel、add_flex_panel、add_tab、add_tab_page 或 move_control；parent_key 从表单布局中读取。
- `kingdee_meta_plan_operation` — 预览新增单据操作；先查询已有操作和平台支持的操作类型。按钮绑定是后续独立操作，需单独预览和核验。
- `kingdee_meta_plan_rule` — 预览新增界面或业务规则。修改现有表单时请根据实际结构同时提供 itemId 和 mountPoint。
- `kingdee_meta_plan_script` — 预览创建 KingScript 记录；空 script_content 使用平台模板。提交后必须按脚本列表回查，不盲目重试。
- `kingdee_meta_get_script` — 只读获取 KingScript 内容与修改时间，遵循平台的归属和权限校验。
- `kingdee_meta_plan_update_script` — 读取脚本当前版本并预览更新；平台使用修改时间防止并发覆盖。
- `kingdee_meta_plan_compile_script` — 预览通过平台脚本推送接口重新编译已保存脚本；该操作会写入脚本。
- `kingdee_meta_plan_test_script` — 预览运行已保存的 KingScript 测试；脚本可能产生业务副作用。
- `kingdee_meta_plan_complex_property` — 预览 features、comboItems、filter 或 displayProp；读取当前服务端属性定义。comboItems 是全量替换。
- `kingdee_meta_plan_business_control` — 预览单据主实体的业务控制属性；提交后应回读 BusinessControl 逐项确认。
- `kingdee_meta_plan_plugin` — 预览插件注册；默认禁用。KingScript 必须提供 fpk，操作插件必须提供 operation_key。
- `kingdee_meta_plan_create_report` — 预览创建报表；校验开发商前缀、已有页面和模板；应用/分组标识须由调用方核对。
- `kingdee_meta_set_plugin_enabled` — 启用或停用已注册的插件；报表数据插件用 BILL_FORM（页面插件）。
- `kingdee_meta_describe_report` — 只读检查报表页面：实体字段、列表列、过滤控件、已挂插件，并给出取数能力缺口提示。
- `kingdee_meta_plan_report_filters` — 预览完整报表过滤配置；同时配置过滤字段定义和常用过滤控件，避免只写 ShowFilterFields 导致页面无筛选项。
- `kingdee_meta_plan_report_fields` — 预览给报表批量加字段；fields 每项含 biz_word、name、field_type。只生成 modifyMeta 计划，不写入。
- `kingdee_meta_plan_write` — 生成结构、建模、属性、操作、规则或插件注册请求的预览；不执行写入。写后应读取核对。
- `kingdee_meta_commit_write` — 执行已预览的元数据写入；确认摘要必须与 plan_write 返回值一致。
- `kingdee_meta_get_export_files` — 读取元数据导出结果（可能包含 Base64 文件内容）；不会写入本地目录。大文件可能超过响应上限。

### 78 个导入目录入口
以下只是运行时注册清单，不是可用性清单；请先核对目标账套启用状态，再决定是否调用。
- `kd_api_J3D36212_d70677`
- `kd_api_E149B0B_d55238`
- `kd_api_getHasCtrlQueryPermOrgIds_7d9dcd`
- `kd_api_getUserAgentLicense_312487`
- `kd_api_checkUserAgentLicense_3bea25`
- `kd_api_getTotalNumber_c0390c`
- `kd_api_getRemainNumber_c344b8`
- `kd_api_updateLicGroupAssignCount_c2d7a7`
- `kd_api_getProductInfo_5e7e05`
- `kd_api_getLicenseGroupDetail_0bd7af`
- `kd_api_getUserAgents_3b6333`
- `kd_api_checkUserAgentPerm_4fa61d`
- `kd_api_getHasPermUsedOrgs_54c807`
- `kd_api_IGA_ERP_getCurrentUser_4c6369`
- `kd_api_save_13a4a1`
- `kd_api_updateCommon_d63c92`
- `kd_api_rdem_extsysrecord_update_09428d`
- `kd_api_createCommon_b82ccc`
- `kd_api_rdem_extsysrecord_create_63c746`
- `kd_api_rdem_proj_pslsalenter_update_af53ac`
- `kd_api_rdem_proj_pslsalenter_create_ec6a6d`
- `kd_api_rdem_hoursdetail_update_ba9992`
- `kd_api_rdem_hoursdetail_create_e93e36`
- `kd_api_rdem_projtimecoll_update_8eda20`
- `kd_api_rdem_projtimecoll_create_a7662f`
- `kd_api_rdem_costaccount_query_67de9a`
- `kd_api_scax_mftworkprice_query_7e3537`
- `kd_api_scax_standardhour_add_bymaterial_d48e50`
- `kd_api_scax_standardhour_add_bymaterialgroup_a32bde`
- `kd_api_pca_extsysrecord_createCommon_e75b53`
- `kd_api_pca_extsysrecord_updateCommon_b06103`
- `kd_api_update_0a25ba`
- `kd_api_scax_standardhour_query_274015`
- `kd_api_pca_extsysrecord_create_a67532`
- `kd_api_scax_outsourceprices_add_3f3f2f`
- `kd_api_pca_hoursdetail_update_90aff6`
- `kd_api_pca_hoursdetail_create_be790a`
- `kd_api_pca_projtimecoll_create_14d3b8`
- `kd_api_pca_projtimecoll_update_79edcf`
- `kd_api_scax_outsourceprices_query_d996cc`
- `kd_api_scax_matstdprices_add_67c741`
- `kd_api_scax_matstdprices_query_b7b156`
- `kd_api_pca_costaccount_query_ce1997`
- `kd_api_pca_costaccount_query_detal_0f100b`
- `kd_api_bos_position_getList_2c52ce`
- `kd_api_batchUpdateById_5f228b`
- `kd_api_batchUpdateByNumber_046507`
- `kd_api_bizmodel_fields_1d902d`
- `kd_api_bizmodel_field_members_0923f3`
- `kd_api_dimensions_51187b`
- `kd_api_dimension_id_083e17`
- `kd_api_emr_templates_model_model_e00de9`
- `kd_api_emr_template_id_fac8bb`
- `kd_api_eb_model_query_a3ffb4`
- `kd_api_eb_member_match_8e93dc`
- `kd_api_eb_template_query_f28807`
- `kd_api_eb_template_structure_query_d5e799`
- `kd_api_eb_data_trace_6ec614`
- `kd_api_eb_data_node_trace_57ba27`
- `kd_api_eb_dimension_members_query_73a568`
- `kd_api_eb_shrek_save_ea472f`
- `kd_api_eb_shrek_query_b523cf`
- `kd_api_cm_dochatbi_d711cc`
- `kd_api_cm_report_back_0ce0a4`
- `kd_api_cm_report_compilecomplete_2bd197`
- `kd_api_emr_bizmodel_querydata_321637`
- `kd_api_epic_llmserviceconfig_cefb1a`
- `kd_api_emr_report_querydata_338950`
- `kd_api_cm_member_queryrefproperty_5a7385`
- `kd_api_cm_message_query_modelSNumber_a3eaa4`
- `kd_api_saloutbill_batchupdate_mcp_255766`
- `kd_api_customermaterial_save_b00ec2`
- `kd_api_customermaterial_submit_0aa88d`
- `kd_api_customermaterial_audit_a336de`
- `kd_api_salorder_mcp_batchsave_96d881`
- `kd_api_salorder_mcp_batchsubmit_df679a`
- `kd_api_salorder_mcp_batchaudit_5c0687`
- `kd_api_salorder_mcp_batchupdate_76ed55`

## 使用口径
- 查到工具或接口：只证明有入口。查到已发布且授权：可进入联调。实际写入并独立回读，才算业务验收。
- 盘点仅枚举工具；不执行写入、不创建接口。此详细快照仅内部留存。