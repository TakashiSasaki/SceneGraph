import unittest
import household_select as a


class TestSelection(unittest.TestCase):
    def test_ambiguous(self):
        self.assertIsNone(a.winner({1:.5,2:.5,3:.4}))
        self.assertIsNone(a.winner({}))
        self.assertEqual(a.winner({2:-2,1:-3}),2)

    def test_filters(self):
        for gate in a.GATES:
            self.assertTrue(a.keep(gate,2,True,True))
        self.assertFalse(a.keep("photo_specific",1,True,True))
        self.assertFalse(a.keep("both",2,True,False))
        self.assertTrue(a.keep("photo",0,True,False))

    def test_newest(self):
        block=[dict(query=i,order=dict(fusion=[0,1,2],siglip=[0,1,2]),
                    scores=[[j,1,0,i,0] for j in range(3)]) for i in range(1,22)]
        regs=[dict(t=t) for t in (2,3,3)]
        opts={(r["query"],r["model"],r["gate"],r["sort"]):r["top"] for r in a.filter_batch(block,regs)}
        self.assertEqual(opts[21,"siglip","photo","recent"],[1,2,0])
        self.assertEqual(opts[21,"fusion","photo","score"],[0,1,2])
        self.assertEqual(opts[21,"siglip","text","recent"],[])
        self.assertEqual(opts[20,"siglip","photo","recent"],[])
        with self.assertRaises(ValueError):
            list(a.filter_batch(block[1:],regs))

    def test_wrong_and_unknown(self):
        q=dict(c="unit",clip="z",top=[0])
        regs=[dict(clip="z",condition="unit",fid="b",bbox=[.5,.5,1.,1.])]
        self.assertEqual(a.assess(q,regs,{})["unknown_offers"],1)
        self.assertEqual(a.assess(q,regs,{"b":[[0,0,.5,.5]]})["mismatch"],1)
        self.assertEqual(a.assess(q,regs,{"b":[[.5,.5,1.,1.]]})["latest"],1)
        self.assertEqual(a.assess(dict(q,top=[]),regs,{"b":[[.5,.5,1.,1.]]})["held"],1)


if __name__=="__main__":
    unittest.main()
