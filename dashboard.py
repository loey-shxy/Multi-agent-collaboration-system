"""RaceTeam 本地控制台。只公开运行记录和构建入口。"""
from datetime import datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import threading
import webbrowser
import sys

import company
import team, staffing, tempfile, subprocess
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
    profile=folder/"team.json" if folder else None
    project=json.loads(profile.read_text(encoding="utf8")) if profile and profile.exists() else dict(mode="race",roles=staffing.historical())
    return dict(company=company.board(team.ROOT) if not name else None,project=project,staff=staffing.load(team.ROOT)["roles"] if not name else [],runs=[p.name for p in paths],id=folder.name if folder else "",
                legacy=legacy,events=events,busy=active,default=team.TASK)


def run(task,folder,mode,people,project,base_commit,lean):
    try:
        team.build(task,folder,mode,people,project,base_commit,lean)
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
        if self.path.startswith("/download/"):
            folder=next((p for p in folders() if self.path=="/download/"+p.name),None)
            if folder and (folder/"release.zip").is_file() and history(folder)[-1]["kind"]=="done":
                body=(folder/"release.zip").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type","application/zip")
                self.send_header("Content-Disposition",f'attachment; filename="project-{folder.name}.zip"')
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            return self.reply({},404)
        if self.path=="/":
            return self.reply((team.ROOT/"dashboard.html").read_bytes())
        if self.path=="/state" or self.path.startswith("/state?"):
            return self.reply(snapshot(self.path.partition("?")[2]))
        self.reply({},404)

    def do_POST(self):
        global worker
        if (self.path not in ("/build","/roles","/company") or self.headers.get("Host")!=self.server.host or
            self.headers.get("Origin")!="http://"+self.server.host or
            self.headers.get("Content-Type")!="application/json"):
            return self.reply({},403)
        try:
            size=int(self.headers.get("Content-Length",0))
            if not 0<size<=32768:
                raise ValueError("请求过长")
            obj=json.loads(self.rfile.read(size))
            if self.path=="/company":
                company.change(team.ROOT,obj)
                return self.reply({"ok":True})
            project=obj.get("project","").strip()
            if len(project)>60:
                raise ValueError("项目名最多 60 字")
            action=obj.get("action")
            lean=obj.get("economy")
            if lean is not None and type(lean) is not bool:
                raise ValueError("请选择有效的 Token 模式")
            task=obj.get("task","").strip()
            if (self.path=="/build" or action=="staff") and not 1<=len(task)<=1000:
                raise ValueError("请输入 1 到 1000 字的需求")
            if self.path=="/roles":
                extra=[]
                matched=[]
                if action=="staff" and obj.get("ai") is True:
                    current=staffing.load(team.ROOT)["roles"]
                    manager=next((r for r in current if r["id"]==1),staffing.defaults()[0])
                    with tempfile.TemporaryDirectory() as tmp:
                        result=team.ask("staffing",staffing.POLICY+
                            "返回 matched 数组（已有岗位原名）和 roles 数组（合并后的必要增岗建议，无缺口返回空数组）。",
                            [task,[[r["name"],r["duty"]] for r in current]],Path(tmp),manager,"plan",lean)
                    matched=result.get("matched",[])
                    if not isinstance(matched,list) or not isinstance(result["roles"],list):
                        raise ValueError("项目分析结果格式不正确，请重试")
                    extra=result["roles"][:8]
                with LOCK:
                    result=staffing.update(team.ROOT,action,obj,extra)
                    for row in result["roles"]:
                        if row["name"] in matched and row["id"] not in result["selected"]:
                            result["selected"].append(row["id"])
                return self.reply(result)
            mode=obj.get("mode","project")
            if mode=="project":
                mode=team.project_target(task,project)
            base_commit=obj.get("baseCommit","")
            if base_commit and lean:
                raise ValueError("指定局部优化版本时请选择完整模式")
            if not isinstance(base_commit,str) or (base_commit and (mode!="web" or not project or len(base_commit) not in (40,64) or any(c not in "0123456789abcdef" for c in base_commit))):
                raise ValueError("请选择有效的应用交付版本")
            people=team.roster(mode,obj.get("selected"),obj.get("stages"))
        except (ValueError,TypeError,KeyError,AttributeError) as exc:
            return self.reply({"error":str(exc) or "输入格式无效"},400)
        except (OSError,subprocess.TimeoutExpired,RuntimeError) as exc:
            return self.reply({"error":"配置或分析失败，请检查模型和连接："+str(exc)[-250:]},502)
        with LOCK:
            if busy():
                return self.reply({"error":"团队正在执行任务"},409)
            folder=RUNS/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            worker=threading.Thread(target=run,args=(task,folder,mode,people,project,base_commit,lean))
            worker.start()
        self.reply({"id":folder.name},202)


if __name__=="__main__":
    ThreadingHTTPServer.allow_reuse_address=False
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8766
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
        staffing.update(team.ROOT,"initialize",{})
        server.host=url[7:]
        print("RaceTeam",url,"  按 Ctrl+C 停止服务",flush=True)
        if "--quiet" not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass



