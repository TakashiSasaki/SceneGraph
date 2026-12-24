"""Offline tests for paired visible-item counts using the Git-only C02 reports."""
import copy
import unittest
from unittest.mock import patch

import check_items as audit


class Items(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.load()
        cls.groups = audit.group(cls.rows)

    def test_no_missing_references_or_double_counted_proposals(self):
        self.assertGreaterEqual(len(self.groups), 70)
        self.assertEqual(len(self.rows), 20*len(self.groups))
        for r in audit.pairs(self.groups):
            self.assertEqual(r["n"], r["both"]+r["gain"]+r["loss"]+r["neither"])
            self.assertEqual(r["dino"]-r["solo"], r["gain"]-r["loss"])
            self.assertEqual(r["view"] == "shared", r["layer"] == "pool")
            if r["threshold"] == "0.20":
                self.assertEqual(r["n"], 120)

    def test_item_gains_are_not_net_changes(self):
        d = {r["model"]: r for r in audit.pairs(self.groups)
             if r["threshold"] == "0.20" and r["layer"] == "pool" and r["measure"] == "typed"}
        for model, counts in [("G", (1, 8, 8, 1, 1, 5)), ("Q", (24, 8, 1, 17, 4, 3))]:
            fields = ("solo", "dino", "gain", "loss", "solo_seen", "dino_seen")
            self.assertEqual(tuple(d[model][k] for k in fields), counts)

    def test_not_counted_as_success_in_an_incomplete_graph(self):
        examples = [r for r in self.rows if not r["complete"] and r["generated_both"]]
        self.assertTrue(examples)
        self.assertFalse(any(r["scored_both"] or r["scored_hit"] for r in examples))

    def test_different_proposals_across_views(self):
        groups = copy.deepcopy(self.groups)
        block = next(v for k, v in groups.items() if k[-2:] == ("r5", "local"))
        next(iter(block.values()))["pool_typed"] ^= 1
        with self.assertRaisesRegex(ValueError, "different proposals"):
            list(audit.pairs(groups))

    def test_incomplete_roster(self):
        for rows in (self.rows[1:], self.rows + self.rows[:1]):
            with self.assertRaises(ValueError):
                audit.group(rows)

    def test_cannot_move_an_observation_to_another_frame(self):
        rows = copy.deepcopy(self.rows)
        row = next(r for r in rows if r["method"] == "r5")
        row["id"] = "wrong"
        with self.assertRaisesRegex(ValueError, "unpaired"):
            list(audit.pairs(audit.group(rows)))

    def test_reject_corruption(self):
        original = audit.sha
        with patch.object(audit, "sha", side_effect=lambda p: "changed" if p.name == "objects.jsonl.gz"
                          else original(p)):
            with self.assertRaisesRegex(ValueError, "objects.jsonl.gz"):
                audit.load()


if __name__ == "__main__":
    unittest.main()
