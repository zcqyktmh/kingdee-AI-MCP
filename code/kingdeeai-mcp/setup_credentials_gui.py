"""Edit the local KingdeeAI connection configuration."""
import tkinter as tk
from tkinter import messagebox

from kingdeeai_config import CONFIG_PATH, load_config, save_config

root = tk.Tk()
root.title('KingdeeAI MCP 环境配置')
root.resizable(False, False)
frame = tk.Frame(root, padx=18, pady=16)
frame.pack(fill='both', expand=True)
tk.Label(frame, text='配置保存在 KingdeeAI 目录的 kingdeeai_config.json。\n留空的密钥保留原值；保存后重启 MCP 生效。', justify='left').grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 12))

fields = [('base_url', '服务地址', False), ('app_id', '应用 ID', False),
          ('username', '代理用户名', False), ('account_id', '数据中心 ID', False),
          ('client_secret', 'AccessToken 密钥', True), ('gateway_identity', 'x-acgw-identity', True)]
try:
    current = load_config()
except (OSError, ValueError):
    current = {}
entries = {}
for row, (key, label, secret) in enumerate(fields, 1):
    tk.Label(frame, text=label + '：').grid(row=row, column=0, sticky='e', padx=(0, 8), pady=5)
    entry = tk.Entry(frame, width=54, show='•' if secret else '')
    entry.grid(row=row, column=1, sticky='ew', pady=5)
    if not secret:
        entry.insert(0, current.get(key, ''))
    entries[key] = entry


def save():
    data = {key: entries[key].get().strip() or (current.get(key, '') if secret else '') for key, _, secret in fields}
    try:
        save_config(data)
    except Exception as exc:
        messagebox.showerror('保存失败', str(exc), parent=root)
        return
    messagebox.showinfo('保存完成', f'配置已保存到：\n{CONFIG_PATH}\n重启 MCP 后生效。', parent=root)
    root.destroy()


tk.Button(frame, text='保存配置', command=save, width=18).grid(row=7, column=1, sticky='e', pady=(14, 0))
root.mainloop()
