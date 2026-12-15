import unittest
import household_global as g


class TestGlobal(unittest.TestCase):
    def setUp(self):
        self.box=[0,0,.4,.4]
        self.regions=[dict(clip=c,fid=f,condition="a",bbox=self.box,score=1,t=t)
                      for c,f,t in [("L","L1",400),("L","L2",500),("R","R1",10)]]
        self.index={("a","I2",0,q):{i:(1,.1,v+q) for i,v in enumerate([.5,.2,.9])}
                    for q in range(1,22)}

    def orders(self):
        return {(r["query"] if "query" in r else r["q"],r["method"],r["gate"]):r
                for r in g.draft("a","I2",0,self.index,self.regions)}

    def test_local_clocks(self):
        rows=self.orders()
        q=rows[21,"siglip","photo"]
        self.assertEqual(q["order"],[2,0,1])
        self.assertEqual(q["diverse"],[2,0])
        self.assertEqual(q["latest"],{"R":2,"L":1})
        self.assertEqual(rows[20,"siglip","photo"]["order"],[])

    def test_extra_and_missed(self):
        q=self.orders()[21,"siglip","photo"]
        m=g.evaluate(q,self.regions,{"L1":[self.box],"L2":[self.box]},{"L":"L2"})["metrics"]
        self.assertEqual([m[k] for k in ("top1","top3","all_found","exact_set","outside_clips")],[0,1,1,0,1])
        unknown=g.evaluate(q,self.regions,{}, {})["metrics"]
        self.assertEqual(unknown["no_reference_offer"],1)
        self.assertEqual(unknown["outside_clips"],2)
        self.assertEqual(unknown["positive"],0)

    def test_duplicate_and_missing(self):
        q=self.orders()[21,"siglip","photo"]
        self.assertRaises(ValueError,g.evaluate,dict(q,diverse=[0,1]),self.regions,{}, {})
        self.index["a","I2",0,1].pop(1)
        self.assertRaises(ValueError,self.orders)


if __name__=="__main__":
    unittest.main()
