"""KingdeeAI project configuration, available only on this computer."""
import argparse
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import secrets
from threading import Lock
from time import monotonic

from project_sync_gui import aliases, connection, discover
from kingdeeai_project_sync import make_plan, prefix_path, publish, refs, snapshot
import push_target_store

HERE = Path(__file__).resolve().parent
PORT = 18746
TOKEN = secrets.token_urlsafe(32)
LOCK = Lock()
STATE = {"projects": {}, "repos": {}, "branches": {}, "plan": None, "connected": None, "profile":"current"}


def payload(values, *keys):
    if not isinstance(values, dict) or set(values) != set(keys):
        raise ValueError("请求字段不匹配，请刷新页面。")
    for k, v in values.items():
        if not isinstance(v, str) or not v.strip() or len(v) > (16000 if k=="files" else 700):
            raise ValueError("请完整填写并核对输入内容。")


def reset_plan():
    item, STATE["plan"] = STATE["plan"], None
    if item is not None:
        item["plan"]["temp"].cleanup()


def validate_target(data):
    p, r, b = (data[k] for k in ("project", "repo", "branch"))
    if (p not in STATE["projects"] or r not in STATE["repos"].get(p, [])
            or b not in STATE["branches"].get((p,r), {})):
        raise ValueError("项目、仓库或分支已失效，请重新读取。")
    return p,r,b



CONFIG_KEYS = ("base_url","app_id","username","account_id","client_secret","gateway_identity")
SECRET_KEYS = {"client_secret","gateway_identity"}



def profile_file(root, name):
    if name=="current":
        return root/"kingdeeai_config.json"
    if not re.fullmatch(r"[a-f0-9]{24}",name):
        raise ValueError("账套选择无效。")
    return root/"account_profiles"/(name+".json")


def profile_index(root):
    p=root/"account_profiles"/"index.json"
    try:
        data=json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data,dict):
        raise ValueError("本机账套列表格式有误。")
    return data


def profile_list(root, selected):
    return [{"id":"current","name":"当前 MCP 配置"}]+[
        {"id":key,"name":value} for key,value in profile_index(root).items()
        if re.fullmatch(r"[a-f0-9]{24}",key) and isinstance(value,str)
    ]


def saved_target():
    from project_sync_gui import MCP_DIR
    try:
        cfg=selected_connection()
    except (OSError,ValueError,KeyError):
        return None
    return push_target_store.read(MCP_DIR,STATE["profile"],cfg)


def require_saved(p,r,b):
    item=saved_target()
    if not item or not item.get("worktree") or (item["project"],item["repo"],item["branch"])!=(p,r,b):
        raise ValueError("请先保存这个项目、仓库、分支及本地 Git 工作目录。")
    push_target_store.validate_checkout(item["worktree"],r,b)
    return item


def selected_connection():
    from project_sync_gui import MCP_DIR
    return push_target_store.environment(MCP_DIR,STATE["profile"])


def account_settings(data=None, new_label=None):
    # Use the MCP's own writer to keep its restricted Windows file permissions.
    import importlib.util
    from project_sync_gui import MCP_DIR
    spec=importlib.util.spec_from_file_location("kingdeeai_account_store",MCP_DIR/"kingdeeai_config.py")
    conf=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conf)
    picked=STATE['profile']
    conf.CONFIG_PATH=profile_file(MCP_DIR,picked)
    try:
        old=json.loads(conf.CONFIG_PATH.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        old={}
    if not isinstance(old,dict):
        raise ValueError("现有配置文件格式无效。")
    if data is not None:
        if not isinstance(data,dict) or set(data)!=set(CONFIG_KEYS):
            raise ValueError("账套配置字段不匹配，请刷新。")
        if any(not isinstance(value,str) or len(value)>8000 for value in data.values()):
            raise ValueError("账套配置值无效。")
        values={k:(data[k].strip() or str(old.get(k,""))) if k in SECRET_KEYS else data[k].strip()
                for k in CONFIG_KEYS}
        from urllib.parse import urlsplit
        u=urlsplit(values["base_url"])
        if u.scheme not in ("http","https") or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError("请填写有效的 HTTP 或 HTTPS 服务地址，不要写入账号、参数或密钥。")
        values["base_url"]=values["base_url"].rstrip("/")
        if any(not value for value in values.values()):
            raise ValueError("请补齐服务地址、应用 ID、代理用户名、数据中心 ID 和两项凭据。")
        if new_label is not None:
            label=new_label.strip()
            items=profile_index(MCP_DIR)
            if label in items.values():
                raise ValueError('这个账套名称已存在，请换一个名称。')
            if len(items)>=30:
                raise ValueError('最多保存 30 套自定义账套。')
            picked=secrets.token_hex(12)
            conf.CONFIG_PATH=profile_file(MCP_DIR,picked)
            conf.CONFIG_PATH.parent.mkdir(exist_ok=True)
            conf.save_config(values)
            items[picked]=label
            index=conf.CONFIG_PATH.parent/'index.json'
            tmp=index.with_suffix('.tmp')
            tmp.write_text(json.dumps(items,ensure_ascii=False),encoding='utf-8')
            os.replace(tmp,index)
            STATE['profile']=picked
        elif any(values[k]!=old.get(k) for k in CONFIG_KEYS):
            conf.save_config(values)
        old=values
        reset_plan()
        STATE.update(projects={},repos={},branches={},connected=None)
    return {"profiles":profile_list(MCP_DIR,picked), "selected":picked, "saved_target":saved_target(),
            "fields":{k:old.get(k,"") for k in CONFIG_KEYS if k not in SECRET_KEYS},
            "configured":{k:bool(old.get(k)) for k in SECRET_KEYS}}


def dispatch(route, data):
    if route == "/api/config":
        payload(data)
        return account_settings()
    if route == "/api/save-config":
        return account_settings(data)
    if route == "/api/add-profile":
        if not isinstance(data,dict) or not isinstance(data.get("label"),str) or not 1<=len(data["label"].strip())<=60:
            raise ValueError("账套名称应为 1–60 字。")
        return account_settings({k:v for k,v in data.items() if k!="label"},data["label"])
    if route == "/api/select-profile":
        from project_sync_gui import MCP_DIR
        payload(data,"id")
        if data["id"] not in {p["id"] for p in profile_list(MCP_DIR,STATE["profile"])}:
            raise ValueError("账套不在本机保存列表中。")
        reset_plan()
        STATE.update(profile=data["id"],projects={},repos={},branches={},connected=None)
        return account_settings()
    if route == "/api/connect":
        payload(data)
        reset_plan()
        STATE.update(projects={}, repos={}, branches={}, connected=None)
        cfg = selected_connection()
        live = discover(config=cfg)
        STATE["projects"] = {p["code"]:p for p in live["projects"]}
        STATE["connected"] = cfg
        return {"account":live.get("account"), "tenant":live.get("tenant"), "projects":live["projects"], "saved_target":saved_target()}
    if route not in {"/api/repos","/api/branches","/api/save-target","/api/preview","/api/push"}:
        raise LookupError
    if not STATE["connected"] or STATE["connected"] != selected_connection():
        reset_plan()
        raise ValueError("账套配置变化或尚未连接，请重新读取关联项目。")
    if route == "/api/repos":
        payload(data,"project")
        p=data["project"]
        if p not in STATE["projects"]:
            raise ValueError("此项目不在当前账套的关联列表。")
        result=discover(p, config=STATE['connected'])
        current={x["code"]:x for x in result["projects"]}
        if p not in current:
            raise ValueError("项目绑定已失效。")
        STATE["projects"][p]=current[p]
        repositories=aliases(result.get("repos",[]))
        STATE["repos"][p]=repositories
        STATE["branches"]={k:v for k,v in STATE["branches"].items() if k[0]!=p}
        reset_plan()
        return {"repos":repositories,"default":current[p]["branch"]}
    if route == "/api/branches":
        payload(data,"project","repo")
        p,r=data["project"],data["repo"]
        if r not in STATE["repos"].get(p,[]):
            raise ValueError("此仓库未绑定到当前项目。")
        found=refs(r)
        STATE["branches"][p,r]=found
        reset_plan()
        return {"branches":sorted(found), "default":STATE["projects"][p]["branch"]}
    if route == "/api/save-target":
        from project_sync_gui import MCP_DIR
        payload(data,"project","repo","branch","worktree")
        p,r,b=validate_target(data)
        if b not in refs(r):
            raise ValueError("远端分支已不存在，请重新读取。")
        reset_plan()
        item=push_target_store.write(MCP_DIR,STATE["profile"],STATE["connected"],p,STATE["projects"][p]["name"],r,b,data["worktree"].strip())
        return {"saved_target":item}
    if route == "/api/preview":
        payload(data,"project","repo","branch","files")
        p,r,b=validate_target(data)
        delivery=require_saved(p,r,b)
        reset_plan()
        folder=Path(delivery["worktree"])
        rel=[Path(x.strip()) for x in data["files"].splitlines() if x.strip()]
        if any(x.is_absolute() or x.drive or x.root or ".." in x.parts for x in rel):
            raise ValueError("只能填写相对于源码目录的文件路径。")
        names=[folder / x for x in rel]
        for path in names:
            push_target_store.validate_source(path.resolve(strict=True).parent, folder)
        plan=make_plan(r,b,None,folder,names)
        key=secrets.token_urlsafe(24)
        if plan["diff"]:
            STATE["plan"]={"id":key,"project":p,"target":(p,r,b), "plan":plan,
                           "folder":folder,"names":names,
                           "until":monotonic()+600}
        else:
            plan["temp"].cleanup()
        return {"preview":key if plan["diff"] else "", "base":plan["base"],"diff":plan["diff"]}
    payload(data,"project","repo","branch","preview")
    delivery=require_saved(*validate_target(data))
    item=STATE["plan"]
    if (not item or not compare_digest(item["id"],data["preview"]) or item["until"]<monotonic()
            or item["target"]!=validate_target(data)):
        raise ValueError("预览已失效，请重新预览。")
    # Refresh actual binding before any push; old client selections cannot override it.
    try:
        if item["target"][1] not in aliases(discover(item["project"], config=STATE["connected"]).get("repos",[])):
            raise ValueError("仓库绑定变化，已取消推送。")
        if item["folder"]!=Path(delivery["worktree"]):
            raise ValueError("保存的本地目录已变化，请重新预览。")
        for path in item["names"]:
            push_target_store.validate_source(path.resolve(strict=True).parent,item["folder"])
        current=snapshot(item["folder"],item["names"])
        if current!=item["plan"]["files"]:
            raise ValueError("源码在预览后变化，已取消推送。")
        return {"commit":publish(item["plan"],item["project"])}
    finally:
        reset_plan()


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, typ):
        self.send_response(status)
        self.send_header("Content-Type",typ)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def json(self,obj,status=200):
        self.send(status,json.dumps(obj,ensure_ascii=False).encode(),"application/json; charset=utf-8")

    def host(self):
        return self.headers.get("Host")=="127.0.0.1:"+str(self.server.server_port)

    def do_GET(self):
        if not self.host():
            self.json({"error":"不接受非本机目标。"},403)
        elif self.path in ("/","/index.html"):
            content=(HERE/"index.html").read_text(encoding="utf-8").replace("__LOCAL_TOKEN__",TOKEN)
            self.send(200,content.encode(),"text/html; charset=utf-8")
        elif self.path=="/panel.js":
            self.send(200,(HERE/"panel.js").read_bytes(),"application/javascript; charset=utf-8")
        else:
            self.json({"error":"页面不存在。"},404)

    def do_POST(self):
        origin="http://127.0.0.1:"+str(self.server.server_port)
        if (not self.host() or self.headers.get("Origin")!=origin
                or not compare_digest(self.headers.get("X-Local-Token","").encode(),TOKEN.encode())
                or self.headers.get("Content-Type","").split(";",1)[0]!="application/json"):
            self.json({"error":"本机页面校验失败，请刷新页面。"},403)
            return
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size not in range(1,24001):
                self.json({"error":"请求大小无效。"},400)
                return
            data=json.loads(self.rfile.read(size))
            if not LOCK.acquire(blocking=False):
                self.json({"error":"上一项操作仍在运行。"},409)
                return
            try:
                out=dispatch(self.path,data)
            finally:
                LOCK.release()
            self.json(out)
        except LookupError:
            self.json({"error":"接口不存在。"},404)
        except ValueError as err:
            msg=str(err)
            self.json({"error":msg if any('\u4e00'<=c<='\u9fff' for c in msg) else "请求或源码格式不正确。"},400)
        except Exception:
            self.json({"error":"操作未完成，请检查本机账套配置、Ego 登录及 Git 网络。"},502)

    def log_message(self,*args):
        pass


def serve(port=PORT):
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        print(f"KingdeeAI MCP HTML: http://127.0.0.1:{server.server_port}/",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            reset_plan()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=PORT)
    serve(parser.parse_args().port)