import unittest
import assess as a
import combine as c


def sample(k,name="book",box=(0,.1,.2,.4)):
    return dict(id=k,label=name,bbox=list(box))


class Controls(unittest.TestCase):
    def test_grid(self):
        grid = [r["condition"] for r in c.grid()]
        self.assertEqual(len(grid),166)
        self.assertEqual(len(set(grid)),166)
        self.assertIn(c.DEFAULT,grid)
        comparisons = [(x,y) for _,x,y in a.pairs(grid)]
        self.assertEqual(len(comparisons),len(set(comparisons)))
        self.assertTrue(all(x in grid and y in grid and x!=y for x,y in comparisons))

    def test_failed_detector(self):
        with self.assertRaises(ValueError):
            c.combine(dict(status="ok",nodes=[]),dict(status="failed",nodes=[]),"all")

    def test_names_and_failures(self):
        detector = dict(status="ok",nodes=[sample("a"),sample("b","table"),
                                          sample("c","book",(.3,.1,.4,.5))])
        visual = dict(status="ok",nodes=[sample("x")])
        all_ = c.combine(visual,detector,"all")
        subset = c.combine(visual,detector,"names")
        self.assertEqual([v["id"] for v in all_["nodes"]],["x","D.b","D.c"])
        self.assertEqual([v["id"] for v in subset["nodes"]],["x","D.c"])
        absent = dict(status="truncated",nodes=[])
        self.assertEqual(c.combine(absent,detector,"all"),detector)
        self.assertEqual(c.combine(absent,detector,"names")["status"],"upstream_failed")
        self.assertEqual(c.pair(absent,absent)["status"],"upstream_failed")

    def test_pair_respects_origin_and_group(self):
        g = dict(status="ok",nodes=[sample("n1")])
        q = dict(status="ok",nodes=[sample("n1","chair"),sample("n2")])
        self.assertEqual([r["id"] for r in c.pair(g,q)["nodes"]],["G.n1","Q.n1"])
        self.assertEqual([r["id"] for r in c.pair(dict(status="truncated",nodes=[]),q)["nodes"]],
                         ["Q.n1","Q.n2"])

    def test_limits_and_ties(self):
        self.assertEqual(a.omit([2,-1,0,10]),(1,12))
        def row(n,e):
            return dict(matched=n,absent_emitted=e)
        data = [row(4,1),row(3,1),row(5,2),row(4,1),row(4,2)]
        self.assertEqual(list(a.frontier(data)),[data[0],data[2],data[3]])


if __name__=="__main__":
    unittest.main()
