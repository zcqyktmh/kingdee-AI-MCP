# 物料库存制造策略核对

- `kingdee_inventory_strategy_audit` 是只读工具：传物料编码数组、期望制造策略编码和可选创建组织 ID，返回匹配、不匹配、缺失及多条歧义。查询分页未结束时直接报错，不把未返回记录当作不存在。
- 使用前先确认目标账套策略编码和业务含义。[LOCAL_ENV] 在 2026-11-20 只读回查中，`MTO20` 为“按订单生产，隔离库存”；该映射不能未经验证用于其他环境。
- 当前版本的官方 `/v2/sbd/bd_materialinventoryinfo/batchUpdate` 文档未列出 `manustrategy_number`。[LOCAL_ENV] 中对测试物料传入该字段后接口返回成功，但回读仍为原策略；因此 MCP 在此路径发现策略字段时阻止请求，避免误报成功。该保护**不是策略写入能力**。
- 正确批量修改需要找到可由 MCP 调用、受平台权限及业务校验约束的保存接口或集成方案，并先以单条测试记录建立前后回读证据，再分批执行；禁止使用未经核验的数据库直改或把 HTTP 成功当作业务成功。
- `kingdee_inventory_info_build_integration_script` 按社区批量数据集成示例生成“目标数据处理脚本”：以 `masterid` 收集批次，查询 `$tar.T_BD_MATERIALINVINFO@sys`，按 `masterid + createorg` 匹配既有 `fid`，更新时保留原 `ctrlstrategy`，最后通过 `$batch_action("bd_materialinventoryinfo", ..., "save")` 批量保存。来源：<https://vip.kingdee.com/article/[REDACTED_ID]>。
- `kingdee_data_integration_execute` 接受平台所需的 `param` JSON 字符串并透传到执行接口；要求 `confirm_write='/cm/integration/execute'`，且目录状态为已发布，否则在发请求前终止。该工具不猜测集成方案参数结构。
- 新工具只生成脚本和字段映射/验证说明，不执行集成，不创建集成方案，也不声称目标端已修改。映射至少包含 `masterid`、`createorg`、`manustrategy`；不同版本的基础资料引用映射值需在方案内确认。帖子示例将未匹配记录标记为 `INSERT`，所以执行前必须先确保输入编码及创建组织都已存在且唯一，避免意外新增记录。
- 社区 AI 套件帖子说明物料库存信息列表存在批量修改功能，作为平台原生列表能力的参考：<https://vip.kingdee.com/article/[REDACTED_ID]>。被链接的知识条目内容在本次检索中不可读，不能据此推断菜单配置细节或假称已新增到测试系统。
- 当前租户 `POST /epic/cm/integration/execute` 目录状态为 `enabled=0`、`published=false`。因此脚本生成后仍需在目标环境配置/发布集成方案与路由；执行工具现在会明确拒绝向未发布路由发请求。发布后先对 1 条测试记录运行，再用只读查询回读；只有逐条读回均为 `MTO20` 才能继续批量运行。
