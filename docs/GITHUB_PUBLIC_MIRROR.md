# GitHub 公开镜像

GitLab 默认分支每次更新后，`mirror_public_github` job 会将当前仓库的跟踪文件整理为脱敏快照，并推送到 `zcqyktmh/kingdee-AI-MCP` 的 `main` 分支。

## 同步范围

- 同步源仓库当前默认分支的文件树；GitHub 提交历史只记录同步快照，不导入 GitLab 提交历史。
- 只复制 Git 跟踪文件；本机配置、忽略文件和未跟踪文件不会进入快照。
- 快照准备阶段会排除本地凭据文件，并脱敏 URL 中的认证参数、JWT、邮箱、RFC1918 私有 IP，以及 Markdown 文档里的测试组织、测试物料/单据编码和金蝶长整型内码。
- 清理规则是公开发布门槛。新增敏感值类型时，应先扩展 `scripts/prepare_public_snapshot.py`。

## 首次配置

1. 在 GitHub 创建 Fine-grained personal access token，只授权 `zcqyktmh/kingdee-AI-MCP`，并授予 `Contents: Read and write`。
2. 在金蝶 GitLab 项目的 **Settings → CI/CD → Variables** 新增 `GITHUB_MIRROR_TOKEN`，设为 Masked；若默认分支受保护，再设为 Protected。
3. 确认 GitLab 项目有可运行 Docker 镜像的 Runner，并检查 `main` 分支保护规则允许 CI job 推送到 GitHub。
4. 对默认分支提交一次变更，检查 `mirror_public_github` job 成功，并在 GitHub `main` 查看同步提交。

不要将 token 写入 `.gitlab-ci.yml`、仓库文件、命令行日志或聊天。源 API 目录曾出现看起来像访问令牌的 URL 参数；同步脚本会将 URL 凭据值替换为 `[REDACTED]`。建议同时在 Kingdee 网关侧撤销或轮换对应令牌。GitLab 历史不会被推送到公开 GitHub。

## 运行方式

- 自动触发：GitLab 默认分支每次 push / merge 后。
- 并发保护：GitLab `resource_group` 串行化镜像 job。
- 失败处理：未配置 token、Runner 不可用或 GitHub push 被拒绝时，job 会失败并保留错误状态；修复配置后重试 job。
- GitLab 是唯一源；不要直接在 GitHub 修改文件，否则下一次同步会以 GitLab 文件树覆盖。
