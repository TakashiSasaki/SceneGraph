import unittest
from household_frame import spec,match,make_rows,analyze
import household_clock


def query(index):
    return spec()["questions"][index-1]


class TestFrames(unittest.TestCase):
    def test_clock(self):
        cases=[(0,0,True),(66,100,False),(65,100,False),(None,100,False),
               (101,100,False),(100,100,False),(100,None,False)]
        data=[("frame","mock",i,"z",*r) for i,r in enumerate(cases)]
        scores,details=household_clock.summary(data)
        self.assertEqual([d["status"] for d in details],
                         ["exact","adjacent","stale","miss","future","wrong_target","unannotated"])
        self.assertEqual(scores["frame/mock"]["returned"],5)
        self.assertEqual(scores["frame/mock"]["median_absolute_ms"],1)
        with self.assertRaises(ValueError):
            household_clock.summary(data+data)

    def test_product_and_category(self):
        sugar=query(3)["text"]
        self.assertEqual(match(sugar,"product",["box of Domino sugar"]),0)
        self.assertEqual(match(sugar,"qualifier",["box of Domino sugar"]),1)
        self.assertEqual(match(sugar,"prefer",["a box"]),1)
        self.assertEqual(match(sugar,"prefer",["ＳＵＧＡＲ-box"]),2)
        self.assertEqual(match(sugar,"product",["sugar","box"]),0)
        self.assertEqual(match(sugar,"category",["boxing"]),0)
        self.assertEqual(match(sugar,"product",[]),0)
        self.assertEqual(match(sugar,"all",[]),1)

    def test_clamp(self):
        q=query(19)["text"]
        self.assertEqual(match(q,"product",["extra large clamp"]),0)
        self.assertEqual(match(q,"product",["large clamp and extra large clamp"]),1)
        self.assertEqual(match(query(20)["text"],"qualifier",["large clamp"]),0)

    def test_rank_clock(self):
        data=[dict(clip="a",frame="a1",t=1,snippets=["box"]),
              dict(clip="b",frame="b1",t=100,snippets=["sugar box"]),
              dict(clip="a",frame="a2",t=2,snippets=["box"])]
        hits=make_rows(query(3),"prefer",data)
        self.assertEqual([i["index"] for i in hits],[1,0,2])
        row=dict(method="x",question=3,hits=hits)
        r=analyze(row,{"a1":("a",1),"a2":("a",2)},{"a","b","c"})
        counts=r["metrics"]
        self.assertEqual(r["correct"],[False,True,True])
        self.assertEqual([counts[k] for k in ("top1","top3","found_clips","last","extra_clips")],[0,1,1,1,1])

    def test_unknown_and_missed(self):
        row=dict(method="x",question=2,hits=[dict(frame="a",time=100,clip="z")])
        self.assertEqual(analyze(row,{},{"z"})["metrics"]["unannotated_query_returned"],1)
        for targets in ({"b":("z",101)},{"b":("z",99)}):
            r=analyze(row,targets,{"z"})
            self.assertEqual(r["metrics"]["last"],0)
            self.assertEqual(r["metrics"]["positive_frames"],1)
            self.assertEqual(r["metrics"]["supported"],0)


if __name__=="__main__":
    unittest.main()
