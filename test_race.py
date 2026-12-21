import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
import json
import team, game
from engine import simulate, verify

track=json.loads(Path(__file__).with_name("track.json").read_text(encoding="utf8"))

class Tests(unittest.TestCase):
    def test_drive(self):
        self.assertEqual(simulate(track)["errors"],[])

    def test_guard(self):
        for change in [dict(waves=[7]*16),dict(points="v/0"),dict(gap="open('file')")]:
            self.assertTrue(verify({**track,**change})["errors"])

    def test_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            answers=[{}, {}, {**track,"waves":[]},{"pass":True}, track,{"pass":True}]
            with patch.multiple(team,ROOT=root,OUT=root/"run"),patch.object(team,"ask",side_effect=answers):
                team.main()
            self.assertEqual(json.loads((root/"track.json").read_text(encoding="utf8")),track)

    def test_window(self):
        root=game.tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        w=game.Window(root)
        for state in ["ready","running","paused","lost","won"]:
            w.r.state=state
            w.r.cars=[[0,.7],[2,.9]]
            w.draw()
            root.update()
            self.assertTrue(w.c.find_withtag("frame"))
