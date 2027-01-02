"""Regression checks for the direct/staged frame search index. No model or dataset required."""
import unittest

import frame_jobs as f


class FrameJobs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queue = {int(x["number"]): x for x in f.tsv(f.ROOT / "catalog/queue.tsv")}
        cls.rows = f.table(cls.queue)

    def available(self, *jobs):
        return {n for n, _, *_ in f.ready(self.rows, set(jobs))}

    def test_exact_search_coverage(self):
        actual = [r[k] + offset for r in self.rows
                  for k in ("direct_search", "global_search", "local_search") for offset in (0, 1)]
        expected = [n for n, v in self.queue.items() if v["script"] == "experiments/016/frame_one/assess.py"]
        self.assertEqual(sorted(actual), sorted(expected))

    def test_box_equal_and_shuffle(self):
        self.assertNotIn(762, self.available(462))
        self.assertTrue({762, 764} <= self.available(462, 482))
        self.assertNotIn(762, self.available(462, 482, 763))
        self.assertNotIn(844, self.available(462, 482))
        self.assertTrue({679, 844} <= self.available(462, 482, 678))
        self.assertNotIn(846, self.available(462, 482, 678))

    def test_completed_and_verified_stages(self):
        self.assertFalse({946, 948} & self.available(944))
        self.assertTrue({946, 948} <= self.available(944, 945))
        self.assertNotIn(946, self.available(944, 945, 946, 947))
        self.assertNotIn(948, self.available(944, 945, 948, 949))
        self.assertNotIn(1545, self.available(1543, 1544))
        self.assertTrue({1545, 1547} <= self.available(950, 951, 1543, 1544))

    def test_no_dino_or_cross_model_substitution(self):
        self.assertNotIn(844, self.available(462, 482, 512, 681))
        self.assertNotIn(948, self.available(938, 939))
        self.assertEqual(self.available(*self.queue), set())


if __name__ == "__main__":
    unittest.main()
