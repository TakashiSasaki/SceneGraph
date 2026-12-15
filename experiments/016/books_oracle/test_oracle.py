import unittest
from PIL import Image

from design import ANGLES, SHIFTS, coords, conditions, orientation, plan
from recognize import process, settings
from score import aggregate, compare, match, strict, load
from axis import select_by_shape


class Oracle(unittest.TestCase):
    def test_supplied_orientation(self):
        for angle,pts in [(0,[4,4,5,4]),(90,[4,4,3.99,8]),(180,[4,4,1,4]),(270,[4,4,4,1])]:
            self.assertEqual(orientation(pts), angle)
        with self.assertRaises(ValueError):
            orientation([1,1,1,1])

    def test_shift_is_scaled_to_own_box_before_rounding(self):
        box = [20,30,40,20]
        self.assertEqual(coords(box,(100,100),SHIFTS["left25"]),([10,30,50,50],False))
        self.assertEqual(coords(box,(100,100),SHIFTS["down50"]),([20,40,60,60],False))
        self.assertEqual(coords([.1,5.1,8,4],(10,10),SHIFTS["left25"]),([0,5,7,10],True))
        self.assertEqual(coords(box,(100,100),margin=.1),([16,28,64,52],False))

    def test_actual_quarter_turn(self):
        im=Image.new("L",(4,2))
        im.putpixel((0,0),255)
        moved,_,_=process(im,dict(box=[0,0,4,2]),"raw1x",90)
        self.assertEqual(moved.size,(2,4))
        self.assertEqual(moved.getpixel((0,3)),255)
        self.assertEqual(process(im,dict(box=[0,0,4,2]),"center270",270)[0].size,(6,12))

    def test_digits_not_used_by_baseline(self):
        self.assertEqual(settings("center90"),("eng",8,""))
        self.assertEqual(settings("char"),("eng",10,""))
        self.assertEqual(settings("digits"),("eng",10,"0123456789"))
        self.assertEqual(settings("mixed"),("jpn+eng",8,""))

    def test_pooling_cannot_use_true_text(self):
        x=dict(ann_id="id",image="b",angle=90,extra=False)
        candidates={k:dict(angle=a,clipped=False,raw="2" if a==90 else "4",conf=99 if a==0 else 10)
                    for k,a in conditions(x)}
        r=compare(dict(utf8_string="2"),x,candidates)
        self.assertTrue(r["successes"]["oriented"])
        self.assertFalse(r["successes"]["confidence"])
        self.assertTrue(r["successes"]["any_angle"])
        self.assertEqual(compare(dict(utf8_string="4"),x,candidates)["automatic"],r["automatic"])
        for candidate in candidates.values():
            candidate.update(conf=40)
        self.assertEqual(compare(dict(utf8_string="2"),x,candidates)["automatic"],0)

    def test_multiple_directions_share_denominator(self):
        x=dict(ann_id="id",image="b",angle=90,extra=False)
        candidates={k:dict(angle=a,clipped=False,raw="4" if k=="left25" else "2",conf=10)
                    for k,a in conditions(x)}
        r=aggregate([compare(dict(utf8_string="2"),x,candidates)])
        self.assertEqual(r["n"],1)
        self.assertEqual(r["shifted"][25],dict(tries=4,hits=3,all_directions=0,none=0,gained=0,lost=1))

    def test_no_substring_match_and_punctuation_check(self):
        self.assertFalse(match("2",dict(raw="12")))
        self.assertTrue(match("2",dict(raw="2.")))
        self.assertFalse(strict("2",dict(raw="2.")))

    def test_axis_control_uses_dimensions_only(self):
        self.assertEqual(select_by_shape((30,150,40,80),1),90)
        self.assertEqual(select_by_shape((30,150,40,80),2),0)
        self.assertEqual(select_by_shape((0,0,40,80.1),2),90)

    def test_frozen_runs(self):
        results, records=load()
        self.assertEqual(len(results),567)
        for r in records:
            self.assertEqual(len(results[r["ann_id"]]),22 if r["extra"] else 16)

    def test_complete_blinded_geometry(self):
        p=plan()
        self.assertEqual(sum(len(list(conditions(t))) for t in p["positions"]),9216)
        self.assertEqual({r["angle"] for r in p["positions"]},{0,90,270})
        for r in p["positions"]:
            self.assertEqual(set(r),{"ann_id","image","box","angle","extra"})


if __name__=="__main__":
    unittest.main()
