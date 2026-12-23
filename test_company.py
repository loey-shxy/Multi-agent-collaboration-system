import json
import subprocess
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import company
import team
from journal import history


class CompanyTests(unittest.TestCase):
    def test_chart_local_days_and_full_history(self):
        import time
        today=company.date.today()
        def row(age,role,inp,out):
            at=time.mktime((today-company.timedelta(days=age)).timetuple())
            return ("run",role,"demo",at,"完成",inp,out,None)
        with company.database(self.root,True) as db:
            db.executemany("INSERT INTO calls VALUES(NULL,?,?,?,?,?,?,?,?)",
                [row(30,"old",700,200),row(29,"UI",100,1),row(7,"UI",20,2),
                 row(6,"QA",30,3),row(0,"QA",None,None)]+[row(0,"dev",2,1)]*501)
        days=company.board(self.root)["tokenHistory"]
        self.assertEqual(len(days),30)
        self.assertEqual(days[-1]["day"],today.isoformat())
        self.assertEqual(days[-1]["missing"],1)
        self.assertEqual(days[-2]["roles"],[])
        def total(n):
            return sum(r["inputs"]+r["outputs"] for d in days[-n:] for r in d["roles"])
        self.assertEqual(total(7),1536)
        self.assertEqual(total(30),1659)

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.folder=self.root/"runs"/"20261222-120000"
        replacement=patch.object(team,"ROOT",self.root)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.person={"id":3,"name":"程序员","model":""}

    def test_cost_limits(self):
        company.change(self.root,dict(company.DEFAULTS,kind="settings",limit=1,daily=2,inputPrice=10,outputPrice=20))
        ticket=company.reserve(self.root,self.folder,self.person)
        company.finish(self.root,ticket,"完成",b'{"type":"turn.completed","usage":{"input_tokens":100,"output_tokens":50}}')
        with self.assertRaisesRegex(RuntimeError,"单次"):
            company.reserve(self.root,self.folder,self.person)
        company.reserve(self.root,self.folder.parent/"second",self.person)
        with self.assertRaisesRegex(RuntimeError,"当日"):
            company.reserve(self.root,self.folder.parent/"third",self.person)
        self.assertAlmostEqual(company.board(self.root)["totals"]["cost"],0.002)

    def test_usage_groups_retries_by_iteration(self):
        for inp,out in [(12,5),(8,2)]:
            ticket=company.reserve(self.root,self.folder,self.person)
            event=dict(type="turn.completed",usage=dict(input_tokens=inp,output_tokens=out))
            company.finish(self.root,ticket,"完成",json.dumps(event).encode())
        company.reserve(self.root,self.folder,self.person)
        company.reserve(self.root,self.folder.parent/"next",self.person)
        usage={r["run"]:r for r in company.board(self.root)["usage"]}
        self.assertEqual(usage[self.folder.name],dict(run=self.folder.name,role="程序员",
                         calls=3,measured=2,inputs=20,outputs=7))
        self.assertEqual(usage["next"]["measured"],0)
        self.assertIsNone(usage["next"]["inputs"])

    def test_memory_scope(self):
        self.folder.mkdir(parents=True)
        (self.folder/"project-name.txt").write_text("alpha")
        for project,target,body in [("alpha",3,"visible"),("beta",3,"foreign"),("alpha",4,"private"),("",0,"public")]:
            company.change(self.root,dict(kind="message",project=project,target=target,body=body))
        text=company.context(self.root,self.folder,self.person)
        self.assertIn("visible",text)
        self.assertIn("public",text)
        self.assertNotIn("foreign",text)
        self.assertNotIn("private",text)

    def test_web_iteration(self):
        barrier=threading.Barrier(2)
        seen=[]
        def answer(role,instruction,data,folder,person,mode):
            if person["id"] in (4,5):
                barrier.wait(timeout=4)
                return {"summary":"spec"}
            seen.append(data)
            return {"html":"<html>example</html>","summary":"ready"}
        people=team.roster("web",[3,4,5])
        with patch.object(team,"ask",side_effect=answer),patch.object(company,"checks",side_effect=[{"errors":["repair"]},{"errors":[]},{"errors":[]}]):
            team.build("v1",self.folder,"web",people,"alpha")
            team.build("v2",self.folder.parent/"v2","web",people,"alpha")
        self.assertEqual(seen[1]["feedback"],["repair"])
        self.assertIn("example",seen[2]["previous"])
        self.assertEqual(len(seen[0]["spec"]),2)
        with zipfile.ZipFile(self.folder/"release.zip") as z:
            self.assertIn("index.html",z.namelist())
            self.assertNotIn("team.json",z.namelist())
        n=subprocess.check_output(["git","rev-list","--count","HEAD"],cwd=company.repository(self.root,"alpha"))
        self.assertEqual(int(n),2)
        self.assertEqual(history(self.folder)[-1]["kind"],"done")

    def test_full_increment(self):
        people=team.roster("web",[3])
        source="<html>keep everything but one</html>"
        with patch.object(company,"checks",return_value={"errors":[]}):
            with patch.object(team,"ask",return_value={"html":source}):
                team.build("original",self.folder,"web",people,"clock")
            repo=company.repository(self.root,"clock")
            head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo).decode().strip()
            nxt=self.folder.parent/"second"
            with patch.object(team,"ask",return_value={"edits":[dict(old="one",new="two")]}) as ask:
                team.build("fix",nxt,"web",people,"clock",head)
                ask.assert_called_once()
                self.assertEqual(ask.call_args.args[2]["previous"],source)
            profile=json.loads((nxt/"team.json").read_text(encoding="utf8"))
            self.assertFalse(profile["economy"])
            self.assertEqual(profile["baseCommit"],head)
            self.assertEqual((repo/"index.html").read_text(),source.replace("one","two"))
            with self.assertRaisesRegex(RuntimeError,"版本已变化"):
                team.build("stale",self.folder.parent/"stale","web",people,"clock",head)
            company.change(self.root,dict(kind="settings",economy=0))
            with patch.object(team,"ask",return_value={"html":"rewrite"}) as ask:
                with self.assertRaisesRegex(RuntimeError,"未发布"):
                    team.build("fix again",self.folder.parent/"third","web",people,"clock")
                self.assertEqual(ask.call_args.args[2]["requirements"],["original","fix"])
            self.assertEqual((repo/"index.html").read_text(),source.replace("one","two"))

    def test_patch_validation(self):
        for edits in ([],[dict(old="a",new="x")],[dict(old="abcdab123456",new="new")],
                      [dict(old="bc",new="x"),dict(old="cd",new="y")]):
            with self.assertRaises(ValueError):
                team.apply_edits("abcdab123456",edits)

    def test_iteration_mode_is_local(self):
        for default in (0,1):
            company.change(self.root,dict(kind="settings",economy=default))
            folder=self.folder.parent/str(default)
            with patch.object(team,"ask",return_value={"summary":"ok"}):
                team.build("iteration",folder,"plan",team.roster("plan",[3]),"demo",lean=not default)
            profile=json.loads((folder/"team.json").read_text(encoding="utf8"))
            self.assertIs(profile["economy"],not default)
            self.assertEqual(company.board(self.root)["settings"]["economy"],default)

    def test_code_delivery_and_increment(self):
        self.assertEqual(team.project_target("开发 Python 项目","alpha"),"code")
        people=team.roster("code",[3])
        first={"files":{"README.md":"python src/main.py","src/main.py":"print(1)"}}
        with patch.object(team,"ask",return_value=first):
            team.build("python",self.folder,"code",people,"alpha")
        second=self.folder.parent/"second"
        with patch.object(team,"ask",return_value={"files":{"src/main.py":"print(2)"}}) as ask:
            team.build("upgrade",second,"code",people,"alpha",lean=False)
            self.assertEqual(ask.call_args.args[2]["previous"],first["files"])
        with zipfile.ZipFile(second/"release.zip") as z:
            self.assertIn("source/README.md",z.namelist())
            self.assertEqual(z.read("source/src/main.py"),b"print(2)")

    def test_native_delivery(self):
        mode=team.project_target("做个微信小程序","alpha")
        self.assertEqual(mode,"mini")
        f={"app.js":"App({})","app.json":'{"pages":["pages/home"]}',"app.wxss":"page{color:red}",
           "pages/home.js":"Page({data:{title:'demo'}})","pages/home.json":"{}",
           "pages/home.wxml":"<view>{{title}}</view>","pages/home.wxss":".card{color:blue}"}
        with patch.object(team,"ask",return_value={"files":f}):
            team.build("demo",self.folder,mode,team.roster(mode,[3]),"alpha")
        self.assertEqual(team.project_target("优化","alpha"),"mini")
        with zipfile.ZipFile(self.folder/"release.zip") as z:
            self.assertEqual(json.loads(z.read("project.config.json"))["miniprogramRoot"],"miniprogram/")
            self.assertIn("miniprogram/pages/home.wxml",z.namelist())

    def test_documents_and_unsafe_paths_cannot_ship(self):
        for mode in ("mini","code"):
            folder=self.folder.parent/mode
            with patch.object(team,"ask",return_value={"files":{"README.md":"plan","../bad.js":"console.log(1)"}}):
                with self.assertRaisesRegex(RuntimeError,"未交付"):
                    team.build("demo",folder,mode,team.roster(mode,[3]),"alpha")
            self.assertFalse((folder/"release.zip").exists())
        self.assertTrue(team.codeproject.checks({"README.md":"plan"})["errors"])
        self.assertTrue(team.miniapp.checks({"app.js":"App({})"})["errors"])

    def test_fail_closed(self):
        with patch.object(team,"ask",return_value={"html":"bad"}):
            with self.assertRaisesRegex(RuntimeError,"未通过"):
                team.build("test",self.folder,"web",team.roster("web",[3]))
        self.assertFalse((self.folder/"release.zip").exists())
        self.assertEqual(history(self.folder)[-1]["kind"],"error")

    def test_manager_assigns_original_staff(self):
        order=dict(id=5,task="界面",deliverable="组件",acceptance="清晰")
        with patch.object(team,"ask",side_effect=[{"summary":"规划","assignments":[order]},{"summary":"设计"}]) as ask:
            team.build("设计任务",self.folder,"plan",team.roster("plan",[1,5]))
        self.assertEqual(ask.call_args.args[2]["assignment"],order)
        self.assertEqual(json.loads((self.folder/"team.json").read_text(encoding="utf8"))["assignments"],[order])
