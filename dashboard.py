"""RaceTeam 本地控制台。只公开运行记录和构建入口。"""
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import threading
import webbrowser
import sys

import team
from journal import exclusive, history

RUNS=team.ROOT/"runs"
LOCK=threading.Lock()
worker=None


def folders():
    RUNS.mkdir(exist_ok=True)
    return sorted((p for p in RUNS.iterdir() if p.is_dir() and
                   re.fullmatch(r"\d{8}-\d{6}(-\d{6})?",p.name)),reverse=True)


def busy():
    if worker and worker.is_alive():
        return True
    try:
        with exclusive(RUNS):
            return False
    except RuntimeError:
        return True


def snapshot(name):
    paths=folders()
    folder=next((p for p in paths if p.name==name),paths[0] if paths else None)
    events=history(folder) if folder else []
    legacy=bool(folder and not (folder/"events.jsonl").exists())
    active=busy()
    if events and not legacy and events[-1]["kind"] not in ("done","error"):
        if not active or folder!=paths[0]:
            events.append(dict(events[-1],kind="error",data="进程已中断，未记录完成结果"))
    return dict(runs=[p.name for p in paths],id=folder.name if folder else "",
                legacy=legacy,events=events,busy=active,default=team.TASK)


def run(task,folder):
    try:
        team.build(task,folder)
    except Exception as exc:
        print("任务结束",exc,flush=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,obj,status=200):
        html=isinstance(obj,bytes)
        body=obj if html else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",("text/html" if html else "application/json")+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host")!=self.server.host:
            return self.reply({},403)
        if self.path=="/":
            return self.reply((team.ROOT/"dashboard.html").read_bytes())
        if self.path=="/state" or self.path.startswith("/state?"):
            return self.reply(snapshot(self.path.partition("?")[2]))
        self.reply({},404)

    def do_POST(self):
        global worker
        if (self.path!="/build" or self.headers.get("Host")!=self.server.host or
            self.headers.get("Origin")!="http://"+self.server.host or
            self.headers.get("Content-Type")!="application/json"):
            return self.reply({},403)
        try:
            size=int(self.headers.get("Content-Length",0))
            if not 0<size<=8192:
                raise ValueError
            task=json.loads(self.rfile.read(size))["task"].strip()
            if not 1<=len(task)<=1000:
                raise ValueError
        except (ValueError,TypeError,KeyError,AttributeError):
            return self.reply({"error":"请输入 1 到 1000 字的需求"},400)
        with LOCK:
            if busy():
                return self.reply({"error":"团队正在执行任务"},409)
            folder=RUNS/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            worker=threading.Thread(target=run,args=(task,folder))
            worker.start()
        self.reply({"id":folder.name},202)


if __name__=="__main__":
    ThreadingHTTPServer.allow_reuse_address=False
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8765
    url=f"http://127.0.0.1:{port}"
    try:
        server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    except OSError:
        from urllib.request import urlopen
        with urlopen(url+"/state?",timeout=2) as response:
            if json.load(response).get("default")!=team.TASK:
                raise
        webbrowser.open(url)
        sys.exit(0)
    with server:
        server.host=url[7:]
        print("RaceTeam",url,"  按 Ctrl+C 停止服务",flush=True)
        if "--quiet" not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


