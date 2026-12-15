import unittest
from collections import Counter
import household_vote as hv


class Votes(unittest.TestCase):
    def test_visual_tie_and_coverage(self):
        scores = {q:0.5 for q in range(1,22)}
        self.assertIsNone(hv.classify(scores))
        scores[3]=0.6
        self.assertEqual(hv.classify(scores),"sugar box")
        scores.pop(21)
        with self.assertRaises(ValueError):
            hv.classify(scores)

    def test_reject_unknown(self):
        with self.assertRaises(ValueError):
            hv.mix(None, "uncertain", "uncertain")

    def test_decisions(self):
        values = [None, *hv.PRODUCTS[:3]]
        for s in values:
            for q in values:
                for g in values:
                    with self.subTest(s=s,q=q,g=g):
                        out=hv.mix(s,q,g)
                        majority=next((x for x,n in Counter((s,q,g)).items() if x and n>=2), None)
                        self.assertEqual(out["majority"],majority)
                        self.assertEqual(out["confirm"],s if (s and (q==s or g==s)) else None)
                        self.assertEqual(out["fallback"],q if q and g==q else s)

    def test_all_boxes_with_no_vlm(self):
        cfg = dict(items=hv.h.samples())
        votes,photos={},{}
        for r in cfg["items"]:
            key=r["region"]
            photos[key]=dict(name="banana")
            for v in hv.h.VIEWS:
                votes["Q-"+v+"/"+key]=dict(answer="other",status="ok")
                votes["G-"+v+"/"+key]=dict(answer=None,status="truncated")
        rows=hv.build(cfg,votes,photos)
        for name,batch in rows.items():
            want=150 if name in ("D-representative","S","fallback-whole","fallback-crop") else 0
            self.assertEqual(sum(len(r["nodes"]) for r in batch),want)


if __name__=="__main__":
    unittest.main()
