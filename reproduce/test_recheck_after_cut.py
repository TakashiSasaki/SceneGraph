"""Check source selection, independent denominators, and loss of unmatched items."""
from collections import Counter
import unittest

import recheck_after_cut as ac


class DINORecheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ac.pairs()

    def test_not_recorded_is_not_an_empty_candidate_list(self):
        groups = {(r["model"],r["direct"]):r for r in ac.summarize(self.data) if r["scope"]=="first"}
        for m in ("Q","G"):
            rows = [r for (model,_),r in groups.items() if model==m]
            self.assertEqual([sum(r[k] for r in rows) for k in ("frames","compared","calls")], [755,542,497])
            for r in rows:
                self.assertEqual(r["frames"],r["compared"]+r["absent"])
                self.assertEqual(r["compared"],r["no_candidates"]+r["calls"])

    def test_matched_failure_sets_have_little_overlap(self):
        sets = {m:{r["source"]:r for r in self.data if r["model"]==m and r["first"]
                   and r["direct"]=="truncated"} for m in "QG"}
        shared = sets["Q"].keys() & sets["G"].keys()
        self.assertEqual(Counter(sets["Q"][k]["route"] for k in shared),
                         {"absent":4,"reply":4,"no_candidates":2})
        self.assertTrue(all(sets["Q"][k]["pool"]==sets["G"][k]["pool"] for k in shared))

    def test_an_unusable_prediction_keeps_all_expected_items(self):
        rows = list(ac.diagram_rows(self.data))
        groups = {(v["model"],v["direct"]):v for v in ac.diagram_totals(rows,self.data)}
        for model in ("Q","G"):
            full = groups[model,"all"]
            self.assertEqual((full["frames"],full["visible_frames"],full["item_frames"]),(288,192,4656))
            self.assertEqual(full["low_hit"]-full["dino_hit"],full["low_gain"]-full["low_loss"])
        self.assertEqual(groups["G","all"]["unavailable"],296)
        self.assertEqual(groups["G","truncated"]["visible_frames"],9)
        self.assertEqual(groups["G","truncated"]["frames"],11)
        qhits = [r for r in rows if r["model"]=="Q" and r["direct"]=="truncated" and r["r3_hit"]]
        self.assertEqual({r["edge"] for r in qhits},{"parent_missing"})
        self.assertEqual(Counter(r["frame"] for r in qhits),{"s01_t2:00000000":2,"s03_t2:00000005":2})


if __name__=="__main__":
    unittest.main()
