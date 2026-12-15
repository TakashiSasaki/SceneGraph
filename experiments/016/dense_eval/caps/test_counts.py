import unittest
from select_counts import select
from score_counts import main,compare


class TestCaps(unittest.TestCase):
    def setUp(self):
        self.row=dict(id="i",sha256="f",status="ok",
                      nodes=[dict(id=f"n{i}",label=k,score=s) for i,(k,s) in enumerate(
                             (("can",.30),("can",.60),("box",.40),("can",.60)))])
        self.answer=dict(id="i",source_sha256="f",condition="C-Q",outcome="ok",count=1)

    def test_unmodified(self):
        self.assertEqual(select(self.row,"none",None),("ok",self.row["nodes"]))

    def test_order(self):
        self.assertEqual(select(self.row,"C-Q",self.answer)[1],[self.row["nodes"][1]])

    def test_classes(self):
        ans=dict(self.answer,condition="B-G",count=8,class_counts=dict(box=1,can=1,pouch=1,bottle=5))
        self.assertEqual([r["id"] for r in select(self.row,"B-G",ans)[1]],["n1","n2"])
        with self.assertRaises(ValueError):
            select(self.row,"B-G",dict(ans,count=1))

    def test_missing(self):
        self.assertEqual(select(self.row,"C-Q",dict(self.answer,count=0)),("ok",[]))
        self.assertEqual(select(self.row,"C-Q",dict(self.answer,count=None,outcome="invalid")),("upstream_failed",[]))
        with self.assertRaises(ValueError):
            select(self.row,"C-G",self.answer)
        with self.assertRaises(ValueError):
            select(self.row,"C-Q",dict(self.answer,source_sha256="other"))

    def test_improved_location(self):
        base=dict(id="x",ok=True,error=2,geometry=2,typed=1)
        self.assertEqual(compare([base],[dict(base,error=1)])["improved_keep_location"],1)
        with self.assertRaises(ValueError):
            compare([base],[dict(base,error=1,geometry=3)])

    def test_replay(self):
        main()


if __name__=="__main__":
    unittest.main()
