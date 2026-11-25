"""Single local configuration file for KingdeeAI; contains sensitive credentials."""
import json
import os
import tempfile
from pathlib import Path

import win32api
import win32con
import win32security

CONFIG_PATH = Path(__file__).with_name('kingdeeai_config.json')
REQUIRED = ('base_url', 'app_id', 'client_secret', 'username', 'account_id', 'gateway_identity')


def load_config():
    data = json.loads(CONFIG_PATH.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or any(not isinstance(data.get(k), str) or not data[k].strip() for k in REQUIRED):
        raise ValueError('KingdeeAI 配置缺少必填项，请打开配置窗口检查。')
    if not data['base_url'].startswith(('http://', 'https://')):
        raise ValueError('服务地址必须以 http:// 或 https:// 开头。')
    data['base_url'] = data['base_url'].rstrip('/')
    return data


def save_config(data):
    if not isinstance(data, dict) or any(not isinstance(data.get(k), str) or not data[k].strip() for k in REQUIRED):
        raise ValueError('请填写全部配置项。')
    if not data['base_url'].startswith(('http://', 'https://')):
        raise ValueError('服务地址必须以 http:// 或 https:// 开头。')
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    system_sid = win32security.CreateWellKnownSid(win32security.WinLocalSystemSid, None)
    acl = win32security.ACL()
    acl.AddAccessAllowedAce(win32security.ACL_REVISION, win32con.GENERIC_ALL, sid)
    acl.AddAccessAllowedAce(win32security.ACL_REVISION, win32con.GENERIC_ALL, system_sid)
    fd, temp_name = tempfile.mkstemp(prefix='.kingdeeai-', suffix='.tmp', dir=CONFIG_PATH.parent)
    try:
        os.close(fd)
        descriptor = win32security.SECURITY_DESCRIPTOR()
        descriptor.SetSecurityDescriptorDacl(1, acl, 0)
        win32security.SetFileSecurity(temp_name, win32security.DACL_SECURITY_INFORMATION | win32security.PROTECTED_DACL_SECURITY_INFORMATION, descriptor)
        Path(temp_name).write_text(json.dumps({k: data[k].strip() for k in REQUIRED}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        os.replace(temp_name, CONFIG_PATH)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
