"""Job progress is based on confirmed catalog entries, never the number of checkpoints."""
import unittest

import remaining as r


class Remaining(unittest.TestCase):
    def test_active_snapshot(self):
        pending, info = r.load()
        self.assertEqual(info["completed"] + len(pending), 1854)
        for total in (info["inference"] + info["other"], sum(info["jobs"].values()),
                      sum(info["groups"].values())):
            self.assertEqual(total, len(pending))
        self.assertTrue(set(info["saved_pairs_in_open_jobs"]) <= pending.keys())

    def test_duplicate_changed_and_baseline(self):
        q = r.rows(r.ROOT / "catalog/queue.tsv")
        a = r.rows(r.HERE / "completed.tsv")[0]
        for invalid in ([a, a], [dict(a, command="different")], [q[42]]):
            with self.assertRaises(ValueError):
                r.ledger(q, invalid)

    def test_cumulative_snapshots(self):
        a = dict(number="944", planned_frames="4", new_frame_pairs="1", records_to_date="2", full="False")
        b = dict(a, new_frame_pairs="0", records_to_date="3")
        c = dict(a, new_frame_pairs="2", records_to_date="6")
        d = dict(a, records_to_date="8", full="True")
        plan = {944: 4}
        self.assertEqual({944: 3}, r.partial(plan, [a, b, c], plan))
        self.assertEqual({}, r.partial(plan, [a, b, c, d], {}))
        for bad in ([a, a], [a, b, c, d], [dict(c, planned_frames="5")]):
            with self.assertRaises(ValueError):
                r.partial(plan, bad, plan)

    def test_distinguish_verification(self):
        self.assertIn(r.task("016/stage_v2.py verify tum-k2-r5-Q-v2"), r.INFERENCE)
        self.assertNotIn(r.task("016/frame_stage/run_stage.py verify tum freiburg1_desk k2 Q"), r.INFERENCE)
        self.assertNotIn(r.task("016/frame_mix/run_mix.py verify tum freiburg1_desk shuffle G"), r.INFERENCE)


if __name__ == "__main__":
    unittest.main()
