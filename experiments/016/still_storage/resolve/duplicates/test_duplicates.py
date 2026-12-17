import unittest
import measure as a
from measure import d


def box(key, x=0, label="box"):
    return dict(id=key,label=label,bbox=[x,0,x+.5,.5])


def edge(x,y):
    return dict(subject_id=x,predicate="inside",object_id=y)


class Boundaries(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(len(d.register()),14688)
        with self.assertRaisesRegex(ValueError,"incomplete"):
            a.summary([])

    def test_no_chaining(self):
        nodes = [box("A"),box("B",.05),box("C",.1)]
        x = d.aliases(nodes,"first",75)
        self.assertEqual([x[k]["dest"] for k in "ABC"],["A","A","C"])
        y = d.aliases(nodes,"last",75)
        self.assertEqual([y[k]["dest"] for k in "ABC"],["A","C","C"])

    def test_only_recognized_same_category(self):
        nodes = [box("A"),box("B",label="desk"),box("C",label="table"),
                 box("D",label="?"),box("E",label="?")]
        x = d.aliases(nodes,"first",95)
        self.assertEqual([x[k]["dest"] for k in "ABCDE"],["A","B","B","D","E"])

    def test_edges(self):
        g = dict(nodes=[box("a"),box("b"),box("c",.5)],edges=[edge("a","b"),edge("c","b"),edge("c","a")])
        v, remap, trace = d.project(g,("first",95,"carry"))
        self.assertEqual(trace,["self",0,"duplicate:0"])
        self.assertEqual(v["edges"],[edge("c","a")])
        w,_,trace2 = d.project(g,("first",95,"drop"))
        self.assertEqual(trace2,["dropped","dropped",0])
        self.assertEqual(w["edges"],v["edges"])
        self.assertEqual(remap["b"]["dest"],"a")
        self.assertEqual(len(g["edges"]),3)

    def test_conflict_and_loss(self):
        x = dict(objects=[dict(id="one",typed="a"),dict(id="two",typed="b")])
        y = dict(objects=[dict(id="one",typed="a"),dict(id="two",typed=None)])
        self.assertEqual(a.collisions(x,{"b":dict(dest="a")},"typed"),{"a":["one","two"]})
        self.assertEqual(a.changed(x,y,"typed"),dict(gain=[],loss=["two"]))


if __name__ == "__main__":
    unittest.main()
