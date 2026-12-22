"""Persistent local delivery targets. No credentials are stored here."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
from kingdeeai_project_sync import BRANCH, git, repository

TARGETS = "kingdeeai_push_targets.json"


def account_location(root, profile):
    if profile=="current":
        return root/"kingdeeai_config.json"
    if not re.fullmatch(r"[a-f0-9]{24}",profile):
        raise ValueError("账套选择无效。")
    return root/"account_profiles"/(profile+".json")


def environment(root, profile):
    data=json.loads(account_location(root,profile).read_text(encoding="utf-8-sig"))
    u=urlsplit(data["base_url"])
    if u.scheme not in {"http","https"} or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError("账套地址无效。")
    account=str(data.get("account_id") or "").strip()
    if not account:
        raise ValueError("账套数据中心不能为空。")
    return {"url":u.geturl().rstrip("/"),"account":account}



def validate_checkout(folder, remote, branch):
    path=Path(folder)
    if not path.is_absolute() or not path.drive or path.drive.startswith("\\"):
        raise ValueError("请填写本机 Git 工作目录的完整盘符路径。")
    path=path.resolve(strict=True)
    if not path.is_dir():
        raise ValueError("本地工作目录不存在。")
    try:
        top=Path(git(path,"rev-parse","--show-toplevel")).resolve()
        local=git(path,"branch","--show-current")
        fetch=git(path,"remote","get-url","--all","origin").splitlines()
        push=git(path,"remote","get-url","--push","--all","origin").splitlines()
    except ValueError:
        raise ValueError("该目录不是可用的 Git 工作区，或未设置 origin。")
    if path!=top:
        raise ValueError("请选择 Git 仓库的根目录，不要选择 src 等子目录。")
    def normalized(value):
        if value.startswith("http://"):
            value="https://"+value[7:]
        return repository(value)
    try:
        matched=bool(fetch and push) and all(normalized(x)==remote for x in fetch+push)
    except ValueError:
        matched=False
    if not matched:
        raise ValueError("这个目录的 origin 与所选 GitLab 仓库不一致，未保存。")
    if local!=branch:
        raise ValueError("本地当前分支与所选分支不一致，请先在自己的 Git 工作区切到对应分支。")
    return str(path)


def validate_source(root, working):
    root = Path(root).resolve(strict=True)
    work = Path(working).resolve(strict=True)
    if not root.is_relative_to(work):
        raise ValueError("本地源码根目录必须在这个已保存的 Git 工作目录内。")
    if Path(git(root,"rev-parse","--show-toplevel")).resolve()!=work:
        raise ValueError("不允许从工作目录里的另一个 Git 仓库同步源码。")


def state(root):
    try:
        data=json.loads((root/TARGETS).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"version":1,"profiles":{}}
    if not isinstance(data,dict) or data.get("version")!=1 or not isinstance(data.get("profiles"),dict):
        raise ValueError("本机推送目标配置格式无效。")
    return data


def read(root, profile, cfg):
    item=state(root)["profiles"].get(profile)
    if not isinstance(item,dict) or item.get("environment")!=cfg:
        return None
    project, repo, branch=(item.get(k) for k in ("project","repo","branch"))
    if not all(isinstance(v,str) and v for v in (project,repo,branch)) or not BRANCH.fullmatch(branch):
        raise ValueError("本机推送目标不完整。")
    return {"project":project,"name":str(item.get("name","")),"repo":repository(repo),"branch":branch,
            "worktree":str(item.get("worktree","")), "saved_at":str(item.get("saved_at",""))}


def write(root, profile, cfg, project, name, repo, branch, worktree):
    if cfg!=environment(root,profile) or not BRANCH.fullmatch(branch):
        raise ValueError("账套或目标分支变化，请重新连接。")
    data=state(root)
    item={"environment":cfg,"project":project,"name":name,"repo":repository(repo),
          "branch":branch,"worktree":validate_checkout(worktree,repo,branch),
          "saved_at":datetime.now(timezone.utc).isoformat(timespec="seconds")}
    data["profiles"][profile]=item
    fd, temporary=tempfile.mkstemp(prefix=".kingdee-push-target-",suffix=".tmp",dir=root)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.write("\n")
        os.replace(temporary,root/TARGETS)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return read(root,profile,cfg)


if __name__=="__main__":
    from project_sync_gui import MCP_DIR
    p=argparse.ArgumentParser(description="Read a saved delivery target; does not push.")
    p.add_argument("--profile",default="current",help="Profile ID; 'current' means the MCP account.")
    p.add_argument("--list",action="store_true",help="List valid saved targets for configured profiles.")
    args=p.parse_args()
    if args.list:
        result={}
        for key in state(MCP_DIR)["profiles"]:
            try:
                item=read(MCP_DIR,key,environment(MCP_DIR,key))
            except (OSError,ValueError,KeyError):
                continue
            if item:
                result[key]=item
    else:
        result=read(MCP_DIR,args.profile,environment(MCP_DIR,args.profile))
    print(json.dumps(result,ensure_ascii=False,indent=2))
