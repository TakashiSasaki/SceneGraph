"""Test question-level overlap independently of full-graph ID assignment."""
import unittest

from location_overlap import inspect


class DirectCheck(unittest.TestCase):
    def setUp(self):
        self.a=dict(id="a",label="keyboard",category="keyboard",bbox=[.2,.2,.4,.4])
        self.b=dict(id="b",label="desk",category="desk",bbox=[0.,0.,1.,1.])
        self.ref=dict(id="p",medium="real",nodes={"x":self.a,"y":self.b})
        self.q=dict(image="p",path=["x","y"],predicates=["on"])
        self.pool=dict(photo="p",arm="G24",
                       nodes=[self.a,self.b,dict(self.b,id="alt",bbox=[0.,0.,1.,.6])],
                       case=dict(ranked=["a"],shown=["a","b","alt"]))

    def result(self, link):
        return inspect(self.pool,self.ref,self.q,"G",link,False,True)

    def test_alternate_box(self):
        r=self.result(["a","on","alt"])
        self.assertEqual((r["strict"],r["direct30"],r["direct50"],r["direct70"],r["unique50"]),(0,1,1,0,1))
        self.ref["nodes"]["z"]=dict(self.b,id="z",bbox=[0.,0.,1.,.65])
        r=self.result(["a","on","alt"])
        self.assertEqual((r["direct50"],r["partner_ambiguous"],r["unique50"]),(1,1,0))

    def test_type_direction_predicate_and_abstention(self):
        for edge in (["a","inside","b"],["b","on","a"],None):
            self.assertFalse(self.result(edge)["direct50"])
        self.pool["nodes"][2]["label"]="box"
        self.assertFalse(self.result(["a","on","alt"])["direct50"])
        with self.assertRaises(ValueError):
            self.result(["a","on","a"])

    def test_original_is_checked(self):
        with self.assertRaisesRegex(ValueError,"lost original"):
            inspect(self.pool,self.ref,self.q,"geometry",None,True,False)
        self.pool["case"]["shown"]=["a"]
        with self.assertRaisesRegex(ValueError,"outside candidates"):
            inspect(self.pool,self.ref,self.q,"G",["a","on","b"],False,False)


if __name__=="__main__":
    unittest.main()
