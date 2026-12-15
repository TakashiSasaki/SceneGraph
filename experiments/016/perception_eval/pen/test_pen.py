"""Small CPU controls and consistency checks on the saved diagnostic."""
import csv
import gzip
import json
from collections import Counter
import unittest

import numpy as np

import diagnose as t
import extract as x


class Pen(unittest.TestCase):
    def test_unique_prompt(self):
        self.assertEqual(x.pen_index(x.d.QUERIES["grouped"]),3)
        self.assertEqual(x.pen_index(x.d.QUERIES["single"]),4)
        with self.assertRaises(ValueError):
            x.pen_index(["pencil."])

    def test_geometry(self):
        a = np.array([[.5,.5,1.,1.],[.25,.25,.5,.5],[1.,1.,1.,1.]],dtype=np.float32)
        boxes = x.proposal_boxes(a,16,8)
        self.assertEqual(boxes.tolist(),[[0,0,1,1],[0,0,.5,.5],[.5,.5,1,1]])
        self.assertEqual(t.overlap(boxes, [0,0,.5,.5]).tolist(), [.25,1.,0.])

    def test_threshold_and_nms_prefix(self):
        b = dict(boxes=np.array([[0,0,.5,.5],[0,0,.5,.5],[.5,.5,1,1],[.2,.2,.2,.3],[.25,.25,.75,.75]]),
                 pen=np.array([.3,.1,.2,.7,.21],dtype=np.float32))
        keep = x.select_token(b,.05)
        self.assertEqual([z["raw_index"] for z in keep], [0,4,2])
        for cut in x.CUTS:
            ref = x.select_token(b,cut/100)
            self.assertEqual(ref,[v for v in keep if v["score"]>float(np.float32(cut/100))])
        self.assertEqual(x.select_token(b,.30),[])

    def test_prefix_and_rank(self):
        q = dict(end_frame=2, condition="single-20")
        nodes = [dict(frame=k, t_us=k*10, node="n1", score=v) for k,v in enumerate((.6,.7,.3,.9))]
        test = x.token_query(q,nodes,10)
        self.assertEqual([v["frame"] for v in test["orders"]["latest"]],[2,1,0])
        self.assertEqual([v["frame"] for v in test["orders"]["score"]],[1,0,2])

    def test_per_frame_match_and_one_second(self):
        selected = [0,1,2,3,4]
        times = {0:0,1:1,2:999999,3:1000001,4:1100001}
        refs = {i:[dict(bbox=[0,0,1,1])] for i in (0,1,3)}
        self.assertEqual(t.near(refs,times,selected,3), [1,3])
        def category(f, box):
            return t.classify(dict(frame=f,bbox=box),refs,3,times)
        self.assertEqual([category(i,[0,0,.5,1]) for i in selected],
                         ["too_early","matched","other_unlabelled","matched","later_unlabelled"])
        self.assertEqual(category(3,[0,0,.49,1]),"low_iou")

    def test_reference_comparison(self):
        path = t.HERE/"reports"
        receipt = t.read(path/"receipt.json")
        check = t.read(t.HERE/"ranked/lock.json")
        self.assertEqual(receipt["ranking"], t.digest(check))
        self.assertEqual(receipt["script"], t.sha(t.HERE/"diagnose.py"))
        self.assertEqual(check["script"], t.sha(t.HERE/"extract.py"))
        for folder, proof in ((path,receipt),(t.HERE/"ranked",check)):
            for key, pin in proof["hashes"].items():
                self.assertEqual(t.sha(folder/key),pin)
        # Confirm counts by independent addition of binary stage indicators.
        evidence = t.parse(gzip.decompress((path/"questions.tsv.gz").read_bytes()))
        for row in t.parse((path/"summary.tsv").read_bytes()):
            data = [z for z in evidence if (z["condition"],z["limit"])==(row["condition"],row["limit"])]
            self.assertEqual(len(data),25)
            self.assertEqual(sum(int(row[k]) for k in row if k.startswith("loss_"))+int(row["top1"]),10)
            for key in ("sampled","iou50","named","retained","top1","score_top3","total","unlabelled"):
                self.assertEqual(int(row[key]),sum(int(z[key]) for z in data))
        latest = [z for z in evidence if z["condition"]=="single-20" and z["limit"]=="full" and z["positive"]=="1"]
        self.assertEqual(Counter(z["cause"] for z in latest),dict(localization=3,score=3,name=2,rank=2))
        self.assertEqual(sorted(int(z["hit_rank"]) for z in latest if z["hit_rank"] != "-"), [16,19])

    def test_added_candidates_not_net_counts(self):
        sets = {}
        with gzip.open(t.HERE/"ranked/orders.jsonl.gz") as stream:
            for q in map(json.loads, stream):
                if q["limit"] == "full":
                    dest = sets.setdefault(q["condition"],set())
                    for v in q["orders"]["latest"]:
                        key = (v["request"],v["raw"])
                        self.assertNotIn(key,dest)
                        dest.add(key)
        for group, n in (("grouped",7183),("single",14150)):
            base = sets[group+"-20"]
            low = sets[group+"-token-05"]
            self.assertEqual(len(low-base), n)
            self.assertFalse(base-low)
            for a,b in zip(x.CUTS,x.CUTS[1:]):
                self.assertTrue(sets[f"{group}-token-{a:02d}"]<=sets[f"{group}-token-{b:02d}"])


if __name__=="__main__":
    unittest.main()
