import unittest
from collections import Counter
from boundary import corrected, clean, rescore, calculate


class Boundary(unittest.TestCase):
    def test_tiny(self):
        for p in ("original","omit","clip1px"):
            self.assertEqual(corrected([0,-.05,1000,1000],1000,1000,p)[0],[0,0,1,1])

    def test_full_pixel(self):
        for p in ("original","omit"):
            self.assertIsNone(corrected([-1,0,100,100],100,100,p)[0])
        self.assertEqual(corrected([-1,0,100,100],100,100,"clip1px")[0],[0,0,1,1])
        self.assertIsNone(corrected([-1.1,0,100,100],100,100,"clip1px")[0])

    def test_degenerate(self):
        self.assertIsNone(corrected([-.2,0,-.1,100],100,100,"clip1px")[0])

    def test_order(self):
        r = {"trace":[dict(bbox=None,xyxy=[10,-.4,20,10],label="bottle",score=.6,rank=1,source=[0,1]),
                      dict(bbox=[.1,.1,.2,.2],xyxy=[10,10,20,20],label="cup",score=.5,rank=2,source=[1,2])]}
        def replay(policy):
            return rescore(clean(r,"full",(100,100),policy,"img",[]),1)
        self.assertEqual(replay("original")["status"], "invalid")
        self.assertEqual(replay("omit")["nodes"][0]["label"], "cup")
        self.assertEqual(replay("clip1px")["nodes"][0]["label"], "bottle")
        self.assertIsNone(r["trace"][0]["bbox"])

    def test_totals(self):
        totals,images,log = calculate()
        self.assertEqual(len(totals),72)
        self.assertEqual(len(images),1440)
        self.assertEqual(Counter(r["action"] for r in log),{"clip":145,"reject":145,"retain_invalid":145})
        self.assertTrue(all(r["boxes"]<=40*r["cap"] for r in totals if r["cap"]!="all"))
        self.assertTrue(all(r["eligible"]>=r["emitted"] and r["targets"]>=2*r["both"] for r in totals))
        ref = [r for r in totals if r["part"]=="all40" and r["variant"]=="D02-no-article" and r["cap"]==12]
        self.assertEqual([r["both"] for r in ref],[28,31,32])


if __name__=="__main__":
    unittest.main()
