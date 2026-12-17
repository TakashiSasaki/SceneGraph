import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

import score_marks as s
import associate_marks as a
from read_marks import rect, register, restore, append, digest


def node(name, frame, text="", label="box"):
    return dict(uid=frame+"."+name, key=name, kind="item", label=label, rgb=[80]*48,
                parent=None, text=text, bbox=[.1,.2,.4,.6])


def frames(i="a", j="b"):
    return (dict(id=i,clip_id="one",t_ms=0,nodes=[node("1",i,"f3"),node("2",i,"h4")]),
            dict(id=j,clip_id="one",t_ms=60000,nodes=[node("1",j,"h4"),node("2",j,"f3")]))


class ContextTests(unittest.TestCase):
    def test_control_scope(self):
        archives, cells, tasks, ids, _ = register()
        self.assertEqual((len(cells),len(tasks),len(ids)),(32,3282,5427))
        self.assertEqual(len(set(ids.values())),2706)
        self.assertEqual(len({t["id"] for t in tasks}),len(tasks))
        self.assertEqual([len(db["clips"]) for db in archives.values()],[24,24])

    def test_clipping(self):
        self.assertEqual(rect([0,0,1,1]),(0,0,960,640))
        self.assertEqual(rect([.9999,.9999,1,1]),(959,639,960,640))
        self.assertTrue(a.within([.2,.3,.3,.4],[.1,.1,.5,.5]))
        self.assertFalse(a.within([0,0,1,1],[.4,.4,.6,.6]))
        self.assertFalse(a.within([.6,.1,.7,.3],[0,0,.4,.9]))

    def test_text_and_sources(self):
        n = node("a","f")
        word = dict(normalized="(!b2.)",conf=42,bbox=[.15,.24,.19,.32])
        self.assertEqual(a.token(word),"b2")
        for changed in (dict(conf=39),dict(normalized="b 2"),dict(normalized="b")):
            self.assertIsNone(a.token({**word,**changed}))
        x = a.marks(n, ["whole","box"], {"whole":{"words":[word]},"box":{"words":[word]}})
        self.assertEqual(x["selected"],dict(off=None,scene=0,crop=1,both=0))
        self.assertEqual(n["text"],"")

    def test_swapped_boxes(self):
        left,right = frames()
        m = a.across(left,right,"combined")
        self.assertEqual(len(m["conflicts"]),2)
        self.assertEqual(s.top(m["forward"]["a.1"]),"b.2")
        self.assertTrue(m["reverse"]["b.2"]["tentative"])
        totals = s.long_links([m],{"a.1":"x","a.2":"y","b.1":"y","b.2":"x"})
        self.assertEqual(totals["unique_text"]["same"],2)
        with self.assertRaises(ValueError):
            a.across(left,{**right, "t_ms":700},"combined")

    def test_equal_text_not_unique(self):
        left,right = frames()
        for n in left["nodes"]+right["nodes"]:
            n["text"]="p1"
        m = a.across(left,right,"combined")
        self.assertEqual(m["forward"]["a.1"]["ties"],2)
        totals = s.long_links([m],{"a.1":"x","b.1":"y"})
        self.assertEqual(totals["mutual"]["wrong"],1)
        self.assertEqual(totals["forward"]["unknown"],1)
        self.assertEqual(totals["unique_text"]["links"],0)

    def test_parent_changes_with_fixed_name(self):
        left,right = frames()
        for n in left["nodes"]+right["nodes"]:
            n["parent"]=dict(relation="inside",label="bin",text=n["text"],bbox=[0,0,1,1])
            n["text"]=""
        m = a.across(left,right,"parent")
        self.assertEqual(s.top(m["forward"]["a.1"]),"b.2")
        self.assertFalse(m["forward"]["a.1"]["tentative"])
        self.assertEqual(s.top(a.across(left,right,"text")["forward"]["a.1"]),"b.1")

    def test_fail_closed(self):
        with TemporaryDirectory() as folder, patch.object(s.rm,"LOG",Path(folder)/"test.jsonl"), \
             patch.object(s.rm,"OUT",Path(folder)):
            task = dict(id="x",frame="f")
            append(task, "fp", 1, "start")
            self.assertEqual(restore([task],"fp")[0],{"x":1})
            append(task, "fp", 1, "interrupted")
            append(task, "fp", 2, "start")
            append(task, "fp", 2, "ok", result={}, result_hash=digest({}))
            self.assertEqual(restore([task],"fp")[2],{"x":{}})
            with self.assertRaises(ValueError):
                restore([task],"other")
            append(task, "fp", 3, "start")
            with self.assertRaises(ValueError):
                restore([task],"fp")

    def test_missing_is_retained(self):
        scored = s.tally([dict(tags=["all","moved"], window="long",status="neither_matched")])
        self.assertEqual(scored["long","all"]["visible"],1)
        self.assertEqual(scored["long","moved"]["missed"],1)
        self.assertEqual(scored["long","all"]["matched"],0)


if __name__=="__main__":
    unittest.main()
