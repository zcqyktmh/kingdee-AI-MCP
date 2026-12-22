@echo off
cd /d "%~dp0"
py -3.13 -m PyInstaller --noconfirm --onefile --windowed --name KingdeeAI-MCP-Config --hidden-import win32api --hidden-import win32con --hidden-import win32security --add-data "index.html;." --add-data "panel.js;." --add-data "read_bound_projects.mjs;." launch_html.py
exit /b %errorlevel%
