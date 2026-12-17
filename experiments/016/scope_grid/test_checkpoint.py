"""Tests for C02 intermediate diagnostics. No inference."""
import unittest
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import checkpoint as ck


def case(*, missing=False, ambiguous=False, reverse=False, partial=False, unknown=False, lost=False):
    ref = dict(id="scene", scene="nested", medium="synthetic", complete=True, words=[], nodes={})
    nodes, edges = [], []
    for i, label in enumerate(("can", "box", "box")):
        key = "abc"[i]
        box = [.1 + .25*i, .1, .22 + .25*i, .3]
        ref["nodes"][key] = dict(id=key, category=label, parent="bc"[i] if i < 2 else None,
                                 relation="inside" if i < 2 else None, bbox=box, code=None, box_basis="mask")
        if not (lost and i == 0):
            nodes.append(dict(id=key+"1", label="?" if unknown and i == 0 else label, bbox=box))
    def edge(a, b):
        edges.append(dict(subject_id=a+"1", predicate="inside", object_id=b+"1"))
    if not missing and not lost:
        edge("b", "a") if reverse else edge("a", "b")
    edge("b", "c")
    if ambiguous:
        edge("b", "a")
    pool = dict(nodes=nodes, pre_merge=len(nodes), incomplete=[])
    final = dict(nodes=nodes, edges=edges, incomplete=[])
    if partial:
        final.update(_outcome="incomplete", incomplete=[dict(reason="graph_limit")])
    graph = dict(id=ref["id"], condition="test", nodes=[] if partial else nodes,
                 edges=[] if partial else edges, outcome=final.get("_outcome", "ok"))
    row = ck.score.metric.score(graph, ref, [])
    row.update(mode="r1-global")
    row["counts"].update(pooled=len(nodes), attempted_nodes=len(nodes))
    return row, ref, pool, final


class Diagnostics(unittest.TestCase):
    def test_two_inside(self):
        a = ck.examine(*case())
        self.assertEqual((a["counts"]["hits"], a["counts"]["links"], a["counts"]["two_typed"]), (2, 2, 1))
        b = ck.examine(*case(ambiguous=True))
        self.assertEqual(b["counts"]["two_box"], 0)
        self.assertEqual(b["counts"]["hits"], 2)
        self.assertEqual(b["counts"]["reverse"], 1)

    def test_reasons_and_denominator(self):
        for setting, reason in [("reverse","reverse_only"), ("unknown","no_type"), ("lost","no_position"),
                                ("partial","not_ready"), ("missing","absent_link")]:
            with self.subTest(setting=setting):
                c = ck.examine(*case(**{setting: True}))
                self.assertEqual(c["objects"][0]["reason"], reason)
                self.assertEqual(sum(c["counts"][k] for k in ck.FAILURES), 2)
                self.assertEqual(c["counts"]["two_typed"], 0)

    def test_incomplete_proposal_never_scores(self):
        row, ref, pool, final = case(partial=True)
        pool["incomplete"] = [dict(reason="limit_at_max_depth")]
        final["incomplete"] += pool["incomplete"]
        counts = ck.examine(row, ref, pool, final)["counts"]
        self.assertEqual([counts[x] for x in ("not_ready", "pool_incomplete", "graph_incomplete")], [2, 1, 1])
        self.assertEqual([counts[x] for x in ("box", "typed", "hits", "generated_box")], [0, 0, 0, 3])

    def test_wrong_output_rejected(self):
        inputs = case()
        inputs[0]["objects"][0]["typed"] = "wrong"
        with self.assertRaisesRegex(ValueError,"object drift"):
            ck.examine(*inputs)
        with self.assertRaisesRegex(ValueError,"cell"):
            ck.diagnostic(ck.TRIALS[0], None, [])

    def test_registration_checks_24_runs_without_pending_success(self):
        cfg = ck.score.register()
        self.assertEqual(sum(len(t.conditions) for t in ck.TRIALS), 72)
        self.assertEqual(len(cfg), 24)

    def test_receipt_hashes(self):
        with TemporaryDirectory() as tmp, patch.object(ck.score, "REPORTS", Path(tmp)):
            folder = Path(tmp)/"x"
            folder.mkdir()
            t = SimpleNamespace(name="x", conditions=["test"], folder=folder)
            def material(name):
                path = folder/name
                path.write_bytes(name.encode())
                return ck.s.sha(path)
            pin = {k:material(k) for k in ("manifest.json","predictions.jsonl","artifacts.jsonl",
                                          "tasks.jsonl","attempts.jsonl")}
            hashes = {k:material(k) for k in ("results.jsonl.gz","events.jsonl.gz")}
            receipt = dict(pin=pin, hashes=hashes, config=ck.s.digest({}), run="x", records=6, verified=True)
            (folder/"receipt.json").write_bytes(ck.s.packed(receipt))
            ck.check_receipt(t, {})
            (folder/"tasks.jsonl").write_text("changed")
            with self.assertRaisesRegex(ValueError,"changed run"):
                ck.check_receipt(t, {})
            material("tasks.jsonl")
            (folder/"events.jsonl.gz").write_bytes(b"")
            with self.assertRaisesRegex(ValueError,"report drift"):
                ck.check_receipt(t, {})


if __name__ == "__main__":
    unittest.main()
