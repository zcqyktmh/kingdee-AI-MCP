# KingdeeAI MCP — Kingdee Cloud Star Flagship Edition / Kingdee AI Suite

[中文说明与完整安装步骤](README.md)

KingdeeAI MCP is a Model Context Protocol (MCP) server for **Kingdee Cloud Star Flagship Edition / Kingdee AI Suite** (金蝶云星空旗舰版 / 金蝶 AI 套件). It helps MCP-compatible AI assistants use Kingdee APIs and support ERP development.

## What can it help with?

- Query sales and purchasing data and discover available API specifications.
- Inspect form metadata and help plan fields, layouts and other changes.
- Assist with Java plugins, reports and secondary development.
- Check DCS project and repository association, branch, Gradle module and source paths before local development.

Availability depends on the target environment, API publishing and account permissions. A development readiness check is not a build, deployment or business acceptance test. Other Kingdee products and editions should not be assumed compatible.

## Get started

On Windows 10/11, install Git and Python 3.10 or newer. Obtain an accessible Kingdee test environment and authorized application credentials, then run in PowerShell:

```powershell
git clone https://github.com/zcqyktmh/kingdee-AI-MCP.git
cd kingdee-AI-MCP\code\kingdeeai-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item kingdeeai_config.example.json kingdeeai_config.json
python setup_credentials_gui.py
```

Save the connection settings and follow the [MCP client configuration](README.md#配置-mcp-客户端). Restart the client and try a read-only query in a test environment. A connected MCP service does not by itself prove that the target API is published or authorized.

See the [Chinese documentation](README.md) for configuration, supported workflows, security and verification boundaries. Please report problems through [GitHub Issues](https://github.com/zcqyktmh/kingdee-AI-MCP/issues) without including credentials, environment addresses or sensitive business data.
