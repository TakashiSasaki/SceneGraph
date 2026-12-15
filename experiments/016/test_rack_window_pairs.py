from copy import deepcopy
import gzip
import json
import unittest
import rack_window_pairs as w


def rows(file):
    with gzip.open(w.HERE/"rack_eval"/"reports"/"gpu"/file,"rb") as f:
        return {(r["group"],r["condition"],r["id"]):r for r in map(json.loads,f)}


class Rack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gt,_=w.scorer.load()
        cls.obs=rows("observed.jsonl.gz")
        cls.scores=rows("localization.jsonl.gz")

    def test_differential(self):
        gained=lost=0
        for k,ref in self.gt.items():
            a=self.scores["single","R2-D",k]
            b=self.scores["single","R2-low",k]
            x=w.pairwise(a,b,ref,"expanded")
            y=w.pairwise(b,a,ref,"expanded")
            self.assertEqual(x["lost"],y["gained"])
            self.assertEqual(x["kept"],y["kept"])
            self.assertTrue(set(x["small_gained"])<=set(x["gained"]))
            gained+=len(x["gained"])
            lost+=len(x["lost"])
        self.assertGreater(gained,lost)

    def test_same_count(self):
        key=("single","R2-low","rack05")
        t=w.qa(self.scores[key],"expanded")
        self.assertEqual([t[k] for k in ("predicted","expected","correct","exact","complete")],
                         [6,6,3,True,False])

    def test_whole(self):
        for k,s in self.scores.items():
            r=deepcopy(self.obs[k])
            for n in r["nodes"]:
                n.update(record=r["id"],source_id=n["id"])
            simple=w.simplify(r,s,self.gt[k[2]])
            self.assertEqual(len(simple["nodes"]),s["node_count"])
            for profile in w.t.PROFILES:
                self.assertFalse(w.pairwise(s,s,self.gt[k[2]],profile)["lost"])
                self.assertEqual(len(simple[profile]["pairs"]),len(s["box_scores"][profile]["matches"]))

    def test_tamper(self):
        k=("single","R2-D","rack04")
        self.assertRaises(ValueError,w.pairwise,self.scores[k],self.scores[k],self.gt["rack05"],"expanded")
        t=deepcopy(self.scores[k])
        t["derived"]["expanded"]["count"]["supported"]+=1
        self.assertRaises(ValueError,w.qa,t,"expanded")
        self.assertRaises(ValueError,w.simplify,self.obs[k],t,self.gt["rack04"])


if __name__=="__main__":
    unittest.main()
