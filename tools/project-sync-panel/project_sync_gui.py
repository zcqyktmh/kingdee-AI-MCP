"""KingdeeAI MCP local binding and branch sync GUI; no stored secrets."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from urllib.parse import urlsplit
from kingdeeai_project_sync import make_plan, publish, refs, repository, snapshot, prefix_path

HOME=Path(__file__).resolve().parent
MCP_DIR=Path(os.environ.get("KINGDEEAI_MCP_DIR") or (str(HOME.parent) if (HOME.parent/"kingdeeai_config.py").is_file() else r"D:\mcp\MCP服务\KingdeeAI"))


def connection():
    data=json.loads((MCP_DIR/"kingdeeai_config.json").read_text(encoding="utf-8-sig"))
    u=urlsplit(data["base_url"])
    if u.scheme not in {"http","https"} or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError("MCP 服务地址无效。")
    return {"url": u.geturl(), "account": str(data.get("account_id") or "")}


def discover(project=None, config=None):
    ego=shutil.which("ego-browser")
    if not ego:
        raise ValueError("找不到 Ego 浏览器命令。")
    cfg=dict(config) if config else connection()
    cfg["project"]=project
    with tempfile.TemporaryDirectory(prefix="kingdee-binding-") as td:
        path=Path(td)/"read.mjs"
        path.write_text("const CONFIG = "+json.dumps(cfg)+";\n"+(HOME/"read_bound_projects.mjs").read_text(encoding="utf-8"),encoding="utf-8")
        r=subprocess.run([ego,"nodejs","-e",f"await import('{path.as_uri()}')"],capture_output=True,encoding="utf-8",
                         errors="replace",timeout=100)
        lines=[x[len("KDAI_SYNC "):] for x in (r.stdout+"\n"+r.stderr).splitlines() if x.startswith("KDAI_SYNC ")]
        if not lines:
            raise ValueError("Ego 未返回项目数据，请先在 Ego 登录目标环境。")
        data=json.loads(lines[-1])
        if data.get("error"):
            raise ValueError(data["error"])
        return data


def aliases(raw):
    out=[]
    for url in raw:
        if url.startswith("http://"):
            url="https://"+url[7:]
        try:
            out.append(repository(url))
        except ValueError:
            pass
    return sorted(set(out))


class App:
    def __init__(self, root):
        self.root=root
        self.workspace=[]
        self.bound={}
        self.plan=None
        self.busy=False
        root.title("KingdeeAI MCP · 二开源码同步")
        root.geometry("900x740")
        root.minsize(710,640)
        panel=ttk.Frame(root,padding=20)
        panel.pack(fill="both",expand=True)
        panel.columnconfigure(1,weight=1)
        panel.rowconfigure(11,weight=1)
        style=ttk.Style(root)
        style.configure("Hero.TLabel",font=("Microsoft YaHei UI",17,"bold"),foreground="#15395B")
        ttk.Label(panel,text="二开源码同步",style="Hero.TLabel").grid(row=0,column=0,columnspan=3,sticky="w")
        ttk.Label(panel,text="从金蝶协同开发平台读取关联项目，按 GitLab 分支预览并同步。",wraplength=650).grid(row=1,column=0,columnspan=3,sticky="w",pady=(5,14))
        self.env=tk.StringVar(value="读取现有 MCP 环境配置，不显示密钥")
        try:
            self.env.set(connection()["url"])
        except (ValueError,OSError,KeyError):
            self.env.set("未能读取 MCP 配置")
        self.values={k:tk.StringVar() for k in ("project","repo","branch","folder","prefix")}
        self.box={}
        self.status=tk.StringVar(value="未连接 · 先在 Ego 登录，再点击「读取关联项目」。")
        for i,(key,title) in enumerate([("env","金蝶环境"),("project","关联项目"),("repo","绑定仓库"),("branch","目标分支"),
                     ("folder","本地源码目录"),("prefix","仓库内源码目录")],start=2):
            ttk.Label(panel,text=title).grid(row=i,column=0,sticky="w",padx=(0,12),pady=5)
            if key=="env":
                ttk.Label(panel,textvariable=self.env).grid(row=i,column=1,sticky="w")
            elif key in {"project","repo","branch"}:
                w=ttk.Combobox(panel,textvariable=self.values[key],state="readonly")
                w.grid(row=i,column=1,sticky="ew")
                self.box[key]=w
            else:
                w=ttk.Entry(panel,textvariable=self.values[key],state="readonly" if key=="folder" else "normal")
                w.grid(row=i,column=1,sticky="ew")
        self.buttons=[]
        for row,label,action in [(2,"读取关联项目",self.connect),(3,"读取项目仓库",self.repos),(4,"读取远端分支",self.branches),
                                 (6,"选目录",self.folder),(8,"选择 Java / Kotlin 文件",self.sources)]:
            b=ttk.Button(panel,text=label,command=action)
            b.grid(row=row,column=2,padx=(12,0),sticky="ew")
            self.buttons.append(b)
        self.selected=tk.StringVar(value="未选择源码，默认不打包整个目录")
        ttk.Label(panel,textvariable=self.selected).grid(row=8,column=1,sticky="w")
        self.box["project"].bind("<<ComboboxSelected>>",lambda _:self.repos())
        self.box["repo"].bind("<<ComboboxSelected>>",lambda _:self.branches())
        bar=ttk.Frame(panel)
        bar.grid(row=9,column=0,columnspan=3,sticky="ew",pady=(12,6))
        b=ttk.Button(bar,text="生成差异预览",command=self.preview)
        b.pack(side="left")
        self.buttons.append(b)
        self.push=ttk.Button(bar,text="确认并推送",command=self.send,state="disabled")
        self.push.pack(side="left",padx=8)
        ttk.Label(panel,textvariable=self.status,wraplength=815).grid(row=10,column=0,columnspan=3,sticky="w")
        display=ttk.Frame(panel)
        display.grid(row=11,column=0,columnspan=3,sticky="nsew",pady=(8,0))
        self.diff=tk.Text(display,wrap="none",height=12,font=("Consolas",10),state="disabled",background="#F2F6FA")
        scr=ttk.Scrollbar(display,orient="vertical",command=self.diff.yview)
        self.diff.configure(yscrollcommand=scr.set)
        self.diff.pack(side="left",fill="both",expand=True)
        scr.pack(side="right",fill="y")
        for v in self.values.values():
            v.trace_add("write",lambda *_:self.invalidate())

    def render(self,text):
        self.diff.configure(state="normal")
        self.diff.delete("1.0","end")
        self.diff.insert("1.0",text)
        self.diff.configure(state="disabled")

    def invalidate(self):
        old,self.plan=self.plan,None
        self.push.configure(state="disabled")
        if old:
            old["temp"].cleanup()
            self.render("配置已变化，请重新预览。")

    def clear_branch(self):
        self.values["branch"].set("")
        self.box["branch"]["values"]=[]

    def clear_dest(self):
        self.clear_branch()
        self.values["repo"].set("")
        self.box["repo"]["values"]=[]

    def run(self,label,job,done):
        if self.busy:
            return
        self.busy=True
        self.status.set(label)
        for b in self.buttons:
            b.configure(state="disabled")
        self.push.configure(state="disabled")
        for box in self.box.values():
            box.configure(state="disabled")
        def finish(result,error):
            self.busy=False
            for b in self.buttons:
                b.configure(state="normal")
            for box in self.box.values():
                box.configure(state="readonly")
            if error:
                self.status.set(str(error) if isinstance(error,ValueError) else "本次操作未完成，请检查本机配置、Git 或网络。")
            else:
                done(result)
        def worker():
            try:
                result=job()
            except Exception as e:
                self.root.after(0,finish,None,e)
            else:
                self.root.after(0,finish,result,None)
        threading.Thread(target=worker,daemon=True).start()

    def connect(self):
        self.clear_dest()
        self.values["project"].set("")
        self.bound={}
        self.box["project"]["values"]=[]
        def done(data):
            self.bound={f'{p["code"]} · {p["name"]}':p for p in data["projects"]}
            self.box["project"]["values"]=list(self.bound)
            self.status.set(f'已通过 Ego 读取 {len(self.bound)} 个关联项目，请选择一个项目。')

        self.run("正在读取协同开发平台的已关联项目…",discover,done)

    def project(self):
        return self.bound.get(self.values["project"].get())

    def repos(self):
        p=self.project()
        if not p:
            self.status.set("请先选择已关联项目。")
            return
        self.clear_dest()
        def done(data):
            repos=aliases(data["repos"])
            self.box["repo"]["values"]=repos
            if repos:
                self.box["repo"].current(0)
                self.status.set(f'已读取 {len(repos)} 个绑定仓库；平台默认分支：{p["branch"]}。')
                if len(repos)==1:
                    self.branches()
            else:
                self.status.set("未找到可用 HTTPS 仓库，未尝试通过明文 HTTP 同步。")
        self.run("正在读取选定项目的仓库列表…",lambda:discover(p["code"]),done)

    def branches(self):
        p=self.project()
        if not p or not self.values["repo"].get():
            self.status.set("请先选择绑定仓库。")
            return
        remote=repository(self.values["repo"].get())
        self.clear_branch()
        def done(result):
            self.box["branch"]["values"]=sorted(result)
            if p["branch"] in result:
                self.values["branch"].set(p["branch"])
            self.status.set(f"已读取 {len(result)} 个远端分支，请核对目标分支。不自动创建或修改默认分支。")
        self.run("正在用本机 Git 凭据读取远端分支…",lambda:refs(remote),done)

    def folder(self):
        path=filedialog.askdirectory(parent=self.root)
        if path:
            self.values["folder"].set(path)
            self.workspace=[]
            self.selected.set("未选择源码")
            self.invalidate()

    def sources(self):
        base=self.values["folder"].get()
        if not base:
            self.status.set("请先选择本地源码目录。")
            return
        paths=filedialog.askopenfilenames(parent=self.root,initialdir=base,filetypes=[("Java / Kotlin",("*.java","*.kt"))])
        if paths:
            self.invalidate()
            self.workspace=list(paths)
            self.selected.set(f"已选择 {len(paths)} 个源码文件")

    def parameters(self):
        p=self.project()
        if not p:
            raise ValueError("请选择绑定项目。")
        return (repository(self.values["repo"].get()),self.values["branch"].get(),self.values["prefix"].get(),
                self.values["folder"].get(),list(self.workspace),p["code"])

    def guarded_params(self):
        try:
            return self.parameters()
        except (ValueError,KeyError) as e:
            self.status.set(str(e))
            return None

    def preview(self):
        self.invalidate()
        args=self.guarded_params()
        if not args:
            return
        def done(plan):
            if args!=self.guarded_params():
                plan["temp"].cleanup()
                self.status.set("预览期间配置变更，请重新预览。")
                return
            self.plan=plan
            self.status.set("请核对这次差异和目标分支。" if plan["diff"] else "目标分支内容相同，没有需要同步的变更。")
            self.render(f'项目 {args[5]}\n{plan["remote"]}\n{plan["branch"]} @ {plan["base"][:12]}\n\n'+plan["diff"])
            if plan["diff"]:
                self.push.configure(state="normal")
        self.run("正在读取远端分支并生成本地差异；不会写入远端…",lambda:make_plan(*args[:5]),done)

    def send(self):
        plan=self.plan
        args=self.guarded_params()
        if not plan or not args or self.busy:
            return
        if not messagebox.askyesno("确认同步源码",f"确认向以下目标推送刚刚预览的源码？\n\n{args[5]}\n{args[0]}\n分支：{args[1]}\n\n远端分支更新时会拒绝推送。",parent=self.root,default="no"):
            return
        self.plan=None
        def job():
            try:
                files={str(prefix_path(args[2])/n):data for n,data in snapshot(args[3],args[4]).items()}
                if files!=plan["files"]:
                    raise ValueError("源文件在预览后修改，请重新预览，未推送。")
                return publish(plan,args[5])
            finally:
                plan["temp"].cleanup()
        self.run("正在提交并回读远端分支…",job,lambda sha:self.status.set("同步完成，已回读远端提交 "+sha[:12]))


if __name__=="__main__":
    root=tk.Tk()
    app=App(root)
    if "--smoke" in sys.argv:
        root.update_idletasks()
        assert app.push.instate(["disabled"]) and not app.bound
        root.destroy()
        print("GUI smoke passed")
    else:
        root.mainloop()
