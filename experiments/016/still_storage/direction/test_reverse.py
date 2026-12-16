from copy import deepcopy
import unittest

import reverse as r


class DirectionCheck(unittest.TestCase):
    def setUp(self):
        self.graph=dict(nodes=[dict(id="m",bbox=[0,0,.8,.9]),dict(id="a",bbox=[.1,.1,.2,.3]),
                               dict(id="b",bbox=[.1,.1,.2,.3])],
                        edges=[dict(subject_id=x,object_id=y,predicate=p,request="test")
                               for x,y,p in [("m","a","on"),("a","m","on"),("m","b","left_of"),
                                             ("m","b","inside"),("a","b","part_of")]])

    def test_rules_and_input_immutability(self):
        before=deepcopy(self.graph)
        for name,expected in (("original",[]),("reverse",[0,1,2,3,4]),("on",[0,1]),("area",[0,3])):
            g,ids=r.transform(self.graph,name)
            self.assertEqual(ids,expected)
            self.assertEqual(len(g["edges"]),5)
            for i,e in enumerate(g["edges"]):
                self.assertEqual(e["request"],"test")
                self.assertEqual(e["subject_id"],before["edges"][i]["object_id" if i in expected else "subject_id"])
        self.assertEqual(before,self.graph)

    def test_second_reversal_restores_orientation(self):
        forward,_=r.transform(self.graph,"reverse")
        self.assertEqual(r.transform(forward,"reverse")[0],self.graph)

    def test_empty_graph_is_preserved(self):
        empty=dict(nodes=[],edges=[],outcome="upstream_failed")
        self.assertEqual(r.transform(empty,"reverse"),(empty,[]))


if __name__=="__main__":
    unittest.main()
