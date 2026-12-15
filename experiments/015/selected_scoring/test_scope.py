"""CPU-only checks of the existing test_extensions scorer. No independent data."""
from collections import defaultdict
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "test_extensions"), str(HERE.parent)]
import test_extensions as fixtures
from selection import PENDING, resolve, outputs
import score
import catalog
import evaluate_core as ec


IDS = [f"fixture{i:02d}" for i in range(60)]
SAMPLE = IDS[1::3]
TARGETS = [dict(fixtures.GT, id=k, group=f"group{n%4}") for n,k in enumerate(IDS)]
NODES = fixtures.ORIGINAL
EDGE = dict(subject_id="n1", predicate="wearing", object_id="n2")


class Fixture:
    """In-memory output views only. The existing integration suite checks the disk protocol."""
    run_id = "fixture"
    fp = "fixture"
    seq = 0
    config = {"phase": "fixture"}
    core = {c["condition_id"]:c for c in catalog.FIXED}

    def __init__(self, t02=False):
        decision = dict(PENDING, mode="pending_review", sample_ids=SAMPLE)
        if t02:
            decision.update(mode="reviewed", triple="T02")
        self.plan = resolve(decision, IDS, SAMPLE, "test")
        self.source = self
        self.history = defaultdict(list)
        self.local = {}
        for key in outputs(self.plan):
            fields = key.split("/")
            stage = fields[0] if len(fields) == 3 else "dino_postprocess"
            self.local[key] = dict(task_id=key, condition_id=fields[-2], stage=stage,
                                   unit_id=fields[-1], state="finished", outcome="ok",
                                   parent_task_ids=[], meta={})
        self.tasks = self.local
        # A failed detection remains in the denominator. A different one returns a valid empty set.
        self.local["D07/" + IDS[0]].update(state="upstream_failed")
        self.local["V03/" + SAMPLE[0]].update(state="upstream_failed")

    def status(self, key, first):
        if first and key == "V03/" + SAMPLE[1]:
            return "upstream_failed"
        t = self.local.get(key)
        if t and t["state"] != "finished":
            return t["state"]
        return "ok"

    def closure(self, roots):
        return set(roots)

    def result(self, key, first):
        if self.status(key, first) != "ok":
            return None
        kind, *rest = key.split("/")
        if kind == "D07":
            return {"D07-full-tiles": dict(nodes=[] if rest[0] == IDS[1] else NODES, status="ok")}
        if kind == "V03":
            return dict(edges=[EDGE], pairs=[dict(decisions=[])])
        if kind not in ("graph", "consensus"):
            return dict(nodes=NODES)
        code, ident = rest
        if code in self.core:
            source = self.core[code]["nodes"]
            pool = ec.pools(self, dict(fixtures.GT, id=ident), first)[0][source]
            return dict(nodes=pool, edges=[], issues=[], failed=[], verification=[])
        graph = dict(nodes=NODES, edges=[], issues=[], failed=[])
        if code.startswith("BUD1-"):
            graph.update(selection=dict(k=2, shortage=0), full=dict(graph, edges=[EDGE]))
        elif code.startswith("V00-"):
            graph.update(geometry=score.dx.rules(NODES)["V00"]["geometry"])
        elif code.startswith("T03-") and code.endswith("-noD"):
            a = dict(intersection=[], per_model_issues={}, failed=[])
            graph.update(full=a, pairs=a)
        elif kind == "consensus":
            graph.update(intersection=[], union=[EDGE], per_model_issues={})
        return graph


class Cohorts(unittest.TestCase):
    def evaluate(self, t02=False):
        # Keep the production comparison function, with fewer bootstrap draws on fake values.
        with patch.object(ec, "REPS", 40):
            report = score.evaluate(Fixture(t02), TARGETS)
        self.assertTrue(report["inventory"]["terminal"])
        for stage in ("first", "selected"):
            view = report[stage]
            for code, rows in view["rows"].items():
                expected = SAMPLE if code.startswith("T02-") else IDS
                self.assertEqual([r["id"] for r in rows], expected, code)
            for row in view["comparisons"]:
                self.assertEqual(row["images"], 20 if row["base"].startswith("T02-") else 60)
            for values in view["phrase"]["rows"].values():
                self.assertEqual([r["id"] for r in values], SAMPLE)
            self.assertTrue(all(len(values) == 60 for values in view["detector"]["rows"].values()))
            self.assertEqual(set(view["phrase"]["comparisons"]), {"V02", "V03", "V03_vs_V02"})
        return report

    def test_pending_60_and_20(self):
        data = self.evaluate()
        self.assertEqual(data["inventory"]["planned_outputs"], 2180)
        view = data["selected"]
        self.assertEqual(view["detector"]["summary"]["D07-full-tiles"]["hits"], 58)
        self.assertTrue(view["detector"]["rows"]["D07-full-tiles"][1]["normal_empty"])
        self.assertFalse(view["detector"]["rows"]["D07-full-tiles"][0]["normal_empty"])
        self.assertEqual(data["first"]["phrase"]["summary"]["V03"]["hits"], 18)
        self.assertEqual(view["phrase"]["summary"]["V03"]["hits"], 19)
        self.assertFalse(any(k.startswith("T02") for k in view["rows"]))
        for m in "QG":
            self.assertIn("T03-" + m + "-noD:F-agree", view["rows"])
            self.assertIn("H05-" + m + "-D-static", view["rows"])
            self.assertIn("H05-" + m + "-D-recrop", view["rows"])
            for variant in ("D","OM","OM-first","D-first"):
                code = f"BUD1-{m}-{variant}"
                self.assertEqual(view["conditions"][code]["hits"], 0)
                self.assertEqual(view["conditions"][code + ":F"]["hits"], 60)
        self.assertNotIn("hits", view["conditions"]["V00-shared-D"])

    def test_t02_replaces_t03(self):
        data = self.evaluate(True)
        self.assertEqual(data["inventory"]["planned_outputs"], 1940)
        view = data["selected"]
        self.assertFalse(any(k.startswith("T03") for k in view["rows"]))
        for order in ("QG", "GQ", "QGD", "GQD"):
            self.assertEqual(view["conditions"][f"T02-{order}:union"]["hits"], 20)
            self.assertEqual(view["conditions"][f"T02-{order}:intersection"]["hits"], 0)

    def test_reject_unscoped_and_unfinished(self):
        s = Fixture()
        s.local["V03/" + IDS[0]] = s.local["V03/" + SAMPLE[0]]
        with self.assertRaisesRegex(ValueError, "Out-of-scope"):
            score.audit(s)
        del s.local["V03/" + IDS[0]]
        s.local["D07/" + IDS[1]].update(state="running")
        with self.assertRaisesRegex(ValueError, "Complete scoped"):
            score.evaluate(s, TARGETS)
        with self.assertRaisesRegex(ValueError, "Target order"):
            score.evaluate(Fixture(), TARGETS[::-1])


if __name__ == "__main__":
    unittest.main()
