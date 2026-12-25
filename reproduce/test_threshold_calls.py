"""Guard against hidden gaps, repeated calls and counting the same pool twice."""
from copy import deepcopy
import unittest
from threshold_calls import compute, initial, render, REPORT

FRAME = "r22_00000000"
OTHER = "r22_00000001"


def event(view, index="0"):
    return dict(run="trial", stage="relationships", state="finished", id=FRAME, attempt="attempt",
                task=f"r5-{view}/relationships/{index}/{FRAME}", reused_from=None, seconds=1.0, outcome="ok")


class R5Tests(unittest.TestCase):
    def setUp(self):
        self.pair = [event("global"), event("local")]

    def read(self, rows, size=12):
        return initial(rows, "trial", {FRAME: size, OTHER: 0})

    def test_empty_pool_is_not_a_missing_view(self):
        total, a, b, splits = self.read(self.pair)
        self.assertEqual((total, len(a), len(b), splits), (2, 1, 1, []))

    def test_missing_and_duplicate_groups(self):
        for rows in (self.pair[:1], self.pair*2, []):
            with self.assertRaises(ValueError):
                self.read(rows)
        with self.assertRaisesRegex(ValueError, "different views"):
            self.read(self.pair, 13)

    def test_split_is_not_a_second_initial_request(self):
        _, a, b, splits = self.read(self.pair+[event("global", "0.0"), event("global", "0.1")])
        self.assertEqual((len(a), len(b), len(splits)), (1, 1, 2))
        with self.assertRaisesRegex(ValueError, "unmatched split"):
            self.read(self.pair+[event("local", "0.1.1")])

    def test_detect_reuse_or_damaged_time(self):
        for change in (dict(reused_from="another"), dict(seconds=-1), dict(seconds=float("nan")),
                       dict(id=OTHER), dict(state="planned"), dict(attempt=None)):
            rows = deepcopy(self.pair)
            rows[0].update(change)
            with self.assertRaisesRegex(ValueError, "invalid R5"):
                self.read(rows)

    def test_full_measured_table(self):
        rows = compute()
        self.assertEqual(render(rows), REPORT.read_bytes())
        self.assertEqual(sum(r["first_calls"] for r in rows), 48568)
        self.assertEqual(sum(r["split_calls"] for r in rows), 786)
        for r in rows:
            self.assertEqual(r["global_ok"], r["both_ok"] + r["only_global_ok"])
            self.assertEqual(r["local_ok"], r["both_ok"] + r["only_local_ok"])
            n = r["both_ok"] + r["only_global_ok"] + r["only_local_ok"] + r["neither_ok"]
            self.assertEqual(2*n, r["first_calls"])


if __name__ == "__main__":
    unittest.main()
