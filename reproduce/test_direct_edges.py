"""Synthetic edge-direction tests without any experiment files."""
import unittest

from direct_edges import classified, trace


class EdgeTests(unittest.TestCase):
    def setUp(self):
        self.child = dict(typed="bottle", matched="bottle2", predicate="inside", target="parent",
                          both=True, hit=False, reverse=False, box_edge=False)
        self.parent = dict(typed="box", matched="box")

    def test_reverse_and_wrong_predicate(self):
        self.child.update(reverse=True)
        result = classified(self.child, self.parent, {("box", "inside", "bottle"), ("bottle", "on", "box")})
        self.assertEqual((result["hits"], result["reverse"]), (0, 1))

    def test_position_and_type_have_different_assignments(self):
        self.child.update(box_edge=True)
        result = classified(self.child, self.parent, {("bottle2", "inside", "box")})
        self.assertEqual((result["hits"], result["position_hits"]), (0, 1))

    def test_missing_child(self):
        self.child.update(typed=None, both=False, matched=None)
        actual = classified(self.child, self.parent, set())
        self.assertFalse(any(actual.values()))

    def test_mismatch_fails(self):
        with self.assertRaisesRegex(ValueError, "differs"):
            classified(self.child, self.parent, {("bottle", "inside", "box")})
        self.child.update(hit=True)
        result = classified(self.child, self.parent, {("bottle", "inside", "box")})
        self.assertEqual((result["hits"], result["position_hits"]), (1, 0))

    def test_changed_id_is_not_proof_of_presentation(self):
        key = ("run", "mode", "image", "object")
        item = dict(subject="previous", target="box", leaf={"task": "call"})
        event = dict(trace={"typed": item}, counts={"typed_usable": 1})
        repeated = {("run", "call"): ("older", "original")}
        links = {("box", "on", "bottle")}
        result = trace(key, self.child, self.parent, links, event, repeated)
        self.assertEqual((result["same_pair"], result["usable_same_pair"]), (0, 0))
        self.assertEqual((result["outgoing"], result["incoming"]), ("-", "box/on"))
        self.assertEqual((result["first_run"], result["first_task"]), ("older", "original"))
        item["subject"] = "bottle"
        self.assertEqual(trace(key, self.child, self.parent, links, event, {})["usable_same_pair"], 1)
        event["counts"]["typed_usable"] = 0
        self.assertEqual(trace(key, self.child, self.parent, links, event, {})["usable_same_pair"], 0)


if __name__ == "__main__":
    unittest.main()
