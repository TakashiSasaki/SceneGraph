import unittest
from unittest.mock import patch

import assess
import find
import replay
import repeat


class Rules(unittest.TestCase):
    def setUp(self):
        self.nodes = {
            "a": dict(t=90, clip="a", direct=None, score=.9, votes=[1, 2, None]),
            "b": dict(t=100, clip="a", direct=1, score=.8, votes=[1, 1, None]),
            "c": dict(t=1600, clip="a", direct=2, score=.7, votes=[1, 2, 2]),
            "d": dict(t=1700, clip="b", direct=1, score=.7, votes=[1, 1, 1]),
        }

    def test_only_name_can_cross_cutoff(self):
        r = replay.answer(self.nodes, [["a", "b"]], 90, "vote")
        self.assertEqual(r["hits"], {1: ["a"]})
        self.assertEqual(r["holds"]["a"]["support"], ["b"])
        self.assertEqual(replay.answer(self.nodes, [["a"]], 90, "vote")["hits"], {})
        self.assertEqual(replay.answer(self.nodes, [["a", "b"]], 89, "free")["hits"], {})

    def test_conflict_does_not_overwrite_acceptance(self):
        r = replay.answer(self.nodes, [["a", "b", "c"]], 1600, "free")
        self.assertEqual(r["holds"]["a"]["reason"], "conflict")
        self.assertEqual(r["hits"], {1: ["b"], 2: ["c"]})
        self.nodes["a"]["votes"] = [None, None, 2]
        r = replay.answer(self.nodes, [["a", "b"]], 90, "vote")
        self.assertEqual(r["holds"]["a"]["reason"], "no_vote")

    def test_same_frame_does_not_count_and_other_clip_cannot_help(self):
        self.nodes["a"].update(t=100, direct=1)
        self.assertIsNone(repeat.repeat(self.nodes, "b", 100, "review", 0))
        self.nodes["c"]["direct"] = 1
        self.assertIsNone(repeat.repeat(self.nodes, "b", 100, "review", 1500))
        self.nodes["c"]["t"] += 1
        self.assertEqual(repeat.repeat(self.nodes, "b", 100, "review", 1500), "c")
        self.assertIsNone(repeat.repeat(self.nodes, "b", 100, "prefix", 1500))
        self.assertIsNone(repeat.repeat(self.nodes, None, 100, "review", 1500))

    def test_misordered_or_foreign_frames_rejected(self):
        for frames in ((self.nodes["b"], self.nodes["a"]), (self.nodes["a"], self.nodes["d"])):
            with self.assertRaises(ValueError):
                replay.associations(frames)

    def test_scorer_rejects_a_later_location(self):
        with self.assertRaisesRegex(ValueError, "later location"):
            assess.measure(self.nodes, {}, {}, 99, 1, None, {"hits": {"1": ["b"]}})


class Saved(unittest.TestCase):
    def test_frozen_prefix_and_prior(self):
        clips, catalog, records = replay.load()
        cases, _ = assess.evaluate(clips, catalog, records)
        self.assertEqual(len(cases), 504)
        self.assertEqual(sum(r["unsafe"] for r in cases), 107)
        direct = assess.sum_rows(cases, "direct")
        self.assertEqual([direct[k] for k in ("positive", "exact", "unannotated", "end_exact", "end_outside")],
                         [120, 94, 26, 12, 4])
        review = assess.sum_rows(cases, "near-review-vote")
        self.assertEqual((review["exact"], review["future"], review["unannotated"]), (94, 2, 27))
        wide = assess.sum_rows(cases, "position-prefix-free")
        self.assertEqual((wide["exact"], wide["paired"]), (95, 94))
        for arm in replay.ARMS:
            if "review" not in arm:
                self.assertEqual(assess.sum_rows(cases, arm)["any_future"], 0)

    def test_query_is_independent_of_references(self):
        with patch.object(assess, "references", side_effect=AssertionError("reference accessed")):
            r = find.find("y049", 9967, "砂糖", "review-gap")
            self.assertEqual(r["last_candidate"]["ms"], 9967)
            self.assertEqual(r["corroboration"]["ms"], 41600)
            self.assertTrue(r["corroboration"]["later"])
            self.assertIsNone(r["physical_location"])
            self.assertIsNone(find.find("y049", 9967, "SUGAR BOX", "prefix-gap")["last_candidate"])
            self.assertIsNone(find.find("y049", 9966, "シュガー", "review-gap")["last_direct_name"])
            r = find.find("y049", 10000, "肉の缶詰", "review-gap")
            self.assertIsNone(r["last_candidate"])
            self.assertEqual(r["last_direct_name"]["ms"], 10000)
            self.assertEqual(replay.lookup("y059", 23233, "クラッカー", "near-review-vote")
                             ["last_candidate"]["naming"][0]["ms"], 23267)

    def test_support_rows(self):
        rows = repeat.freeze_repeat(False)
        self.assertEqual(len(rows), 504)
        self.assertTrue(all(not x["supports"]["prefix-gap"] or x["supports"]["review-gap"] for x in rows))


if __name__ == "__main__":
    unittest.main()
