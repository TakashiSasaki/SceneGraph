"""CPU-only scoring and reproducibility checks for the saved detector series."""
import unittest

import numpy as np

import evaluate_detector as ed
from sg_log import HERE, packed


def target():
    return dict(id="image", group="holding", predicate="holding",
                subject=dict(label="person", bbox=[0, 0, .6, 1]),
                object=dict(label="bicycle", bbox=[.4, .4, .8, .9]))


def example():
    gt = target()
    nodes = [dict(gt["subject"], id="n1"), dict(gt["object"], id="n2")]
    trace = [dict(r, state="accepted", source=[i, 0], rank=i+1, score=.7) for i, r in enumerate(nodes)]
    return dict(nodes=nodes, trace=trace, status="ok", invalid=[], before_cap=2)


class DetectorEvaluation(unittest.TestCase):
    def test_job_mapping(self):
        self.assertEqual(len(ed.query_ids("D07-full-tiles", "i")), 50)
        self.assertEqual(len(ed.query_ids("D07-tiles", "i")), 40)
        self.assertEqual(ed.query_ids("D02-text015", "i"), ["D01/i/forward"])
        self.assertEqual(ed.query_ids("D02-bike", "i")[2], "D02/i/bike")
        self.assertEqual(ed.query_ids("D02-mug", "i")[7], "D02/i/mug")
        for name in ("D03-020", "D04-off", "D05-suppress", "D06-balanced"):
            self.assertEqual(ed.query_ids("D00", "i"), ed.query_ids(name, "i"))

    def test_cap_and_rejection(self):
        data = example()
        base = ed.score_selection(target(), data, "ok")
        self.assertTrue(base["both"])
        data["nodes"].pop()
        data["trace"][1]["state"] = "over_cap"
        limited = ed.score_selection(target(), data, "ok")
        self.assertFalse(limited["both"])
        self.assertTrue(limited["before_cap_valid_both"])
        self.assertEqual(limited["object"]["result"], "over_cap")
        diff = ed.changes([base], [limited], np.ones((100, 1)))
        self.assertEqual(diff["lost_endpoints"], [["image", "object", "bicycle"]])
        self.assertEqual(diff["both_ci95"], [-1., -1.])
        invalid = ed.score_selection(target(), dict(data, status="invalid"), "ok")
        self.assertEqual(invalid["endpoints"], 0)
        self.assertFalse(invalid["normal_empty"])
        self.assertEqual(ed.score_selection(target(), None, "upstream_failed")["status"], "upstream_failed")

    def test_ambiguous_not_assigned(self):
        data = example()
        data["nodes"].pop()
        r = data["trace"][1]
        r.update(state="ambiguous_or_unknown", label="a dog a bicycle")
        r.pop("rank")
        result = ed.score_selection(target(), data, "ok")
        self.assertEqual(result["ambiguity_kind"], {"multiple_classes": 1})
        self.assertEqual(result["object"]["ambiguous_at_location"], ["a dog a bicycle"])
        self.assertEqual(result["endpoints"], 1)
        self.assertEqual(ed.ambiguous_kind(""), "empty")
        self.assertEqual(ed.ambiguous_kind("a"), "article_only")

    def test_v03_not_in_subset_vs_abstain(self):
        gt = target()
        base = ed.score_selection(gt, example(), "ok")
        decision = dict(subject_id="n1", object_id="n3", predicate="holding", reason="weak")
        trial = dict(pairs=[dict(decisions=[decision], scores=[])], edges=[])
        no_pair = ed.phrases(gt, base, trial, "ok")
        self.assertTrue(no_pair["both"])
        self.assertFalse(no_pair["target_in_subset"])
        decision["object_id"] = "n2"
        weak = ed.phrases(gt, base, trial, "ok")
        self.assertTrue(weak["target_in_subset"])
        self.assertFalse(weak["hit"])
        decision["reason"] = "accepted"
        trial["edges"].append(decision)
        self.assertTrue(ed.phrases(gt, base, trial, "ok")["hit"])

    def test_reproduce_saved_run(self):
        folder = HERE / "runs/dev8-v1"
        report = HERE / "measurements/dev8-v1-detector.json"
        if not (folder/"manifest.json").exists() or not report.exists():
            self.skipTest("requires local raw run and saved detector report")
        obj = ed.evaluate(folder)
        self.assertEqual(len(obj["variants"]), 23)
        self.assertEqual(sum(obj["v03"]["reason"].values()), obj["v03"]["pairs"]*8)
        self.assertEqual(obj["cost"]["inference_requests"]+obj["cost"]["reused"],
                         sum(v["requests"]["logical"] for v in obj["timing"].values()))
        self.assertEqual(ed.digest(packed(obj)+b"\n"), ed.sha(report))


if __name__ == "__main__":
    unittest.main()
