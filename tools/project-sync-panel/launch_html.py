"""Launch the local project configuration panel and show startup feedback."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
import time
import urllib.request

ROOT=Path(__file__).resolve().parent
URL="http://127.0.0.1:18746/"
http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
LOG=Path(os.environ.get("LOCALAPPDATA") or Path.home())/"KingdeeAI-MCP"


def ready():
    try:
        with http.open(URL,timeout=2) as r:
            return 'content="20261212.4"' in r.read(40000).decode("utf-8")
    except OSError:
        return False


def start_service():
    if ready():
        return
    LOG.mkdir(exist_ok=True)
    invocation=[sys.executable,"--serve"] if getattr(sys,"frozen",False) else [sys.executable,str(Path(__file__).resolve()),"--serve"]
    with (LOG/"local-web.log").open("ab") as log:
        subprocess.Popen(invocation,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
          creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP,
          env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1"))
    for i in range(32):
        if ready():
            return
        time.sleep(.3)
    raise RuntimeError("本机配置服务未能启动。可重试；若仍失败，请检查本机端口或启动日志。")


def open_default_browser():
    os.startfile(URL)


def gui():
    import tkinter as tk
    from tkinter import ttk
    r=tk.Tk()
    r.title("KingdeeAI MCP 启动器")
    r.geometry("510x235")
    r.resizable(False,False)
    r.attributes("-topmost",True)
    r.after(1500,lambda:r.attributes("-topmost",False))
    f=ttk.Frame(r,padding=20)
    f.pack(fill="both",expand=True)
    ttk.Label(f,text="KingdeeAI MCP 配置页",font=("Microsoft YaHei UI",15,"bold")).pack(anchor="w")
    detail=tk.StringVar(value="正在启动本机配置页，请稍候…")
    ttk.Label(f,textvariable=detail,wraplength=455).pack(anchor="w",pady=(9,7))
    label=ttk.Entry(f)
    label.insert(0,URL)
    label.configure(state="readonly")
    label.pack(fill="x",pady=(0,11))
    bar=ttk.Frame(f)
    bar.pack(anchor="w")
    def copy():
        r.clipboard_clear();r.clipboard_append(URL)
        detail.set("已复制本机地址，可粘贴到浏览器地址栏。")
    def finish(message):
        detail.set(message)
        go.configure(state="normal")
    def run():
        go.configure(state="disabled")
        detail.set("正在用默认浏览器打开配置页…")
        def job():
            try:
                start_service()
                open_default_browser()
                message="已交给 Windows 默认浏览器打开。也可以复制地址到浏览器。"
            except Exception as error:
                message=str(error) if isinstance(error,RuntimeError) else "打开未完成。请稍后重试，或复制地址到浏览器。"
            try:
                r.after(0,finish,message)
            except RuntimeError:
                pass
        Thread(target=job,daemon=True).start()
    go=ttk.Button(bar,text="在默认浏览器打开",command=run)
    go.pack(side="left")
    ttk.Button(bar,text="复制本机地址",command=copy).pack(side="left",padx=8)
    ttk.Button(bar,text="关闭启动器",command=r.destroy).pack(side="left")
    r.after(50,run)
    r.mainloop()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--no-browser",action="store_true")
    p.add_argument("--serve",action="store_true")
    args=p.parse_args()
    if args.serve:
        from local_web import serve
        serve()
    elif args.no_browser:
        start_service()
    else:
        gui()
