from pathlib import Path
import json, tempfile, unittest
from unittest.mock import patch
import staffing, team

class StaffTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"runs"/"task"
        p=patch.object(team,"ROOT",self.root)
        p.start()
        self.addCleanup(p.stop)

    def test_matching(self):
        with self.assertRaises(ValueError):
            staffing.update(self.root,"add",staffing.profile("界面设计师","页面"))
        result=staffing.update(self.root,"staff",{"task":"开发记账 APP，云端同步"})
        self.assertIn(5,result["selected"])
        self.assertNotIn("UI 设计师",result["added"])
        self.assertIn(3,result["selected"])
        self.assertNotIn("后端工程师",result["added"])
        task={"task":"3D 塔防游戏"}
        self.assertEqual(set(staffing.update(self.root,"staff",task)["selected"]),{1,3,4,5})
        self.assertEqual(staffing.update(self.root,"staff",task)["added"],[])

    def test_model(self):
        p=dict(staffing.profile("原画师","构图与色板"),model="demo-model",prompt="标明色值")
        with patch.object(team,"cli",return_value="codex"),patch("subprocess.run") as run:
            run.return_value.returncode=0
            team.save(self.root/"role.json",{})
            team.ask("role","要求","资料",self.root,p,"plan")
            args=run.call_args.args[0]
            self.assertEqual(args[args.index("-m")+1],p["model"])
            text=run.call_args.kwargs["input"].decode()
            for key in ["name","duty","prompt"]:
                self.assertIn(p[key],text)
            self.assertNotIn(team.SPEC,text)

    def test_custom_project(self):
        result=staffing.update(self.root,"add",staffing.profile("原画师","画面风格"))
        artist=result["selected"][0]
        with patch.object(team,"ask",side_effect=[{"summary":"需求"},{"summary":"画面"}]) as ask:
            team.build("画面方案",self.folder,"plan",team.roster("plan",[1,artist]))
            self.assertIn("需求",str(ask.call_args.args[2]))
        staffing.update(self.root,"delete",{"id":artist})
        self.assertIn("原画师",(self.folder/"team.json").read_text(encoding="utf8"))
        self.assertTrue((self.folder/"project.json").exists())
        self.assertFalse((self.root/"track.json").exists())

    def test_restore(self):
        staffing.update(self.root,"delete",{"id":1})
        with self.assertRaises(ValueError):
            team.roster("race")
        staffing.update(self.root,"staff",{"task":"赛车"})
        self.assertNotIn(1,[r["id"] for r in staffing.load(self.root)["roles"]])

    def test_auto_register(self):
        from journal import history
        extra=[{"name":"战斗策划","duty":"规划战斗技能与数值反馈"},
               {"name":"界面设计师","duty":"设计UI"},None,{"name":"空缺"}]
        def work(role,instruction,data,*args):
            if role.startswith("dispatch"):
                return dispatch(data)
            return {"summary":"战斗方案","missing_roles":extra}
        with patch.object(team,"ask",side_effect=work) as ask:
            team.build("塔防游戏",self.folder,"plan",team.roster("plan",[1]))
        events=history(self.folder)
        self.assertEqual([x for e in events if e["kind"]=="staff" for x in e["data"]["added"]],[])
        orders=[e["data"]["id"] for e in events if e["kind"]=="assignment"]
        self.assertIn(5,orders)
        self.assertEqual(len(orders),len(set(orders)))
        started=[e["role"] for e in events if e["kind"]=="start"]
        self.assertCountEqual(started,[1]+orders)
        self.assertEqual(events[-1]["kind"],"done")
        rows=staffing.load(self.root)["roles"]
        self.assertNotIn("原画师",[r["name"] for r in rows])
        self.assertEqual([r["name"] for r in rows].count("战斗策划"),0)
        self.assertEqual(len(rows),len({staffing.key(r["name"]) for r in rows}))
        self.assertTrue(all(len(r["prompt"])>=150 for r in rows))
        self.assertEqual(staffing.discover(self.root,"塔防游戏",extra),[])

    def test_migration(self):
        old=staffing.historical()
        for r in old:
            r.update(prompt="我自定义的专业要求",model="my-model")
        old.append(dict(staffing.profile("界面设计师","管理设计规范"),id=5))
        team.save(self.root/"roles.json",dict(next=6,roles=old))
        rows=staffing.update(self.root,"initialize",{})["roles"]
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[2]["name"],"测试工程师")
        self.assertEqual(rows[2]["model"],"my-model")
        self.assertEqual(rows[2]["prompt"],"我自定义的专业要求")
        self.assertEqual(rows[3]["duty"],"管理设计规范")
        staffing.update(self.root,"delete",{"id":5})
        self.assertEqual(len(staffing.load(self.root)["roles"]),3)

    def test_manual_template(self):
        rows=staffing.update(self.root,"add",dict(name="灯光师",duty="制定光照配置"))["roles"]
        self.assertIn("制定光照配置",rows[-1]["prompt"])
        self.assertEqual(len({r["prompt"] for r in rows}),5)

    def test_mid_project_dispatch(self):
        def work(role,instruction,data,folder,person,mode):
            if role.startswith("review-staff"):
                self.assertEqual(person["id"],1)
                return {"roles":data["requests"]}
            if role.startswith("dispatch"):
                self.assertEqual(person["id"],1)
                self.assertIn("缺少",data["context"]["summary"])
                return dispatch(data)
            if person["id"]==5:
                return {"summary":"缺少配乐","missing_roles":[{"name":"配乐师","duty":"制作曲谱","gap":"无人能处理配器","deliverable":"分轨曲谱"}]}
            if person["name"]=="音频制作师":
                self.assertEqual(data["assignment"]["task"],"安排音频制作师")
                self.assertIn("缺少配乐",str(data["context"]))
                return {"summary":"配乐交付"}
            self.assertIn("配乐交付",str(data))
            return {"summary":"集成完毕"}
        with patch.object(team,"ask",side_effect=work):
            team.build("定制",self.folder,"plan",team.roster("plan",[5,3]))
        snapshot=json.loads((self.folder/"team.json").read_text(encoding="utf8"))
        self.assertEqual([p["name"] for p in snapshot["roles"]],["项目经理","UI 设计师","音频制作师","程序员"])
        self.assertEqual(snapshot["assignments"][0]["acceptance"],"检查成品")

    def test_late_qa(self):
        staffing.update(self.root,"add",staffing.profile("色觉顾问","色觉模拟评估"))
        game=json.loads((Path(__file__).parent/"track.json").read_text(encoding="utf8"))
        def work(role,instruction,data,folder,person,mode):
            if role.startswith("dispatch"):
                return dispatch(data)
            if person["id"]==3:
                if role.endswith("-2"):
                    self.assertIn("缩短间隔",str(data))
                return game
            if person["id"]==4:
                return {"pass":True,"missing_roles":[{"name":"色觉顾问","duty":"色觉模拟评估"}]}
            if person["id"]>4:
                return {"summary":"缩短间隔"}
            return {}
        with patch.object(team,"ask",side_effect=work):
            team.build("测试",self.folder)
        from journal import history
        self.assertEqual([e["role"] for e in history(self.folder) if e["kind"]=="start"],[1,3,4,10,3,4])
        self.assertTrue((self.root/"track.json").exists())

    def test_invalid_dispatch(self):
        with patch.object(team,"ask",side_effect=[{"missing_roles":[{"name":"UI 设计师","duty":"界面"}]}, {}, {}]) as ask:
            with self.assertRaisesRegex(RuntimeError,"有效派单"):
                team.build("动画",self.folder)
        self.assertEqual(ask.call_count,3)
        self.assertFalse((self.root/"track.json").exists())

    def test_merged(self):
        roles=["产品经理","架构师","软件架构师","前端工程师","后端开发工程师","运维工程师","全栈工程师","DevOps"]
        added,matched=staffing.resolve(self.root,requests=[dict(name=n,duty="任务") for n in roles])
        self.assertFalse(added)
        self.assertEqual([r["id"] for r in matched],[1,3])
        result=staffing.update(self.root,"staff",dict(task="上线前端后端网站和云端部署"))
        self.assertEqual([p["name"] for p in result["roles"]],["项目经理","程序员","测试工程师","UI 设计师"])
        self.assertIn("产品管理",result["roles"][0]["prompt"])
        self.assertIn("运维",result["roles"][1]["prompt"])

    def test_project_only_stages(self):
        rows=staffing.defaults()
        for row in rows:
            self.assertNotIn("赛车",row["prompt"])
        game=json.loads((Path(__file__).parent/"track.json").read_text(encoding="utf8"))
        people=team.roster("race",[3,4,5],[5,4,3])
        with patch.object(team,"ask",side_effect=[{"prd":{}},game,{"pass":True}]) as ask:
            team.build("演示",self.folder,"race",people)
        self.assertEqual([c.args[4]["id"] for c in ask.call_args_list],[5,4,3])
        self.assertEqual(team.roster("plan",[5]),[rows[-1]])
        self.assertEqual(staffing.load(self.root)["roles"],rows)
        with self.assertRaises(ValueError):
            team.roster("race",[1,3,4],[3,3,4])

    def test_bundle(self):
        req=[dict(name=n,duty="设计",gap="需要交付专业模型和美术资产，现有团队只做界面",deliverable="可导入引擎的分层素材") for n in ("原画师","场景设计师","3D 建模师","动画师")]
        self.assertEqual(staffing.resolve(self.root,requests=req)[0],["综合美术设计师"])
        self.assertEqual(staffing.resolve(self.root,requests=req)[0],[])
        self.assertIn(10,staffing.update(self.root,"staff",{"task":"需要动画和建模"})["selected"])

    def test_review_rejects(self):
        req=dict(name="音效设计师",duty="制作音效",gap="缺专业音频",deliverable="声音样例")
        with patch.object(team,"ask",side_effect=[{"summary":"使用内置音效","missing_roles":[req]},{"matched":["程序员"],"roles":[]}]) as ask:
            team.build("提示音",self.folder,"plan",team.roster("plan",[3]))
        self.assertEqual(ask.call_args.args[4]["id"],1)
        self.assertEqual(len(staffing.load(self.root)["roles"]),4)

    def test_custom_duties(self):
        staffing.update(self.root,"add",staffing.profile("多媒体负责人","音效制作与配乐、混音"))
        req=[dict(name="音效师",duty="合成音效",gap="需要声音",deliverable="音频")]
        added,roles=staffing.resolve(self.root,requests=req)
        self.assertFalse(added)
        self.assertEqual(roles[0]["name"],"多媒体负责人")

def dispatch(data):
    return {"assignments":[dict(id=r["id"],task="安排"+r["name"],deliverable="成品",acceptance="检查成品") for r in data["recruits"]]}
