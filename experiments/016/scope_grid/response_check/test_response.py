import unittest
from copy import deepcopy

from register import plan,op,require
from evaluate_response import measure
from recover import inspect,reform,unambiguous


def item(i,name="can"):
    return dict(id=i,kind="item",label=name,color="",text="")


def link(a,b,p="inside"):
    return dict(subject_id=a,predicate=p,object_id=b)


class Repair(unittest.TestCase):
    def setUp(self):
        self.scope=[dict(id="a",bbox=[0,0,.2,.2]),dict(id="b",bbox=[0,0,.4,.4]),
                    dict(id="c",bbox=[0,0,.8,.8])]

    def test_equal_duplicates(self):
        x=item("a")
        data=dict(nodes=[x,x.copy(),item("b","box")],edges=[link("a","b"),link("a","b")])
        original=deepcopy(data)
        for model in ("Q","G"):
            value,summary=reform(model,self.scope,data)
            self.assertEqual(summary["identical"],["a"])
            self.assertTrue(summary["pure"])
            self.assertEqual(value["drop"]["edges"],[])
            self.assertEqual(value["collapse"]["edges"],[link("a","b")])
            self.assertEqual(value["collapse"]["nodes"][0]["bbox"],self.scope[0]["bbox"])
        self.assertEqual(data,original)

    def test_conflicting_attributes(self):
        v=item("a")
        data=dict(nodes=[v,v.copy(),dict(v,color="red"),item("b")],edges=[link("b","a")])
        g,info=reform("Q",self.scope,data)
        self.assertFalse(info["pure"])
        self.assertEqual(info["contradictory"],["a"])
        self.assertEqual(g["drop"]["nodes"],g["collapse"]["nodes"])
        self.assertEqual(len(g["collapse"]["nodes"]),1)
        self.assertFalse(g["collapse"]["edges"])

    def test_empty_and_incompatible(self):
        nodes=[item("u"),item("a"," "),dict(item("b"),kind="not_a_kind"),item("c")]
        g,info=inspect(nodes,self.scope)
        self.assertEqual(info["blocked"],["a","b","u"])
        self.assertEqual(g["drop"],[item("c")])

    def test_no_conflicting_parent(self):
        graph=dict(nodes=[item(k) for k in "abc"],
                   edges=[link("a","b"),link("a","c"),link("a","b","left_of"),link("b","c")])
        self.assertEqual(unambiguous(graph)["edges"],[link("a","b","left_of"),link("b","c")])

    def test_registration(self):
        p=plan()
        self.assertEqual(len(p["tasks"]),24)
        tasks=[r.split("/") for v in p["tasks"].values() for r in v]
        self.assertEqual(len(tasks),2736)
        self.assertEqual(sum(x[-1]=="registered" for x in tasks),432)
        self.assertFalse(any(m.startswith("r1") and stage=="relationships" and policy=="registered"
                             for m,_,stage,policy in tasks))


if __name__=="__main__":
    unittest.main()
