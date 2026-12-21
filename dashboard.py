"""RaceTeam 本地控制台。只公开运行记录和构建入口。"""
from datetime import datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import threading
import webbrowser
import sys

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
    return dict(project=project,staff=staffing.load(team.ROOT)["roles"] if not name else [],runs=[p.name for p in paths],id=folder.name if folder else "",
                legacy=legacy,events=events,busy=active,default=team.TASK)


def run(task,folder,mode,people):
    try:
        team.build(task,folder,mode,people)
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
        if (self.path not in ("/build","/roles") or self.headers.get("Host")!=self.server.host or
            self.headers.get("Origin")!="http://"+self.server.host or
            self.headers.get("Content-Type")!="application/json"):
            return self.reply({},403)
        try:
            size=int(self.headers.get("Content-Length",0))
            if not 0<size<=32768:
                raise ValueError("请求过长")
            obj=json.loads(self.rfile.read(size))
            action=obj.get("action")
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
                        result=team.ask("staffing","项目经理兼任产品经理，程序员承担架构、前后端与运维，不为这些职能新增岗位。分析项目，按职责匹配已有岗位，返回 matched 数组，列出适合参与项目的已有岗位原名。返回 roles 数组，最多8个缺失的专业岗位，每项为 name 岗位名称和 duty 工作职责。已覆盖的岗位不要重复添加。无缺口则 roles 为空。",[task,[[r["name"],r["duty"]] for r in current+staffing.suggest(task)]],Path(tmp),manager,"plan")
                    matched=result.get("matched",[])
                    if not isinstance(matched,list) or not isinstance(result["roles"],list):
                        raise ValueError("项目分析结果格式不正确，请重试")
                    extra=[staffing.profile(x["name"],x["duty"]) for x in result["roles"][:8]]
                with LOCK:
                    result=staffing.update(team.ROOT,action,obj,extra)
                    for row in result["roles"]:
                        if row["name"] in matched and row["id"] not in result["selected"]:
                            result["selected"].append(row["id"])
                return self.reply(result)
            mode=obj.get("mode","race")
            people=team.roster(mode,obj.get("selected"),obj.get("stages"))
        except (ValueError,TypeError,KeyError,AttributeError) as exc:
            return self.reply({"error":str(exc) or "输入格式无效"},400)
        except (OSError,subprocess.TimeoutExpired,RuntimeError) as exc:
            return self.reply({"error":"配置或分析失败，请检查模型和连接："+str(exc)[-250:]},502)
        with LOCK:
            if busy():
                return self.reply({"error":"团队正在执行任务"},409)
            folder=RUNS/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            worker=threading.Thread(target=run,args=(task,folder,mode,people))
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



