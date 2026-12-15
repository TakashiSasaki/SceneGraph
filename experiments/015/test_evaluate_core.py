"""No model calls. Create an independent synthetic journal in a temporary directory."""
import contextlib
from pathlib import Path
import tempfile
import unittest

import numpy as np

import evaluate_core as ec
import graphs as g
from catalog import catalog
from run_core import plan_sources
from sg_log import HERE, ROOT, Journal, digest, packed, sha, stream_rows, write


def edge(x, y, pred="holding"):
    return dict(subject_id=x, object_id=y, predicate=pred)


class Scoring(unittest.TestCase):
    def setUp(self):
        self.gt = dict(id="test", group="holding", predicate="holding",
                       subject=dict(label="person", bbox=[0, 0, .5, .9]),
                       object=dict(label="wine glass", bbox=[.5, 0, 1, .5]))
        self.nodes = [dict(self.gt["subject"], uid="a", label="man"),
                      dict(self.gt["object"], uid="b", label="glass"),
                      dict(self.gt["subject"], uid="c", bbox=[.6, 0, 1, .9]),
                      dict(self.gt["object"], uid="d", bbox=[0, .6, .5, 1])]

    def test_joint_match(self):
        d = ec.detect(self.gt, self.nodes)
        self.assertTrue(d["both"])
        self.assertFalse(ec.detect(self.gt, self.nodes, no_glass=True)["both"])
        hits, reverse, wrong, different = ec.match(self.gt, d,
            [edge("a", "d"), edge("c", "b"), edge("a", "b", "on"), edge("b", "a")])
        self.assertEqual((len(hits), len(reverse), wrong, different), (0, 1, 1, 2))
        self.assertTrue(ec.match(self.gt, d, [edge("a", "b", "holds")])[0])
        two = dict(self.gt, object=self.gt["subject"])
        self.assertFalse(ec.detect(two, self.nodes)["both"])
        self.assertFalse(ec.match(two, ec.detect(two, self.nodes), [edge("a", "a")])[0])
        self.assertTrue(ec.detect(two, self.nodes+[dict(self.nodes[0], uid="x")])["both"])

    def test_sensitivity(self):
        self.nodes[0].update(bbox=[0, 0, .25, .9])
        self.assertTrue(ec.detect(self.gt, self.nodes)["both"])
        self.assertFalse(ec.detect(self.gt, self.nodes, threshold=.7)["both"])
        self.gt["predicate"] = "on"
        edges = [edge("a", "b", "riding")]
        self.assertFalse(ec.match(self.gt, ec.detect(self.gt, self.nodes), edges, riding=True)[0])
        self.gt["object"]["label"] = self.nodes[1]["label"] = "horse"
        d = ec.detect(self.gt, self.nodes)
        self.assertFalse(ec.match(self.gt, d, edges)[0])
        self.assertTrue(ec.match(self.gt, d, edges, riding=True)[0])

    def test_stratified_pairing(self):
        a = [dict(id=str(i), group="A" if i < 2 else "B", state="ok", hit=False,
                  both=i != 0, e=0) for i in range(4)]
        b = [dict(r, hit=i < 2, both=True) for i, r in enumerate(a)]
        weights = ec.bootstrap_weights(a)
        np.testing.assert_array_equal(weights, ec.bootstrap_weights(a))
        np.testing.assert_array_equal(weights[:, :2].sum(axis=1), 2)
        diff = ec.compare(a, b, weights)
        self.assertEqual(diff["delta_ci95"], [.5, .5])
        self.assertEqual(diff["gains_new_coverage"], ["0"])
        self.assertEqual(diff["gains_already_covered"], ["1"])
        self.assertEqual(diff["other_common_rate"], 1/3)
        with self.assertRaises(ValueError):
            ec.compare(a, b[::-1], weights)
        b[1]["state"] = "running"
        self.assertIsNone(ec.compare(a, b, weights)["delta_ci95"])


def retry_once(answer):
    attempted = False

    def invoke(folder):
        nonlocal attempted
        if not attempted:
            attempted = True
            raise TimeoutError("synthetic timeout")
        return answer
    return invoke


def fixture(folder):
    r = next(stream_rows(HERE / "dataset/dev40.jsonl"))
    r["path"] = (HERE / "dataset" / r["path"]).resolve().relative_to(ROOT).as_posix()
    ident = r["id"]
    gt = next(x for x in stream_rows(HERE / "dataset/evaluation/dev40-annotations.jsonl") if x["id"] == ident)
    config = dict(sources=[r], conditions=list(catalog()), phase="smoke")
    fp = digest(config)
    write(folder / "manifest.json", dict(config=config, config_sha256=fp, run_id=folder.name))
    journal = Journal(folder, fp)
    plan_sources(journal, [r])
    journal.plan("D00/"+ident, "D00", "dino_postprocess", ident)
    nodes = [dict(gt["subject"], id="n1"), dict(gt["object"], id="n2"),
             dict(id="n3", label="hat", bbox=[0, .3, .1, .5])]
    answer = dict(nodes=nodes, data=dict(edges=[edge("n1", "n2", gt["predicate"])]), text="has a dog")
    for t in list(journal.tasks):
        if t.startswith("graph/"):
            continue
        reply = answer
        if t.startswith("G/description/"):
            reply = {"_outcome": "truncated"}
        if t.startswith("D00/"):
            reply = dict(nodes=nodes[:2])
        if t.startswith("G/objects/"):
            reply = dict(nodes=[nodes[0], nodes[2]])
        call = retry_once(reply) if t.startswith("G/joint") else lambda f: reply
        journal.execute(t, dict(key=t), call)

    for m in "QG":
        jobs, _ = g.expand(journal, r, m)
        for tid, (spec, group, method, _) in jobs.items():
            show = journal.tasks[tid]["meta"]["display"]
            by_label = {n["label"]: k for k, uid in show.items() for n in group if uid == n["uid"]}
            subject, obj = by_label.get(gt["subject"]["label"]), by_label.get(gt["object"]["label"])
            pair = set(show.values())
            edges = []
            if subject and obj:
                e = dict(edge(subject, obj, gt["predicate"]), quote="dog")
                edges = [e, e] if method == "F" else [e]
            data = dict(data=dict(edges=edges))
            if pair == {"OQ/n1", "OQ/n3"}:
                data = {"_outcome": "invalid"}
            if pair == {"OQ/n1", "OQ/n2"} and m == "Q":
                call = retry_once(data)
            else:
                call = lambda f: data
            journal.execute(tid, spec, call)
    with contextlib.redirect_stdout(None):
        g.assemble(journal, [r])
    return journal


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.path = Path(cls.temp.name) / "fixture"
        cls.j = fixture(cls.path)
        cls.report = ec.evaluate(cls.path)

    def test_complete(self):
        r = self.report
        self.assertTrue(r["complete"])
        self.assertEqual(len(r["first"]["conditions"]), 36)
        self.assertEqual(len([c for c in r["first"]["comparisons"]
                              if any(k.startswith("primary_") for k in c["labels"])]), 4)
        self.assertTrue(packed(r))
        d = r["first"]["detectors"]
        self.assertEqual((d["OG"]["both"], d["OG+D"]["both"], d["D"]["both"]), (0, 1, 1))
        self.assertEqual(d["OQ+D"]["suppressed"], 2)
        self.assertEqual(r["first"]["conditions"]["A-OGD-PG"]["hit_origin"], {"mixed": 1})
        diff = next(v for v in r["first"]["comparisons"]
                    if v["base"] == "A-OG-PG" and v["other"] == "A-OGD-PG")
        self.assertEqual((diff["delta"], diff["delta_ci95"]), (1, [1, 1]))
        self.assertEqual(len(diff["gains_new_coverage"]), 1)

    def test_recovered_failure(self):
        r = self.report
        a, b = r["first"]["conditions"], r["selected"]["conditions"]
        self.assertEqual(a["A-OQ-PQ"]["missing"], {"failed": 1, "invalid": 1})
        self.assertEqual(a["A-OQ-PQ"]["reasons"], {"target_missing": 1})
        self.assertEqual(b["A-OQ-PQ"]["missing_target"], 0)
        self.assertEqual(b["A-OQ-PQ"]["hits"], 1)
        self.assertEqual(a["C-VQ"]["target_verification"], {"missing": 1})
        self.assertEqual(b["C-VQ"]["hits"], 1)
        self.assertEqual(a["C-JG"]["states"], {"upstream_failed": 1})
        self.assertEqual(b["C-JG"]["hits"], 1)
        self.assertEqual(a["C-TG"]["states"], {"upstream_failed": 1})
        self.assertEqual(a["C-TG"]["both"], 0)
        self.assertEqual(a["A-OQ-FQ"]["hits"], 1)
        self.assertEqual(a["A-OQ-FQ"]["issues"], {"duplicate": 1})
        self.assertEqual(a["A-OQ-FQ"]["sensitivity_hits"]["reject_issue_response"], 0)
        self.assertEqual(r["cost"]["physical_run"]["retries"], 2)
        self.assertEqual(r["cost"]["conditions"]["A-OQ-PQ"]["committed_by_stage"]["P"], 3)
        self.assertEqual(r["cost"]["conditions"]["C-VQ"]["committed_by_stage"]["P"], 1)

    def test_readonly_and_incomplete_suffix(self):
        task_path = self.path / "tasks.jsonl"
        with task_path.open("ab") as f:
            f.write(b'{"incomplete":')
        before = {p: sha(p) for p in self.path.glob("*.jsonl")}
        self.assertEqual(ec.evaluate(self.path), self.report)
        self.assertEqual({p: sha(p) for p in before}, before)

    def test_checksum(self):
        snapshot = ec.Snapshot(self.path)
        tid = next(t for t in snapshot.tasks if t.startswith("graph/"))
        snapshot.artifacts[snapshot.tasks[tid]["response_artifact_id"]]["sha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "checksum"):
            snapshot.result(tid, False)


if __name__ == "__main__":
    unittest.main()
