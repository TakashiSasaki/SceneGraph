"""Deterministic CPU checks, with simulated detector and VLM responses."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import combinations as c
import detector
import graphs
import sg_log
import vision
from test_detector import stub_prediction


def node(ident, label, box):
    return dict(id=ident, uid=ident, label=label, bbox=box)


def source():
    path = Path("experiments/001/images/synthetic/synthetic_11.png")
    return dict(id="cpu", sha256=sg_log.sha(sg_log.ROOT / path), path=path.as_posix())


def save(j, tid, payload):
    j.plan(tid, "stub", "stub", "cpu")
    j.execute(tid, {"key": tid}, lambda folder: payload)


def seed(j):
    original = [node("n1", "person", [.10, .10, .5, .85]),
                node("n2", "hat", [.20, .10, .30, .24]),
                node("n3", "cup", [.70, .7, .86, .86])]
    other = [node("n1", "person", [.12, .10, .5, .85]),
             node("n2", "hat", [.21, .10, .30, .24]),
             node("n3", "bottle", [.70, .7, .86, .86])]
    for m in "QG":
        save(j, f"{m}/objects/cpu", {"nodes": original})
        save(j, f"{m}/joint/cpu", {"nodes": original})
    save(j, "D00/cpu", {"nodes": other})
    save(j, "D03/cpu", {"D03-020": {"status":"ok", "nodes":other}})
    save(j, "D07/cpu", {"D07-full-tiles": {"status":"ok", "nodes":other}})
    for i, q in enumerate(detector.QUERIES):
        save(j, f"D00/cpu/{i}", stub_prediction(c._read(source()), q))
    pools = graphs.pools(j, "cpu")
    for name, nodes in pools.items():
        if name.startswith("J") and "+" in name:
            continue
        for m in "QG":
            def store(tid):
                edges = [dict(subject_id=nodes[0]["uid"], predicate="wearing",
                              object_id=nodes[1]["uid"])]
                save(j, "graph/"+tid+"/cpu", dict(nodes=nodes, edges=edges, counts={},
                                                  issues=[], failed=[]))
            if name.startswith("J"):
                if name == "J"+m:
                    store("C-J"+m)
                    store(f"B-J{m}-P{m}")
            else:
                for mode in "FP":
                    store(f"A-{name.replace('+','')}-{mode}{m}")


class SimulatedVLM:
    calls = 0

    def __init__(self, m, folder):
        self.model = m

    def running(self):
        return contextlib.nullcontext(self)

    def call(self, folder, req, image, stage):
        self.__class__.calls += 1
        if stage == "classify":
            return {"data": {"label": "person"}}
        if stage == "resolve":
            return {"data": {"choice": "A"}}
        if stage == "class_names":
            return {"data": {"labels": ["person", "cup"]}}
        if stage == "objects":
            return {"nodes": [node("n1","cup",[.14,.14,.86,.86])]}
        if stage not in ("P", "F"):
            raise AssertionError(stage)
        ids = ["A", "B"] if stage == "P" else ["n1", "n2"]
        return {"data":{"edges":[dict(subject_id=ids[0],predicate="on",object_id=ids[1])]}}


class SimulatedD:
    environment = {"mock": True}

    def predict(self, raw, query, path):
        return stub_prediction(raw, query)


class TestCombinations(unittest.TestCase):
    def test_global_match_beats_greedy(self):
        # A can use either detection, B only D1. Pair cardinality takes priority.
        a = node("A", "cup", [.10, 0., .60, 1.])
        b = node("B", "cup", [.0, 0., .50, 1.])
        d1 = node("D1", "cup", [.10, 0., .60, 1.])
        d2 = node("D2", "cup", [.24, 0., .74, 1.])
        self.assertEqual(c.match([a,b], [d1,d2]), [(a,d2), (b,d1)])
        self.assertEqual(c.merge([a], [d1,d2])[0], [a, d2])
        self.assertEqual(c.alternate([a,b], [d1,d2], 2)[0], [a,d2])

    def test_budget_requires_isolated_timings(self):
        ids = list("abcdefgh")
        def row(code, seconds, cached=False):
            return dict(model="Q", condition_id=code, ids=ids, seconds=seconds,
                        isolated=True, includes_startup=True, includes_save=True, uses_cache=cached)
        result = c.budget3([row("A-OQ-PQ", 100), row("ok",120), row("slow",121),
                            row("cached", 100, True)], ids, "Q")
        self.assertEqual(result["within_20pct"], ["ok"])
        self.assertEqual(c.budget3([], ids, "Q")["status"], "missing_isolated_S3")

    def test_t03_missing_is_not_disagreement(self):
        a = node("A", "person", [0., 0., 1., 1.])
        b = node("B", "hat", [.5, 0., .7, .1])
        good = dict(nodes=[a,b], edges=[dict(subject_id="A",predicate="wearing",object_id="B")],
                    issues=[], failed=[], counts={})
        empty = dict(good, edges=[])
        result = c._resolve_disagreements(good, empty, good, good, "cpu")
        self.assertEqual(result["edges"], good["edges"])
        missing = c._resolve_disagreements(good, dict(empty, failed=["failed"]), good, good, "cpu")
        self.assertEqual(missing["edges"], [])
        self.assertEqual(missing["failed"], ["failed"])

    def test_full_lifecycle_and_restart(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(vision, "Server", SimulatedVLM), \
                patch.object(detector, "Detector", SimulatedD), contextlib.redirect_stdout(io.StringIO()):
            def perform(journal):
                c.local_d(journal, [source()])
                for m in "QG":
                    c.infer(journal, [source()], m, ["cpu"])
                c.assemble(journal, [source()], ["cpu"])

            root = Path(temp) / "trial"
            j = sg_log.Journal(root, "cpu")
            seed(j)
            perform(j)
            self.assertTrue(all(v.get("outcome") == "ok" for v in j.tasks.values()),
                            [(k, v.get("state")) for k,v in j.tasks.items() if v.get("outcome") != "ok"])
            for m in "QG":
                for family in ("H03","H04","H05","H06","H07","H08","H09","H10","H11","H12",
                               "T02","T03","BUD1","BUD2"):
                    for variant in c.EXTRAS[family].split():
                        graph = j.result(f"graph/{family}-{m}-{variant}/cpu")
                        self.assertEqual(graph["counts"]["e"], len(graph["edges"]))
                        ids = {a["uid"] for a in graph["nodes"]}
                        self.assertEqual(len(ids), len(graph["nodes"]))
                        for e in graph["edges"]:
                            self.assertTrue({e["subject_id"], e["object_id"]} <= ids)
            self.assertEqual(j.result("graph/H06-Q-select/cpu")["nodes"][2]["label"], "cup")
            self.assertEqual(j.result("graph/H06-Q-select-reverse/cpu")["nodes"][2]["label"], "bottle")
            self.assertEqual(j.result("graph/H11-G-S1-recheck/cpu")["counts"]["e"], 1)
            self.assertEqual(j.result("graph/V01-shared-D/cpu")["counts"]["e"], 2)
            self.assertTrue(j.result("consensus/T02-QGD/cpu")["intersection"])
            events, calls = j.seq, SimulatedVLM.calls
            restored = sg_log.Journal(root, "cpu")
            perform(restored)
            self.assertEqual((restored.seq, SimulatedVLM.calls), (events,calls))


if __name__ == "__main__":
    unittest.main()
