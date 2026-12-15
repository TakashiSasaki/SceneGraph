import unittest
import cues
from cues import np


class TestCues(unittest.TestCase):
    def test_opaque_fields(self):
        qs=cues.requests()
        self.assertEqual(sum(x["wrapping"] for x in qs),3)
        for q in qs:
            self.assertEqual(set(q),{"key","ja","en","photo","cues","wrapping"})

    def test_other_cameras(self):
        names=np.asarray(["a","b","a","a"])
        clocks=np.asarray([0,1000,2000,3001])
        keys=np.asarray(["q","r","s","t"])
        scores=np.asarray([1.,5.,3.,4.])
        self.assertEqual(cues.neighbor(keys,names,clocks,scores,1,3).tolist(),[2,-1,3,-1])
        self.assertEqual(cues.neighbor(keys,names,clocks,scores,-1,3).tolist(),[-1,-1,0,2])

    def test_equal_clock(self):
        clocks=np.asarray([0,0,2])
        outputs=cues.neighbor(np.asarray(["x","a","z"]),np.asarray(["v"]*3),clocks,np.ones(3),-1,1)
        self.assertEqual(outputs.tolist(),[-1,-1,1])


if __name__=="__main__":
    unittest.main()
