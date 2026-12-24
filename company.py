"""Local workspace, shared context, metering and project releases."""
import contextlib
from datetime import date, timedelta
import hashlib
import json
import math
import sqlite3
import subprocess
import time
import zipfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
DEFAULTS=dict(economy=1,parallel=3,limit=32,inputPrice=0,outputPrice=0,daily=0)
SCHEMA="""
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, kind TEXT, project TEXT, target INTEGER, body TEXT, at REAL);
CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY, body TEXT);
CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY, run TEXT, role TEXT, model TEXT, at REAL, status TEXT, tokensIn INTEGER, tokensOut INTEGER, cost REAL);
"""

@contextlib.contextmanager
def database(root,write=False):
    with contextlib.closing(sqlite3.connect(root/"company.sqlite",timeout=15)) as conn:
        conn.row_factory=sqlite3.Row
        conn.executescript(SCHEMA)
        with conn:
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn

def settings(db):
    row=db.execute("SELECT body FROM config WHERE id=1").fetchone()
    return DEFAULTS|json.loads(row[0]) if row else DEFAULTS.copy()

def token_history(db):
    today=date.today()
    start=today-timedelta(days=29)
    days=[dict(day=(start+timedelta(days=i)).isoformat(),roles=[],missing=0) for i in range(30)]
    rows=db.execute("""SELECT date(at,'unixepoch','localtime') day,role,
                       sum(tokensIn) inputs,sum(tokensOut) outputs,
                       count(*)-count(tokensIn + tokensOut) missing
                       FROM calls WHERE at>=? AND at<? GROUP BY day,role ORDER BY day,role""",
                    (time.mktime(start.timetuple()),time.mktime((today+timedelta(days=1)).timetuple())))
    for row in rows:
        bucket=days[(date.fromisoformat(row["day"])-start).days]
        bucket["missing"]+=row["missing"]
        if row["inputs"] is not None or row["outputs"] is not None:
            bucket["roles"].append(dict(role=row["role"],inputs=row["inputs"] or 0,outputs=row["outputs"] or 0))
    return days

def board(root):
    with database(root) as db:
        return dict(settings=settings(db),tokenHistory=token_history(db),
            notes=[dict(r) for r in db.execute("SELECT * FROM notes ORDER BY id DESC LIMIT 500")],
            calls=[dict(r) for r in db.execute("SELECT * FROM calls ORDER BY id DESC LIMIT 500")],
            usage=[dict(r) for r in db.execute("SELECT run,role,count(*) calls,count(tokensIn + tokensOut) measured,sum(tokensIn) inputs,sum(tokensOut) outputs FROM calls GROUP BY run,role ORDER BY max(id) DESC")],
            totals=dict(db.execute("SELECT count(*) calls, sum(tokensIn) inputs,sum(tokensOut) outputs,sum(cost) cost,count(cost) priced FROM calls").fetchone()),
            today=dict(db.execute("SELECT count(*) calls,sum(cost) cost FROM calls WHERE date(at,'unixepoch','localtime')=date('now','localtime')").fetchone()))

def change(root,obj):
    with database(root,True) as db:
        kind=obj.get("kind")
        if kind=="settings":
            current=settings(db)
            values={k:float(obj.get(k,current[k])) for k in DEFAULTS}
            if values["economy"] not in (0,1):
                raise ValueError("节省模式只能为 0 或 1")
            if not all(math.isfinite(v) and 0<=v<=10000000 for v in values.values()):
                raise ValueError("请填写有效的非负数")
            for k in ("parallel","limit","daily","economy"):
                if not values[k].is_integer():
                    raise ValueError("并发和调用次数应为整数")
                values[k]=int(values[k])
            if not 1<=values["parallel"]<=8:
                raise ValueError("并发数为 1 至 8")
            db.execute("INSERT OR REPLACE INTO config VALUES(1,?)",(json.dumps(values),))
        elif kind=="remove":
            db.execute("DELETE FROM notes WHERE id=? AND kind='doc'",(int(obj["id"]),))
        elif kind in ("doc","message","memory"):
            body=obj["body"].strip()
            project=obj.get("project","").strip()
            target=int(obj.get("target",0))
            if not 0<len(body)<=6000 or len(project)>60 or target<0:
                raise ValueError("请填写 1 到 6000 字，项目名最多 60 字")
            db.execute("INSERT INTO notes VALUES(NULL,?,?,?,?,?)",(kind,project,target,body,time.time()))
        else:
            raise ValueError("未知操作")

def project_name(folder):
    file=folder/"project-name.txt"
    return file.read_text(encoding="utf8") if file.exists() else ""

def context(root,folder,person,lean=False):
    project=project_name(folder)
    with database(root) as db:
        rows=db.execute("""SELECT kind,body,project,target FROM notes WHERE (project='' OR project=?)
        AND (target=0 OR target=?) ORDER BY id DESC LIMIT 16""",(project,person.get("id",0))).fetchall()
        if not lean:
            return json.dumps([dict(kind=r["kind"],body=r["body"]) for r in rows],ensure_ascii=False)[:12000]
        # Direct instructions stay intact. Summaries and shared references have a separate budget.
        seen=set()
        parts=[]
        remaining=1400
        for r in sorted(rows,key=lambda x:(x["kind"]!="message",not x["target"],not x["project"])):
            body=r["body"].strip()
            if not body or body in seen:
                continue
            seen.add(body)
            if r["kind"]!="message" and not r["target"]:
                if remaining<=0:
                    continue
                size=min(remaining,500 if r["kind"]=="memory" else 900)
                if len(body)>size:
                    body=body[:size*2//3]+"…"+body[-max(1,size//3):]
                remaining-=len(body)
            parts.append([r["kind"],body])
        return json.dumps(parts,ensure_ascii=False,separators=(",",":")) if parts else ""

def reserve(root,folder,person):
    run=folder.name if folder.parent==root/"runs" else "配岗分析"
    with database(root,True) as db:
        cfg=settings(db)
        if cfg["daily"] and db.execute("SELECT count(*) FROM calls WHERE date(at,'unixepoch','localtime')=date('now','localtime')").fetchone()[0]>=cfg["daily"]:
            raise RuntimeError("已达到当日调用上限")
        if run!="配岗分析" and cfg["limit"] and db.execute("SELECT count(*) FROM calls WHERE run=?",(run,)).fetchone()[0]>=cfg["limit"]:
            raise RuntimeError("已达到单次任务调用上限")
        row=db.execute("INSERT INTO calls VALUES(NULL,?,?,?,?,?,NULL,NULL,NULL)",
            (run,person["name"],person["model"] or "Codex 默认",time.time(),"执行中"))
        return row.lastrowid,cfg

def finish(root,ticket,status,stdout):
    call_id,cfg=ticket
    inp=out=cost=None
    for line in stdout.splitlines():
        try:
            event=json.loads(line)
            if event.get("type")=="turn.completed":
                usage=event["usage"]
                inp=(inp or 0)+int(usage["input_tokens"])
                out=(out or 0)+int(usage["output_tokens"])
        except (ValueError,AttributeError,KeyError,TypeError):
            continue
    if inp is not None and out is not None and (cfg["inputPrice"] or cfg["outputPrice"]):
        cost=(inp*cfg["inputPrice"]+out*cfg["outputPrice"])/1e6
    with database(root,True) as db:
        db.execute("UPDATE calls SET status=?,tokensIn=?,tokensOut=?,cost=? WHERE id=?",(status,inp,out,cost,call_id))

def checks(html, folder=None):
    if not isinstance(html,str) or len(html)>500000 or '<html' not in html.lower():
        return {"errors":["需要完整单页 HTML 文档"]}
    try:
        command = ["node", str(HERE / "check.cjs")]
        if folder is not None:
            preview = folder / "homepage.jpg"
            preview.unlink(missing_ok=True)
            command.append(str(preview.resolve()))
        proc=subprocess.run(command,input=html.encode(),capture_output=True,timeout=45,cwd=HERE)
        if proc.returncode:
            return {"errors":["浏览器测试失败 "+proc.stderr.decode(errors="replace")[:350]]}
        return json.loads(proc.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
        return {"errors":[str(exc)]}

def repository(root,project):
    return root/"projects"/hashlib.sha256(project.encode()).hexdigest()[:24]

def publish(root,folder,task,mode,summary,source=None):
    project=project_name(folder) or folder.name
    repo=repository(root,project)
    repo.mkdir(parents=True,exist_ok=True)
    def git(*args):
        proc=subprocess.run(["git","-c","user.name=AI Company","-c","user.email=local@localhost","-c","commit.gpgsign=false",*args],
            cwd=repo,capture_output=True,timeout=40)
        if proc.returncode:
            raise RuntimeError(proc.stderr.decode(errors="replace")[:400])
        return proc.stdout.decode().strip()
    if not (repo/".git").exists():
        git("init","-b","main")
    files={"需求.txt":task,"交付说明.md":"# "+project+"\n\n"+summary}
    if mode=="race":
        files.update({n:(HERE/n).read_text(encoding="utf-8-sig") for n in ("engine.py","game.py")})
        files["track.json"]=(folder/"approved.json").read_text(encoding="utf8")
    for n in ("index.html","project.json","tests.json"):
        if (folder/n).exists():
            files[n]=(folder/n).read_text(encoding="utf8")
    for n in ("index.html","engine.py","game.py","track.json","project.json","tests.json"):
        if n not in files:
            (repo/n).unlink(missing_ok=True)
    if source:
        files.update(source)
    for n,body in files.items():
        (repo/n).parent.mkdir(parents=True,exist_ok=True)
        (repo/n).write_text(body,encoding="utf8")
    git("add","--",*files)
    git("add","-u")
    git("commit","--allow-empty","-m","Deliver "+folder.name)
    commit=git("rev-parse","HEAD")
    with zipfile.ZipFile(folder/"release.tmp","w",zipfile.ZIP_DEFLATED) as z:
        for n in files:
            z.write(repo/n,n)
        z.writestr("VERSION.txt",commit)
    (folder/"release.tmp").replace(folder/"release.zip")
    change(root,dict(kind="memory",project=project,body=(task+"\n"+summary)[:5000]))
    return dict(commit=commit,files=list(files),project=project)

