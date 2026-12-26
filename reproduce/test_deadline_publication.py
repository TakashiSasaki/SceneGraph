"""Preflight tests for the figure and the CPU reproduction command. No model downloads."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from pathlib import Path

import cut_metrics as cm
import cut_view as view
import repeat_cut as rep


class DeadlinePublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs=list(cm.plan())
        cls.by_name=rep.targets(["all"])
        cls.j=cls.jobs[0]

    def test_model_registry(self):
        def verify(url,target,size,expected,offline):
            self.assertTrue(url.startswith("https://huggingface.co/"))
            self.assertIn("/resolve/",url)
            self.assertEqual(len(expected),64)
            self.assertGreater(size,0)
            self.assertTrue(offline)
        with patch.object(rep,"fetch",verify),patch.object(Path,"iterdir",return_value=iter(())):
            rep.assets(True)
        with patch.object(rep,"PIN","wrong"):
            with self.assertRaises(ValueError):
                rep.metadata()

    def test_selection(self):
        self.assertEqual((len(self.by_name),len(rep.targets(["tum"])),len(rep.targets(["ego"]))),(98,42,56))
        self.assertEqual(len(rep.targets([cm.BOX])),7)
        self.assertIn("prefix-v1",self.by_name)
        for names in (["all","box-v1"],["tum","freiburg1_desk"],["bogus"],["../x"],["trial01"]):
            with self.assertRaises(ValueError):
                rep.targets(names)

    def test_namespace(self):
        self.assertEqual(rep.new_root("trial17").name,"trial17")
        for name in (".","release","trial010/../trial02","box-v1","trial00.","trial0","trial10 /child"):
            with self.assertRaises(ValueError):
                rep.new_root(name)

    def test_paths(self):
        frames=self.j["frames"]
        f=next(iter(self.j["causal"]))
        r=frames[f]
        self.assertEqual(view.photo_path(f,r).stem,r["id"])
        for data in ({"mode":"wrong"},{"dataset":"elsewhere"},{"id":"../fake"}):
            with self.assertRaises(ValueError):
                view.photo_path(f,dict(r,**data))
        with self.assertRaises(ValueError):
            view.photos({f:dict(r,sha256="0"*64)},{f},False,{f:"data:image/png;base64,AAAA"})

    def test_bundle(self):
        data=view.bundle(False,[view.DEMO_CLIP,cm.BOX])
        self.assertEqual((len(data["blocks"]),data["rankings"],len(data["events"])),(8,2240,171))
        self.assertEqual(sum(bool(f["src"])for f in data["frames"].values()),5)
        for block in data["blocks"]:
            self.assertFalse(set(block["left"])&set(block["right"]))
            for q in block["questions"]:
                self.assertEqual(len(q["ranks"]),16)
                for a,b,trans in q["ranks"]:
                    self.assertEqual(a is None,block["quarter"]==4)
                    for side,rejected in ((a,block["right"]),(b,block["left"])):
                        if side and side[0] is not None:
                            fid=data["events"][side[0]][0]
                            self.assertNotIn(fid,rejected)
                            self.assertIn(fid,block["series"])
                            self.assertLessEqual(data["frames"][fid]["t"],block["limit"])
        data["blocks"][0]["questions"][0]["text"]="</script><script>unsafe()"
        self.assertNotIn(b"</script><script>unsafe()",view.render(data))

    def test_conflicting_ledger(self):
        j=deepcopy(self.j)
        j["at_ms"]+=10
        with self.assertRaises(ValueError):
            rep.prepared(j,"causal")


if __name__=="__main__":
    unittest.main()
