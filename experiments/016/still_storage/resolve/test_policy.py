import unittest
import policy as p


def edge(a,r,b):
    return dict(subject_id=a,predicate=r,object_id=b)


class Policy(unittest.TestCase):
    def setUp(self):
        self.a = edge("book","on","desk")
        self.b = edge("book","on","shelf")
        self.c = edge("book","left_of","book2")

    def compare(self,edges,geom,policy,expected):
        kept = p.select(edges,geom,policy)
        self.assertEqual(p.triples(kept),p.triples(expected))

    def test_agreement(self):
        self.compare([self.a,self.b,self.c],[self.a],"agree",[self.a])
        self.compare([self.a,self.b,self.c],[self.a],"resolve",[self.a,self.c])
        self.compare([self.a,self.b,self.c],[],"resolve",[self.c])
        self.compare([self.b],[self.a],"resolve",[self.b])
        self.compare([self.b],[self.a],"geometry_first",[self.a])

    def test_direction(self):
        backward = edge("desk","on","book")
        self.compare([backward],[self.a],"agree",[])
        self.compare([backward],[self.a],"undirected",[self.a])
        self.compare([self.a],[self.a],"undirected",[self.a])
        self.compare([edge("desk","inside","book")],[self.a],"undirected",[])

    def test_no_unrequested_fallback(self):
        self.compare([],[self.b],"resolve",[])
        self.compare([],[self.b],"geometry_first",[self.b])
        self.compare([self.b],[],"geometry",[])
        self.compare([self.b],[],"geometry_first",[self.b])
        with self.assertRaisesRegex(ValueError,"ambiguous"):
            p.select([self.c],[self.a,self.b],"agree")

    def test_pure_geometry(self):
        nodes = [dict(id="x",label="tin",bbox=[.3,.3,.6,.6]),
                 dict(id="y",label="plastic box",bbox=[.1,.1,.9,.9])]
        geom,_ = p.proposals(nodes)
        self.compare([],geom,"geometry",[edge("x","inside","y")])
        self.assertEqual(nodes[1]["label"],"plastic box")

    def test_plan(self):
        self.assertEqual(len(p.registration()),4608)


if __name__ == "__main__":
    unittest.main()
