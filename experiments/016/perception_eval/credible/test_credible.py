import unittest
from credible import rank, MODES

BOX = [0,0,1,1]


def sample(stamp=1000000):
    rows = [dict(node="z",bbox=[0,0,.1,.2],frame=30,t_us=stamp,score=.49),
            dict(node="b",bbox=BOX,frame=30,t_us=stamp,score=.47),
            dict(node="a",bbox=BOX,frame=0,t_us=0,score=.92)]
    q = dict(selected=[0,30],label="pen",orders=dict(latest=rows),at_us=stamp)
    pool = {("five",0):[],("five",30):[dict(label="box",bbox=BOX)],("grouped",0):[],
            ("grouped",30):[dict(label="pen",bbox=BOX)]}
    return q,pool


class RankingTests(unittest.TestCase):
    def test_previous(self):
        q,p = sample()
        self.assertEqual(rank(q,p)["orders"]["previous"],[1])
        self.assertEqual(rank(*sample(1500000))["orders"]["previous"],[1])
        self.assertEqual(rank(*sample(1500001))["orders"]["previous"],[])

    def test_label(self):
        q,p = sample()
        data = rank(q,p)["orders"]
        self.assertEqual(data["five"],[])
        self.assertEqual(data["grouped"],[1])
        self.assertEqual(data["guard"],[0,2])
        self.assertEqual(data["combined"],[])
        p["five",30].append(dict(label="pen",bbox=BOX))
        data = rank(q,p)["orders"]
        self.assertEqual(data["guard"],[0,1,2])
        self.assertEqual(data["combined"],[1])
        self.assertEqual(data["combined_back"],[1,0,2])

    def test_boundary(self):
        q,p = sample()
        q["orders"]["latest"][1]["score"] = .50
        q["orders"]["latest"][0]["score"] = .60
        data = rank(q,p)["orders"]
        self.assertEqual(data["combined"],[1])
        self.assertEqual(data["relative"],[2])
        self.assertEqual(data["cut50"],[0,1,2])
        for k in MODES:
            if k.endswith("_back"):
                self.assertEqual(sorted(data[k]),data["latest"])

    def test_no_history(self):
        q,p = sample()
        q["orders"]["latest"].clear()
        self.assertTrue(all(not a for a in rank(q,p)["orders"].values()))

    def test_future(self):
        q,p = sample()
        q["at_us"] -= 1
        with self.assertRaises(ValueError):
            rank(q,p)


if __name__=="__main__":
    unittest.main()
