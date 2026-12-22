import json
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch

import dashboard
import team
from journal import exclusive, history, record


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.runs=self.root/"runs"
        self.folder=self.runs/"20261221-120000"
        self.game=json.loads((team.ROOT/"track.json").read_text(encoding="utf8"))
        for p in (patch.object(dashboard,"RUNS",self.runs),patch.object(team,"ROOT",self.root)):
            p.start()
            self.addCleanup(p.stop)

    def test_rework(self):
        answers=[{}, self.game,{"pass":False,"issues":["调整"]},self.game,{"pass":True}]
        with patch.object(team,"ask",side_effect=answers):
            team.build("test",self.folder)
        events=dashboard.snapshot("")["events"]
        self.assertEqual([e["role"] for e in events if e["kind"]=="start"],[1,3,4,3,4])
        self.assertTrue(any(e["kind"]=="retry" for e in events))
        self.assertEqual(events[-1]["kind"],"done")
        self.assertEqual(events[-1]["cycle"],2)

    def test_error(self):
        with patch.object(team,"ask",side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError):
                team.build("test",self.folder)
        self.assertEqual(history(self.folder)[-1]["data"],"offline")
        self.assertFalse((self.root/"track.json").exists())

    def test_legacy(self):
        self.folder.mkdir(parents=True)
        team.save(self.folder/"01项目经理.json",{"tasks":["ok"]})
        self.assertTrue(dashboard.snapshot("")["legacy"])
        self.assertEqual(history(self.folder)[0]["role"],1)

    def test_interruption(self):
        with exclusive(self.runs):
            self.folder.mkdir()
            record(self.folder,"task",data="test")
            self.assertTrue(dashboard.snapshot("")["busy"])
            self.assertEqual(dashboard.snapshot("")["events"][-1]["kind"],"task")
        self.assertEqual(dashboard.snapshot("")["events"][-1]["kind"],"error")

    def test_live(self):
        server=dashboard.ThreadingHTTPServer(("127.0.0.1",0),dashboard.Handler)
        server.host="127.0.0.1:"+str(server.server_port)
        url="http://"+server.host
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        entered,release=threading.Event(),threading.Event()
        replies=iter([{}, self.game, {"pass":True}])
        def ask(*args):
            entered.set()
            release.wait(5)
            return next(replies)
        def post(origin):
            req=urllib.request.Request(url+"/build",b'{"task":"demo","mode":"race"}',{"Content-Type":"application/json","Origin":origin})
            with urllib.request.urlopen(req,timeout=3) as r:
                return r.status
        with patch.object(team,"ask",side_effect=ask):
            with self.assertRaises(urllib.error.HTTPError) as err:
                post("https://example.com")
            self.assertEqual(err.exception.code,403)
            err.exception.close()
            self.assertEqual(post(url),202)
            try:
                self.assertTrue(entered.wait(3))
                with urllib.request.urlopen(url+"/state?",timeout=3) as r:
                    self.assertEqual(json.load(r)["events"][-1]["kind"],"start")
                with self.assertRaises(urllib.error.HTTPError) as err:
                    post(url)
                self.assertEqual(err.exception.code,409)
                err.exception.close()
            finally:
                release.set()
                dashboard.worker.join(5)
        self.assertEqual(dashboard.snapshot("")["events"][-1]["kind"],"done")
