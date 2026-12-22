"""No model or original media required for the compact R5 replay."""
import unittest

from query_budget import (MODES, calculate, choose, identify, check_origins, s)


class QueryPolicy(unittest.TestCase):
    def test_fixed_order_and_membership(self):
        names = [f"other{i}" for i in range(16)] + ["can","other16","battery"]
        self.assertEqual(choose(names,"common"), {16,18})
        self.assertEqual(choose(names,"common+16"), set(range(16))|{16,18})
        self.assertEqual(choose(names,"first16"), set(range(16)))
        self.assertEqual(choose([], "common"), set())
        with self.assertRaises(ValueError):
            choose(["Box","box"],"all")
        with self.assertRaises(ValueError):
            choose(["unknown"],"future")

    def test_origin_including_split(self):
        rect = [0,0,480,640]
        words = dict(names=["a","b"],rects=[rect])
        self.assertEqual(identify("dino/0/1.3/im","im",words,2),(1,s.tiles(rect)[3],True))
        for key in ("dino/0/1.0.1/im","dino/1/0/im","dino/0/2/im","dino/0/1/other"):
            with self.assertRaises(ValueError):
                identify(key,"im",words,1)
        wrong = dict(nodes=[dict(id="x",label="b",origin="dino/0/0/im")])
        with self.assertRaisesRegex(ValueError, "wrong query"):
            check_origins("im",0,words,wrong)

    def test_suppression_is_local_to_a_name(self):
        def node(label,score):
            return dict(label=label,score=score,bbox=[0,0,1,1])
        raw = [(str(i),[n]) for i,n in enumerate([node("can",.9),node("other",.8),
                                                  node("battery",.7),node("can",.6)])]
        full = s.merge_candidates(raw)["nodes"]
        self.assertEqual(len(full), 3)
        for rule in MODES:
            names = ["can","other","battery"]
            labels = {names[i] for i in choose(names,rule)}
            fewer = s.merge_candidates([(k,x) for k,x in raw if x[0]["label"] in labels])["nodes"]
            self.assertEqual([x["origin"] for x in fewer],
                             [x["origin"] for x in full if x["label"] in labels])

    def test_missing_can_from_sixth_gemma_frame(self):
        import gzip
        import json
        from proposal_check import ARCHIVE, FRAME_IDS, evaluate, metric, snapshot
        frame = FRAME_IDS[5]
        sample = snapshot("G", "r5", [frame], False)[frame]
        ref = sample["reference"]
        nodes = sample["runs"][2]["record"]["result"]["nodes"]
        prompt = json.loads(gzip.decompress((ARCHIVE/f"G-words-{frame}.json.gz").read_bytes()))
        names = prompt[2]["record"]["result"]["names"]
        self.assertEqual(names[42:44], ["can", "tin"])
        keep = {names[i] for i in choose(names, "common+16")}
        self.assertIn("can", keep)
        self.assertNotIn("tin", keep)
        can = ref["nodes"]["s0"]
        self.assertEqual(can["category"], "can")
        aligned = [n for n in nodes if metric.category(n) == "can" and metric.iou(n["bbox"], can["bbox"]) >= .50]
        self.assertEqual([(n["id"], n["label"]) for n in aligned], [("n21336", "tin")])
        self.assertAlmostEqual(metric.iou(aligned[0]["bbox"], can["bbox"]), .669, places=3)
        for labels, expected in [(set(names), "n21336"), (keep, None)]:
            subset = [n for n in nodes if n["label"] in labels]
            _, found = evaluate(ref, dict(nodes=subset, incomplete=[]))
            self.assertEqual(found["s0"]["typed"], expected)
            self.assertEqual(found["s1"]["typed"], "n3928")

    def test_matched_development_example(self):
        rows = calculate("Q",6)
        self.assertEqual(len(rows), 6*3*len(MODES))
        counts = dict()
        for rule in MODES:
            subset = [x for x in rows if x["depth"]==2 and x["rule"]==rule]
            self.assertEqual(len(subset),6)
            self.assertTrue(all(x["errors"]==0 and x["initial"]==x["attempts"] for x in subset))
            counts[rule] = tuple(sum(x[k] for x in subset) for k in
                                 ("attempts","candidates","item_box","item_typed","item_parent"))
        self.assertEqual(counts["all"], (20085,33000,20,3,3))
        self.assertEqual(counts["first16"], (2256,3423,20,1,1))
        self.assertEqual(counts["common"], (986,1452,18,3,3))
        self.assertEqual(counts["common+16"], (2750,4130,20,3,3))
        kept = [r for r in rows if r["depth"]==2 and r["rule"]=="common+16"]
        self.assertTrue(all(r[k]=="-" for r in kept for k in
                            ("lost","gained","lost_box","gained_box","lost_typed","gained_typed")))
        self.assertEqual(sum(r["new_typed_id"] for r in kept), 4)


if __name__ == "__main__":
    unittest.main()
