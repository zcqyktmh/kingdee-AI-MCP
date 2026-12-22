# 金蝶云星空旗舰版 / 金蝶 AI 套件 MCP（KingdeeAI MCP）

[English introduction](README.en.md)

KingdeeAI MCP 是面向 **金蝶云星空旗舰版 / 金蝶 AI 套件** 的 MCP 服务，让支持 MCP 的 AI 助手通过金蝶开放接口查询业务数据、查找 API，以及辅助功能开发、Java 插件二开、灵基表单和报表开发。它使用目标环境的应用身份和权限，能否调用具体接口取决于版本、授权和接口发布状态。

本仓库同时包含灵基/苍穹协同开发工程；MCP 程序位于 `code/kingdeeai-mcp/`。这里的星空旗舰版 / AI 套件指本项目对接的产品环境，不应直接视为其他金蝶产品或其他部署环境均可兼容。

KingdeeAI MCP is a Model Context Protocol server for **Kingdee Cloud Star Flagship Edition / Kingdee AI Suite**. It helps MCP clients query ERP data, discover APIs, and assist with Java plugin, report and metadata development.

产品名称说明：金蝶官方公告中将“金蝶 AI 星空（原金蝶云·星空旗舰版）”升级为“金蝶 AI 套件”，详见[金蝶官方公告](https://www.kingdee.com/notice/62051)。名称相近的金蝶产品有不同版本和接口，实际兼容性仍需在目标环境核对。

**适合谁**：使用金蝶云星空旗舰版 / AI 套件的实施顾问、业务人员和二次开发人员，以及希望将金蝶能力接入 MCP 客户端的开发者。

**能做什么**：用自然语言辅助查询销售、采购等业务数据；检索开放 API 和表单字段；辅助 Java 插件、报表及元数据开发；开发前检查 DCS 项目、仓库和工程路径。具体能力取决于目标环境、账号权限及客户端实际加载的工具。

## 快速开始

准备 Windows 10/11、Python 3.10 或更高版本、Git，以及可访问且已授权的金蝶测试环境。在 PowerShell 中执行：

```powershell
git clone https://github.com/zcqyktmh/kingdee-AI-MCP.git
cd kingdee-AI-MCP\code\kingdeeai-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item kingdeeai_config.example.json kingdeeai_config.json
python setup_credentials_gui.py
```

在配置窗口填写目标环境和已授权的应用信息，保存后按[配置 MCP 客户端](#配置-mcp-客户端)注册服务并重启客户端。先在测试环境尝试一条只读请求，例如：

> 帮我查询最近一个月已审核的销售订单，先确认日期范围和组织。

MCP 显示已连接只说明客户端连接了服务；业务查询还需要目标接口可访问、已发布且账号有权限。配置失败时检查环境地址、应用授权和客户端日志，修改配置后重启服务。更多操作与安全说明见[安装与连接](#安装与连接)。

## 可以这样使用

- **业务查询**：“查询某个日期范围的销售订单，列出单号、客户和金额。”
- **接口和字段**：“查找物料查询接口，并说明需要哪些参数。”“查一下销售订单表单有哪些字段。”
- **功能开发**：“给销售订单增加明细校验按钮，先检查 DCS 项目、仓库和工程目录，再分析实现方案。”
- **报表开发**：“开发一个按客户汇总销售订单的报表，先确认筛选条件和取数口径。”

开发前检查依赖目标项目、仓库和权限等条件；源码完成、构建、部署和业务验收需分别核实。遇到问题或有功能建议，可通过 [GitHub Issues](https://github.com/zcqyktmh/kingdee-AI-MCP/issues) 反馈，并隐去账套地址、密钥和业务敏感数据。

## 我想做什么？

| 需求 / 搜索关键词 | 从哪里开始 | 说明 |
| --- | --- | --- |
| 安装、配置、连接 AI 助手 | [安装与连接](#安装与连接) | 配好账套后先做只读查询 |
| 查销售订单、采购订单、销售汇总 | [业务查询与 API](#业务查询与-api) | 可按单号、日期等条件查询，实际字段以工具参数为准 |
| 找客户、物料、库存、单据接口 | [业务查询与 API](#业务查询与-api) | 先查目录、看参数，再调用；目录存在不代表租户可用 |
| 新增单据、提交审核、单据下推 | [写入与验收](#写入与验收) | 各操作分别执行并回读，按工具要求确认 |
| DCS 仓库规范、项目绑定、工程目录检查 | [DCS 仓库与工程规范校验](#dcs-仓库与工程规范校验) | 开发前检查仓库归属、分支、模块和源码路径 |
| 功能开发、Java 插件、二次开发 | [功能开发与二次开发](#功能开发与二次开发) | 从开发前检查到插件注册、构建和验收 |
| 添加字段、改表单、布局、规则或按钮 | [表单与元数据开发](#表单与元数据开发) | 先查询和预览，再提交、回读 |
| 报表、筛选条件、报表插件 | [报表开发说明](code/kingdeeai-mcp/docs/REPORT_DEVELOPMENT.md) | 页面配置和数据插件需分别验证 |
| 库存制造策略、数据集成 | [库存策略说明](code/kingdeeai-mcp/docs/INVENTORY_STRATEGY.md) | 包含只读核对和集成执行限制 |
| PLM、项目云、能力与实测范围 | [功能与验收边界](code/kingdeeai-mcp/docs/MCP_CAPABILITIES.md) | 按业务领域区分已验证与待验证 |
| 查看开发知识、工具细节与历史验证 | [文档索引](#文档索引) | 区分当前功能与历史测试结果 |

## 业务查询与 API

可以直接对 AI 助手说：“查询某日期范围的销售订单”“按客户汇总销售额”“帮我找物料查询接口”。助手需要根据实际业务条件选择工具：

| 工具 | 用途 | 操作性质 |
| --- | --- | --- |
| `query_standard_sales_orders` | 查询销售订单 | 只读 |
| `query_standard_purchase_orders` / `query_standard_purchase_order_details` | 查询采购订单列表 / 详情 | 只读 |
| `sales_summary` | 按客户、物料、日期等汇总订单与出库 | 只读；统计口径见工具说明 |
| `search_official_standard_apis` → `get_official_standard_api_spec` | 按关键词查官方 API，再查看参数 | 只读 |
| `call_official_standard_api` | 按官方目录调用接口 | 查询或写入，取决于具体 API |
| `list_existing_apis` | 搜索已导入的 REST API 和参数 | 只读 |
| `list_convert_rule_ids` / `push_bill` | 查转换规则 / 下推单据并保存 | 前者只读；后者写入 |

不同客户端显示的工具可能不同，重连后以实际工具列表为准。接口目录是快照；工具可见不等于账套已授权、接口已发布或业务流程已验收。

## 功能开发与二次开发

可以直接描述业务需求，例如：“销售订单增加一个按钮，点击后校验明细”“开发一个报表，按客户汇总销售订单”。AI 助手可以结合 MCP 查询目标表单和字段、检索开发知识，辅助编写 Java 插件或脚本，并对支持的元数据变更生成预览。

| 开发任务 | 从哪里开始 | 需要确认的结果 |
| --- | --- | --- |
| Java 插件、单据按钮、业务校验、事件处理 | [本地二开操作手册](docs/LOCAL_MCP_DEVELOPMENT.md) | 修改源码前调用 `get_local_development_workspace` 检查账套、DCS 仓库、分支、解决方案和源码路径；检查通过后才开发 |
| 添加字段、布局、规则、操作及插件注册 | [表单与元数据开发](#表单与元数据开发) | 预览、提交后回读元数据；插件还需部署和运行验证 |
| KingScript 开发与开发资料 | `kingdee_ai_suite_dev_knowledge`、[开发知识](code/kingdeeai-mcp/docs/AI_SUITE_DEVELOPMENT_KNOWLEDGE.md) | 脚本与编译、执行能力以当前实际工具及目标环境为准 |
| 报表、查询条件和取数插件 | [报表开发说明](code/kingdeeai-mcp/docs/REPORT_DEVELOPMENT.md) | 页面配置、插件部署和实际查询分别验证 |

本地源码、元数据、DCS 在线构建、沙箱部署和业务验收是不同环节；工具、权限或接口未覆盖的环节需要明确记录，不能把源码完成当作已上线。

## DCS 仓库与工程规范校验

开发金蝶云星空旗舰版 / AI 套件功能时，助手应在每次修改本地 Java 源码前主动调用 `get_local_development_workspace`，检查：

1. **项目与仓库归属**：核对当前 MCP 数据中心关联的 DCS 项目，比较本地 Git 仓库的 `origin` 拉取和推送地址。当前通过已登录同一数据中心的 Ego 获取只读项目关联证据。
2. **分支和权限**：核对本地 Git 根目录、当前分支、本地写权限，并进行远端分支读取和推送预检。
3. **标准工程结构**：识别金蝶标准 Gradle 工程、解决方案对应的云目录、模块和应用，检查目标源码路径及 Java 包名。
4. **仓库目录规则**：仓库归属确认后，缺少 `KINGDEE_LAYOUT.md` 时按模板规则生成；已有文件只校验、不覆盖。规则不一致时暂停开发并处理差异。

只有检查返回 `ready_for_local_development=true`，才在返回的源码位置开展本地开发。检查覆盖的是项目归属、工程布局和目标路径等开工条件，不代表完整代码规范审查，也不代表编译、DCS 在线构建、部署或业务验收已通过。推送预检不等于受保护分支上的实际推送已经成功。具体条件和操作见[本地二开操作手册](docs/LOCAL_MCP_DEVELOPMENT.md)。

## 表单与元数据开发

可以对助手说：“查这个表单有哪些字段”“预览新增一个文本字段”“检查报表筛选配置”。常用路径是：

1. 用 `kingdee_meta_query_apps`、`kingdee_meta_query_forms`、`kingdee_meta_get_form_schema` 定位应用、表单和字段。
2. 标准表单先用 `kingdee_meta_prepare_form_extension` 检查扩展就绪情况；该工具只检查，不会自动创建扩展。
3. 使用相应 `kingdee_meta_plan_*` 工具生成字段、布局、规则、插件等变更预览。
4. 核对预览后通过 `kingdee_meta_commit_write` 提交，并重新读取结果。报表数据插件、页面运行和实际业务效果需要单独验证。

## 安装与连接

### 运行要求

- Windows 10/11（配置窗口和 Windows 凭据相关能力需要 Windows）
- Python 3.10 或更高版本
- 可访问的金蝶环境地址，以及已开通的 API 应用/账套权限

### 安装依赖

在仓库根目录打开 PowerShell：

```powershell
cd code/kingdeeai-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 配置连接信息

1. 复制配置模板：

   ```powershell
   Copy-Item kingdeeai_config.example.json kingdeeai_config.json
   ```

2. 启动配置窗口：

   ```powershell
   python setup_credentials_gui.py
   ```

3. 按金蝶环境提供的信息填写：

   | 配置项 | 含义 |
   |---|---|
   | `base_url` | 金蝶环境服务地址，例如 `https://<your-host>`；不要在末尾附加接口路径 |
   | `app_id` | 已授权的 API 应用 ID |
   | `client_secret` | API 应用密钥（敏感信息） |
   | `username` | 代理用户名 |
   | `account_id` | 数据中心/账套 ID |
   | `gateway_identity` | 网关身份标识 `x-acgw-identity` |

   保存后，配置会写入 `code/kingdeeai-mcp/kingdeeai_config.json`。该文件已被 `.gitignore` 排除，不得提交到 Git、截图或日志中。示例文件中的尖括号值只是占位符，不能直接用于连接。

4. 如要修改环境或账号，在相同目录重新运行 `python setup_credentials_gui.py`；密钥输入框留空时保留当前本地密钥。保存后重启 MCP 客户端/服务使配置生效。

### 配置 MCP 客户端

主服务使用 stdio transport。将以下配置加入 MCP 客户端的服务器列表，并把 `<REPO_ROOT>` 替换为本机仓库绝对路径（JSON 中反斜杠需写成 `\\`；也可使用正斜杠路径）：

```json
{
  "mcpServers": {
    "kingdeeai": {
      "command": "<REPO_ROOT>\\code\\kingdeeai-mcp\\.venv\\Scripts\\python.exe",
      "args": ["<REPO_ROOT>\\code\\kingdeeai-mcp\\flagship_api_server.py"]
    }
  }
}
```

配置并保存后重启 MCP 客户端。确认客户端显示 `kingdeeai` 已连接，再调用只读查询工具检查连接；在测试环境完成必要验证前，不要直接对生产单据执行写操作。


## 写入与验收

- 标准 API 的写入通常要求 `confirm_write` 与接口编码一致；单据下推和元数据工具等使用各自的确认值，按工具返回和参数说明填写。
- 新增、提交、审核是独立步骤。写入后按编码或 ID 查询，核对字段与单据状态；结果不明确时先回查，避免重复创建。
- 已有测试记录只说明特定时间和环境的结果；本地单元测试、目录存在和页面配置成功都不等同于目标账套的端到端验收。

## 配套 Skill

仓库中的 [`kingdeeai-mcp-metadata`](skills/kingdeeai-mcp-metadata/SKILL.md) 是**与本仓库 KingdeeAI MCP 配合使用**的 Codex skill，不是独立 MCP 服务。它整理了标准应用和单据扩展、字段预览与提交、元数据和界面控件回读等流程；实际操作仍须连接并使用 KingdeeAI MCP，且以目标环境返回的应用、表单和实体标识为准。

在仓库根目录的 PowerShell 中安装到当前用户的 Codex 技能目录：

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex\skills\kingdeeai-mcp-metadata" | Out-Null
Copy-Item -Force "skills\kingdeeai-mcp-metadata\SKILL.md" "$env:USERPROFILE\.codex\skills\kingdeeai-mcp-metadata\SKILL.md"
```

安装后如技能未显示，请重启 Codex 或开启新会话；MCP 连接仍需按上面的环境配置单独完成。Skill 不包含账号、密钥或环境配置，也不代表已经发布元数据或验证业务运行。
## 文档索引

| 文档 | 适合查什么 |
| --- | --- |
| [MCP 模块使用说明](code/kingdeeai-mcp/README.md) | 服务入口、运行、写入和维护 |
| [功能与验收边界](code/kingdeeai-mcp/docs/MCP_CAPABILITIES.md) | PLM、项目云、供应链及开发能力的验证范围 |
| [MCP 能力清单](code/kingdeeai-mcp/docs/KingdeeAI_MCP能力清单.md) | 工具、业务接口及历史验证记录；其中盘点数量和状态有日期限制 |
| [报表开发与测试规范](code/kingdeeai-mcp/docs/REPORT_DEVELOPMENT.md) | 报表字段、过滤、插件及验证边界 |
| [库存制造策略](code/kingdeeai-mcp/docs/INVENTORY_STRATEGY.md) | 库存策略核对和集成执行条件 |
| [元数据能力验证记录](code/kingdeeai-mcp/docs/元数据能力验证记录.md) | 历史测试过程和回读结果 |
| [本地二开操作手册](docs/LOCAL_MCP_DEVELOPMENT.md) | Java 插件开发前检查、工程路径和交付流程 |
| [AI 套件开发知识](code/kingdeeai-mcp/docs/AI_SUITE_DEVELOPMENT_KNOWLEDGE.md) | 灵基开发知识和资料来源 |

## GitHub 公开仓库

此仓库内容经过脱敏后直接同步到 [GitHub](https://github.com/zcqyktmh/kingdee-AI-MCP)，GitLab 不再自动镜像。同步前应复核凭据、环境地址和测试数据；公开版本不包含本机连接凭据。


## 本地二开操作手册

见 [KingdeeAI MCP 本地二开操作手册](docs/LOCAL_MCP_DEVELOPMENT.md)：已有工程、空仓库和未克隆的处理方式，以及仓库、解决方案、模块和源码路径核对。不需要配置页、EXE 或持久项目绑定。

### DCS 开发交付指引（只读）

使用现有的 kingdee_ai_suite_dev_knowledge 按问题定位 DCS 项目、Gradle、元数据、构建、扫描和天梯阶段。结果含检查项、下一步和金蝶资料，verified_live=false 表明没有查询你的环境；不需要额外配置页或启动器，不会自动运行发布步骤。执行与验收优先使用实测可用的 MCP 能力；未覆盖就列为缺口，不用网页、模拟或指引冒充结果。
