import unittest
import household_rank as h
from household_rank_score import assess


def sample(clip="a",t=0,condition="solo",box=None,title="box"):
    return dict(t=t,fid=clip+str(t),clip=clip,condition=condition,bbox=box or [0.,0.,.5,.5],
                previous=None,score=.8,printed="",name=title)


class TestRank(unittest.TestCase):
    def test_temporal_near(self):
        for delta,match in [(0,False),(1,True),(34,True),(35,False),(35000,False),(-1,False)]:
            self.assertEqual(h.temporal([0],[1],[sample(),sample(t=delta)]),{1:0} if match else {})
        self.assertEqual(h.temporal([0],[1],[sample(),sample(t=33,box=[.6,.6,.9,.9])]),{})

    def test_collision(self):
        self.assertEqual(len(h.temporal([0,1],[2],[sample(),sample(),sample(t=33)])),1)
        self.assertEqual(len(h.temporal([0],[1,2],[sample(),sample(t=33),sample(t=33)])),1)
        self.assertEqual(h.temporal([],[0],[sample(t=2)]),{})

    def test_scope(self):
        for v in [sample(clip="b",t=3),sample(t=3,condition="other")]:
            self.assertRaises(ValueError,h.temporal,[0],[1],[sample(),v])

    def test_alias(self):
        for q in h.hs.spec()["questions"]:
            for s in ("large clamp","extra large clamp","sugar box","can","lamp"):
                self.assertEqual(h.literals(sample(title=s),q["text"]),h.literals(sample(title=s),q["alternate"]))
        self.assertEqual(h.literals(sample(title="extra large clamp"),h.hs.spec()["questions"][18]["text"]),1)

    def test_fusion(self):
        nodes=[sample(),sample(),sample()]
        order,fused=h.order([0,1,2],{0:0,1:2,2:1},[1,.9,.7],[.1,.9,.3],nodes)
        self.assertEqual(order["lexical"],[1,2])
        self.assertEqual(order["fusion"][0],1)
        self.assertEqual(order["e5"],[0,1,2])
        self.assertAlmostEqual(fused[1],2/61+1/62)
        self.assertEqual(h.order([],{},[],[],nodes)[0],{k:[] for k in h.METHODS})

    def test_time(self):
        n=[sample(),sample(t=1),sample(t=1,box=[.5,.5,1,1])]
        n[1]["previous"]=0
        targets={"a0":[n[0]["bbox"]],"a1":[n[1]["bbox"]]}
        out=assess([0,2,1],n,targets)
        self.assertEqual([out["position"],out["latest_position"]],[1,3])
        self.assertTrue(assess([1,2],n,targets)["support_same"])
        self.assertFalse(assess([1,2],n,{"a1":[n[1]["bbox"]]})["support_same"])
        self.assertIsNone(assess([],n,targets)["position"])
        self.assertIsNone(assess([1],n,{})["latest_position"])


if __name__=="__main__":
    unittest.main()
