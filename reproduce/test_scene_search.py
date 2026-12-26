"""Verify rank universe, candidate indices and empty returns on a miniature graph."""
import unittest

import scene_search as s


class Rankings(unittest.TestCase):
    def setUp(self):
        self.keys = {"a","b","c"}
        self.index = {"R1-Q":{"a":[{}],"b":[{},{}],"c":[]}}
        self.q = dict(query_id="qid",form="text")
        self.method = ("e5_ja/R1-Q/label","R1-Q","label",None,"e5_ja")
        self.row = dict(**self.q,method=self.method[0],order=["a","b"],scores=[1.,1.],node=[0,1])

    def test_plan(self):
        self.assertEqual([len(x) for x in s.metadata()],[36,72,231])

    def test_match_and_ties(self):
        s.check_ranking(self.row,self.q,self.method,self.keys,self.index)
        for changes in (dict(query_id="other"),dict(form="paraphrase"),dict(node=[1,0]),dict(node=[0,-1]),
                        dict(node=[0,True]),dict(order=["a","a"]),dict(order=["b","a"]),
                        dict(order=["a","c"]),dict(order=["a"],node=[0],scores=[1.]),
                        dict(scores=[1.,float("nan")]),dict(scores=[.7,.8]),dict(node=[0])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                s.check_ranking(dict(self.row,**changes),self.q,self.method,self.keys,self.index)

    def test_empty_results_and_no_box(self):
        method = ("literal_en/R1-Q/label","R1-Q","label",None,"literal_en")
        empty = dict(**self.q,method=method[0],order=[],scores=[],node=[])
        s.check_ranking(empty,self.q,method,self.keys,self.index)
        with self.assertRaises(ValueError):
            s.check_ranking(dict(empty,method=self.method[0]),self.q,self.method,self.keys,self.index)
        control = ("hash",None,None,None,None)
        row = dict(**self.q,method="hash",order=["b","c","a"],node=[None]*3,scores=[3,2,1])
        s.check_ranking(row,self.q,control,self.keys,self.index)
        with self.assertRaises(ValueError):
            s.check_ranking(dict(row,node=[0,None,None]),self.q,control,self.keys,self.index)

    def test_paired_question_count(self):
        r = dict(summary={},paired={"first":{"frame_top3":{"cells":dict(both=2,loss=2,gain=5,neither=27)}}})
        paired = dict(s.tables(r))["paired.tsv.gz"]
        self.assertIn(b"2\t5\t2\t27\t3\n",paired)
        r["paired"]["first"]["frame_top3"]["cells"]["both"]-=1
        with self.assertRaises(ValueError):
            list(s.tables(r))


if __name__=="__main__":
    unittest.main()
