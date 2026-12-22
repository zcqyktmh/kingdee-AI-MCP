# KingdeeAI MCP 本地二开操作手册

## 1. 装好后先连测试账套

按[仓库安装说明](../README.md)安装 Python 依赖，在 `code/kingdeeai-mcp` 运行 `python setup_credentials_gui.py` 配置账套，并把 `flagship_api_server.py` 注册到 MCP 客户端。重新连接后，先让客户端确认能看到 `get_local_development_workspace`，再用只读工具验证账户连接。`kingdeeai_config.json` 只留本机。

本地要装 Git。首次工程初始化用 IDEA 的[苍穹开发助手](https://developer.kingdee.com/knowledge/[REDACTED_ID])。当前版本通过已登录的 Ego 只读核查 DCS 项目归属，请在 Ego 登录与 MCP 相同的数据中心，并确认有权查看项目仓库。这个浏览器步骤只提供仓库关联证据，不用于业务操作或验收。

## 2. 先判断你手里有什么

| 本地情况 | 怎么做 |
| --- | --- |
| **已有金蝶标准 Gradle 工程** | 打开该仓库根目录，不另建副本。核对本地 `origin` 的拉取/推送地址和分支，再确认现有解决方案的云标识、模块与应用。直接进入下一步。 |
| **有 Git 仓库，但只有初始化文件或空目录** | 保留 `cosmic.json` 和原仓库内容。用 IDEA 苍穹开发助手初始化此 DCS 工程，选定云和应用，生成 `settings.gradle`、模块 `build.gradle` 和标准 Java 目录，并同步匹配版本的开发资源。不要仅建几个同名目录当作工程。 |
| **本地还没有仓库目录** | 从当前账套关联的 DCS 项目中复制 GitLab 仓库地址，克隆到指定的新目录并选项目要求的分支。克隆后，有标准工程就导入；只有初始化文件就按上一行处理。不要对已有非 Git 目录随意 `git init`。 |

## 3. 助手每次开发前自动跑 MCP 开工检查

你只需要描述要开发的功能，不用另发检查指令或手动调用工具。助手会先从当前工作区和已确认的项目上下文获取项目、仓库、分支和本地目录，再主动调用 MCP 核对。如果目标缺失或有多个候选，助手只会请你确认缺失的项目、分支或解决方案等信息，确认后由助手继续检查。工具会回读实际项目关联，列出识别到的模块和应用。缺 `KINGDEE_LAYOUT.md` 时，在已经验证的仓库根目录补上；已有规则只校验，不覆盖。该文件通过不代表工程已初始化。

确认解决方案后，由助手自动调用 `get_local_development_workspace`，带上 `project`、`repository_url`、`branch`、`worktree`、`solution`（实际云目录编码）、`module`（工具返回的 Gradle 模块 ID）、`source_file`（相对于 Java 包根，如 `<应用标识>/plugin/report/Example.java`）以及 `confirm_solution: true`。

每次二开都重新检查，不沿用上一次的通过结果。只有 `ready_for_local_development: true` 才在返回的 `source_path` 里写源码，并使用返回的 `java_package`。如果地址、分支、应用或目录规则不一致，先纠正，不换目录硬写。Git 推送预检不等于已获准向保护分支正式推送。

## 4. 完成后怎么交付

- 先看 `git status` 和差异，只提交确认的源文件、工程配置和必要文档。凭据、SDK、缓存、JAR 和测试环境数据不进提交。
- 需要上云时，元数据按金蝶流程与源码一同纳入 DCS 在线构建；先部署沙箱验证，再决定是否推生产。开工检查、Java 编译、DCS 构建和业务验收不要混为一谈。
