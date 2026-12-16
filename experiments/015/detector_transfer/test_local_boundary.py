import unittest
from copy import deepcopy

from local_boundary import policy, d, co


class H09Test(unittest.TestCase):
    def data(self,left,right=80):
        box=[left,0,right,100]
        r=dict(xyxy=box,score=.7,bbox=d._normalized(box,100,100),source=[0,2],label="person")
        return {**d._result([r],None),"trace":[r]}

    def test_one_pixel_is_inclusive(self):
        r=self.data(-1.)
        ref=deepcopy(r)
        self.assertEqual(policy(r,(100,100),"original")["status"],"invalid")
        self.assertFalse(policy(r,(100,100),"omit")["nodes"])
        self.assertEqual(policy(r,(100,100),"clip1px")["nodes"][0]["bbox"],[0.,0.,.8,1.])
        self.assertEqual(r,ref)

    def test_large_and_degenerate(self):
        for x in (-1.1,-40):
            self.assertFalse(policy(self.data(x),(100,100),"clip1px")["nodes"])
            self.assertTrue(policy(self.data(x),(100,100),"crop")["nodes"])
        self.assertFalse(policy(self.data(-2,-1),(100,100),"crop")["nodes"])

    def test_projection_and_keep_original(self):
        x=dict(uid="OG/n1",bbox=[.1,.1,.6,.6],label="person")
        rect=(20,20,120,120)
        for off,expected in ((-1.,[.1,.1,.5,.6]),(-2.,x["bbox"])):
            values=policy(self.data(off),(100,100),"clip1px")
            updated,_=co._local_candidate(x,values["nodes"],rect,(200,200),"D")
            self.assertEqual(updated["bbox"],expected)
        self.assertEqual(x["bbox"],[.1,.1,.6,.6])


if __name__=="__main__":
    unittest.main()
