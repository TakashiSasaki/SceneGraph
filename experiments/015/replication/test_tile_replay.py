"""Unit checks for paired detector diagnostics. No inference or trial data required."""
import unittest
import tile_replay as t


class TileReplayTests(unittest.TestCase):
    def test_coordinate_rules(self):
        box = [0., 0., 101., 90.]
        self.assertEqual(t.b.corrected(box, 100, 100, "original"), (None, 1.))
        self.assertEqual(t.b.corrected(box, 100, 100, "omit"), (None, 1.))
        self.assertEqual(t.b.corrected(box, 100, 100, "clip1px"), ([0.,0.,1.,.9], 1.))
        self.assertIsNone(t.b.corrected([0,0,101.01,90], 100, 100, "clip1px")[0])
        self.assertIsNone(t.b.corrected([-1,0,-.2,90], 100, 100, "clip1px")[0])

    def test_whole_frame_and_omission(self):
        trace = [
            dict(rank=1, label="cup", source=[1,0], score=.95, bbox=None, xyxy=[0,0,101,90]),
            dict(rank=2, label="table", source=[2,0], score=.90, bbox=[0.,.1,.8,.8], xyxy=[0,10,80,80])]
        for rule, count, state in [("original",0,"invalid"),("omit",1,"ok"),("clip1px",2,"ok")]:
            log = []
            got = t.b.clean({"trace": trace}, "tile0", (100,100), rule, "id", log)
            self.assertEqual((len(got["nodes"]), got["status"]), (count, state))
            self.assertEqual(len(log), 1)
        self.assertIsNone(trace[0]["bbox"])

    def test_reference_validation(self):
        row = dict(image="i", boxes=0, targets=0, both=0, pairs=0, ok=0, strict=0)
        ref = dict(id="i", n=0, endpoints=0, both=False, p=0, state="invalid_coordinate",
                   sensitivity={"0.7":False})
        t.compare(row, ref)
        for diff in [dict(id="other"),dict(n=1),dict(state="ok"),dict(sensitivity={"0.7":True})]:
            with self.assertRaises(ValueError):
                t.compare(row, dict(ref, **diff))

    def test_pair_integrity(self):
        raw = dict(variant="D07-full-tiles", rule="omit", cap=12, image="a", ok=1, boxes=2,
                   pairs=1, targets=2, both=1, eligible=0, emitted=0, absent_boxes=0, strict=1)
        ref = dict(raw, ok=0, both=0)
        s = t.summarize([raw], [ref], "same_original12")
        self.assertEqual((s["recovered"],s["gained"],s["lost"]), (1,1,0))
        with self.assertRaises(ValueError):
            t.summarize([raw], [dict(ref, image="b")], "same_original12")
