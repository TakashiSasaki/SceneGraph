"""Exercise the compact order replay and make failures visible without altering any archive."""
import contextlib
from copy import deepcopy
import io
import unittest
from unittest.mock import patch

import check_order as audit


class OrderReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = audit.load_source()
        cls.info = audit.read(audit.ORDER / "reports/main/summary.json")
        cls.rows, cls.calls = audit.panel_files("main", cls.info)
        cls.gts = audit.unique(cls.source[1], "id")

    def test_recovery_and_reuse_are_separate(self):
        with contextlib.redirect_stdout(io.StringIO()):
            main = audit.score("main", self.source)
            dino = audit.score("dino", self.source)
        self.assertEqual((len(main), len(dino), len(main & dino), len(main | dino)),
                         (4372, 8869, 1667, 11574))

    def test_wrong_index_fingerprint(self):
        with self.assertRaisesRegex(ValueError, "changed main/index"):
            audit.panel_files("main", dict(self.info, index_sha256="0" * 64))

    def test_origin_cannot_diverge(self):
        tid = next(k for k, v in self.calls.items() if v["state"] == "reused")
        origin = self.calls[tid]["origin"]
        data = {k: deepcopy(self.calls[k]) for k in (origin, tid)}
        data[tid]["trials"][0]["seconds"] += 1
        with self.assertRaisesRegex(ValueError, "inconsistent attempt"):
            audit.invocation_counts(data, set(data))

    def test_missing_index_entry(self):
        with self.assertRaisesRegex(ValueError, "different set"):
            audit.invocation_counts({}, {"absent"})

    def rescore(self, row, view):
        i = row["image"]
        return audit.after(self.gts[i], self.source[3][i]["pools"], audit.plan.SCOPES[row["condition"]],
                           view, set(row["first"]["requests"]))

    def test_unavailable_description_stays_in_denominator(self):
        missing = [r for r in self.rows if not r["first"]["graph"]]
        self.assertEqual(len(missing), 1)
        result = self.rescore(missing[0], missing[0]["first"])
        self.assertEqual(result["state"], "upstream_failed")
        self.assertTrue(result["both"])
        self.assertFalse(result["empty"] or result["hit"])

    def test_wrong_direction_detected_from_edges_even_if_saved_score_unchanged(self):
        row = next(r for r in self.rows if r["condition"] == "A-OQ-PQ"
                   and r["first"]["score"]["hit"] and not r["first"]["score"]["reverse"])
        view = deepcopy(row["first"])
        for edge in view["graph"]["edges"]:
            edge["subject_id"], edge["object_id"] = edge["object_id"], edge["subject_id"]
        with self.assertRaisesRegex(ValueError, "different prediction score"):
            self.rescore(row, view)

    def test_unknown_candidate(self):
        row = next(r for r in self.rows if r["condition"] == "A-OG-PG" and r["first"]["score"]["e"])
        view = deepcopy(row["first"])
        view["graph"]["edges"][0]["subject_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "invalid endpoints"):
            self.rescore(row, view)

    def test_repeated_pair_even_if_row_count_same(self):
        rows = [self.rows[0], *self.rows[:-1]]
        with patch.object(audit, "panel_files", return_value=(rows, self.calls)):
            with self.assertRaisesRegex(ValueError, "unregistered row"):
                audit.score("main", self.source)


if __name__ == "__main__":
    unittest.main()
