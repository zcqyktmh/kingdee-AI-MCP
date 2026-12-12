# mcpfy

## KingdeeAI MCP 能力与验收

- [功能与验收边界](code/kingdeeai-mcp/docs/MCP_CAPABILITIES.md)：按 PLM、项目云、供应链、开发与集成区分已实测、待验收和仅目录收录的能力。
- [模块 README](code/kingdeeai-mcp/README.md)：运行方式、常用工具与写入确认要求。

金蝶灵基/苍穹协同开发项目仓库。KingdeeAI MCP 服务作为独立模块放在 `code/kingdeeai-mcp/`，与仓库中的 `datamodel/`、`ks/`、`webapp/` 等目录并存。

## KingdeeAI MCP 环境配置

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


## KingdeeAI MCP 配套 Skill

### 报表过滤与验收状态

- `kingdee_meta_describe_report` 支持传入 `expected_filter_fields`，列出常用过滤区和表单根节点的字段控件候选项；候选项不等于实际可见，必须读取 `Invisible` 并刷新运行页面。
- `kingdee_meta_plan_report_filters` 预览 `ShowFilterFields` 和 `ReportFilterFieldConfig.reportFilterFields`，校验字段键、顺序与类型。它不自动调整控件布局，也不绑定 Java 查询插件的过滤键。提交后分别回读两项属性，最后用测试数据验证实际筛选。
- [LOCAL_ENV] 测试报表已按订单行直接关联销售出库，完成单笔样本与部分筛选验证；间接下推、多源分配、退货及多币种等仍须专项验收，不能据此认定适用于生产。详见 [报表开发与测试规范](code/kingdeeai-mcp/docs/REPORT_DEVELOPMENT.md)。

仓库中的 [`kingdeeai-mcp-metadata`](skills/kingdeeai-mcp-metadata/SKILL.md) 是**与本仓库 KingdeeAI MCP 配合使用**的 Codex skill，不是独立 MCP 服务。它整理了标准应用和单据扩展、字段预览与提交、元数据和界面控件回读等流程；实际操作仍须连接并使用 KingdeeAI MCP，且以目标环境返回的应用、表单和实体标识为准。

在仓库根目录的 PowerShell 中安装到当前用户的 Codex 技能目录：

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex\skills\kingdeeai-mcp-metadata" | Out-Null
Copy-Item -Force "skills\kingdeeai-mcp-metadata\SKILL.md" "$env:USERPROFILE\.codex\skills\kingdeeai-mcp-metadata\SKILL.md"
```

安装后如技能未显示，请重启 Codex 或开启新会话；MCP 连接仍需按上面的环境配置单独完成。Skill 不包含账号、密钥或环境配置，也不代表已经发布元数据或验证业务运行。
## 模块文档

- [KingdeeAI MCP 使用说明](code/kingdeeai-mcp/README.md)
- [MCP 能力清单](code/kingdeeai-mcp/docs/KingdeeAI_MCP能力清单.md)
- [库存制造策略核对及写入限制](code/kingdeeai-mcp/docs/INVENTORY_STRATEGY.md)
- [元数据测试记录](code/kingdeeai-mcp/docs/元数据能力验证记录.md)

## 写操作与安全

- REST 非 GET 接口要求显式传入对应 API 编码作为 `confirm_write`；这只是 MCP 的确认保护，不替代账套权限、接口启用状态或业务校验。
- API 目录是快照。调用前应核对目标环境中 API 是否启用/授权，以及必填字段、组织、期间和关联基础资料。
- 元数据写入使用预览、确认提交和回读验证流程；业务单据的新增、提交和审核是不同操作。
- 单元测试只验证本地逻辑，不代表已连接金蝶或完成在线写入。

## 本地二开

[本地二开操作手册](docs/LOCAL_MCP_DEVELOPMENT.md)说明已有标准工程、空仓库和未克隆时的处理方式。

## GitHub 公开镜像

GitLab 为源，[GitHub 镜像](https://github.com/zcqyktmh/kingdee-AI-MCP)只接收经过公开审查的文件，不是整仓快照。自动同步仅覆盖配置清单内的文件；其余公开更新在审查后单独同步。见[镜像配置说明](docs/GITHUB_PUBLIC_MIRROR.md)。
