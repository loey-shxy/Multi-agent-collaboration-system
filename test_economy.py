import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import company, economy, staffing, team


class EconomyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"runs"/"demo"
        self.folder.mkdir(parents=True)
        self.dev=staffing.defaults()[1]

    def test_profiles(self):
        for r in staffing.defaults():
            prompt=economy.compose(r,"500字内",{"task":"必须保留验收条件"},"","","role")
            self.assertIn("必须保留验收条件",prompt)
            self.assertLess(len(prompt),len(r["prompt"]))
            r["prompt"]="自定义细节不可删改"*100
            self.assertIn(r["prompt"],economy.compose(r,"",{},"","","role"))

    def test_handoff(self):
        source="<!doctype html>"*4000
        details=dict(assignments=["其他派单"],deliverables=["验收要求"],missing_roles=["已处理"])
        data=dict(task="目标",assignment={"task":"当前派单"},previous=source,
                  spec=[dict(name="项目经理",result=details)],feedback=["测试失败"])
        text=economy.encode(economy.compact(data))
        for value in ("验收要求","当前派单","测试失败",source):
            self.assertIn(value,text)
        self.assertNotIn("其他派单",text)
        self.assertNotIn("已处理",text)
        self.assertIn("assignments",details)

    def test_context(self):
        for i in range(4):
            company.change(self.root,dict(kind="doc",body=str(i)*3000))
        for _ in range(2):
            company.change(self.root,dict(kind="message",target=3,body="定向通知"))
        data=company.context(self.root,self.folder,self.dev,True)
        self.assertEqual(data.count("定向通知"),1)
        self.assertLess(len(data),1500)
        json.loads(data)

    def test_toggle_and_meter(self):
        team.save(self.folder/"role.json",{})
        with patch.object(team,"ROOT",self.root),patch("subprocess.run") as run:
            run.return_value.returncode=0
            run.return_value.stdout=b'{"type":"turn.completed","usage":{"input_tokens":123,"output_tokens":45}}'
            for enabled in (1,0):
                company.change(self.root,dict(kind="settings",economy=enabled))
                team.ask("role","要求","需求",self.folder,self.dev,"plan")
                self.assertEqual("--disable" in run.call_args.args[0],bool(enabled))
                self.assertEqual(self.dev["prompt"] in run.call_args.kwargs["input"].decode(),not enabled)
        usage=company.board(self.root)["usage"][0]
        self.assertEqual((usage["calls"],usage["inputs"],usage["outputs"]),(2,246,90))
