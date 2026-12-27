"""Check the paired boxes, one-to-one ties and separation of an unparsed graph from an empty one."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import repeat_tum_direct as repeat
import tum_frame_view as tv


def node(id_, bbox, label):
    return dict(id=id_,bbox=bbox,label=label)


class Align(unittest.TestCase):
    def test_exact_cutoff(self):
        a = node("a",[0,0,1,1],"book")
        b = node("b",[0,0,.5,1],"desk")
        self.assertEqual(tv.match([a],[b]),[(0,0,.5)])
        b["bbox"][2] = .49
        self.assertEqual(tv.match([a],[b]),[])

    def test_one_to_one_matters_before_iou(self):
        wide = node("1",[0,0,1,1],"book")
        left = node("2",[0,0,.5,1],"tag")
        right = node("3",[.5,0,1,1],"cup")
        result = tv.match([wide,left],[wide,right])
        self.assertEqual(result,[(0,1,.5),(1,0,.5)])
        self.assertEqual(len(tv.match([wide,left],[wide])),1)
        self.assertEqual(tv.match([], [wide]),[])

    def test_no_valid_rect(self):
        with self.assertRaises(ValueError):
            tv.check_nodes([node("1",[.9,0,.8,1],"a")])

    def test_same_text_can_come_from_different_pixels(self):
        base = dict(source="a",rgb="A",body="x",pilot=1,status="truncated",dino=4,
                    nodes=0,edges=0,matched=0,named=0)
        items = [base,dict(base,source="b",rgb="B",pilot=0),
                 dict(base,source="c",rgb="C",pilot=0,status="empty",body="other")]
        by = {x["sample"]:x for x in tv.summary("clip",items,"x")}
        self.assertEqual(by["most_repeated"]["rgb"],2)
        self.assertEqual(by["new"]["frames"],2)
        self.assertEqual(by["truncated"]["frames"],2)
        self.assertEqual(by["empty"]["frames"],1)
        self.assertEqual(by["all"]["node_frames"],0)
        self.assertEqual(by["all"]["dino"],12)


class SeparateRun(unittest.TestCase):
    def test_untrusted_trial_labels(self):
        for bad in ("archived/old","../tum-k2-v1","", "test_01","1"):
            with self.assertRaises(ValueError):
                repeat.locations("Q",1,bad)

    def test_single_stage_rerun_is_isolated(self):
        called = []
        trial,_ = repeat.locations("Q",1,"unit-test-only")
        def inspect(args):
            called.append(args.stages)
            self.assertEqual(args.stages,["Q"])
            self.assertEqual(repeat.replay.r.HERE/"runs"/args.run,trial)
            self.assertEqual(repeat.replay.r.sources(args.dataset,args.selection),["just-this-clip"])
        stub = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:True))
        with patch.dict("sys.modules",{"torch":stub,"infer":SimpleNamespace(portable=lambda:None)}), \
                patch.object(repeat,"checked_source",lambda n:["just-this-clip"]), \
                patch.object(repeat.replay.r,"run",inspect):
            repeat.run("Q",1,"unit-test-only")
        self.assertEqual(called,[["Q"]])
        self.assertNotEqual(repeat.replay.r.HERE/"runs",trial.parent)


if __name__=="__main__":
    unittest.main()
