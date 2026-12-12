# GitHub 公开镜像

GitLab 是源。受保护的默认分支收到 push 后，`mirror_public_github` 会检查 `scripts/public_mirror_reviewed_blobs.json` 中明确审核过的文件版本，再把这些文件更新到 GitHub `main`。**不是整仓镜像**，不会删除 GitHub 其他文件，不发布内部配置、项目或测试证据。

- 文件内容变化后，必须重新审核，再更新清单里的 Git blob ID。审核不通过不发布。
- 运行需要可用 GitLab Runner，以及仅有目标 GitHub 仓库 Contents 写权限的 `GITHUB_MIRROR_TOKEN`。令牌只放在受保护、掩码的 CI/CD 变量中，不写进仓库。
- 提交后查流水线，再核对 GitHub 远端提交。没有 Runner 时可以触发，但任务会排队，不能算同步成功；不要回退到旧的全仓复制脚本。
