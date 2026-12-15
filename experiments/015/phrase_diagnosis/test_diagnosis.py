"""CPU tests, including frozen dev40 cases. No model or independent data."""
from itertools import combinations
import unittest

import rank
import score


def make_graph():
    nodes = [
        dict(id="a", label="person", bbox=[.1, .1, .8, 1.], score=.90),
        dict(id="b", label="hat", bbox=[.4, .1, .5, .2], score=.70),
        dict(id="c", label="hat", bbox=[.4, .8, .5, .9], score=.80),
        dict(id="d", label="dog", bbox=[.41, .81, .51, .91], score=.95),
        dict(id="e", label="dog", bbox=[.43, .71, .5, .8], score=.50)]
    rules = rank.dx.rules(nodes)
    order, pairs = rank.order("image", nodes, rules)
    return nodes, order, pairs


class Selection(unittest.TestCase):
    def test_hash_and_sort(self):
        nodes, order, pairs = make_graph()
        self.assertEqual(len(pairs), 10)
        self.assertEqual(order["hash"][:6], [rank.key(a["id"], b["id"])
                                           for a,b in rank.dx.fixed_pairs("image", nodes)])
        for result in order.values():
            self.assertEqual(set(result), set(pairs))
            self.assertEqual(len(result), len(pairs))
        self.assertEqual(order["spatial"][0], "a:b")
        self.assertEqual(order["score"][0], "a:d")
        self.assertEqual(order["center"][0], "c:d")
        self.assertEqual(order["neighbor"][0], "c:d")
        self.assertFalse(any(pairs[k]["same"] for k in order["different"][:8]))

    def test_chance_with_multiple_pairs_and_small_sets(self):
        cases = list(combinations(range(5), 3))
        expected = sum(bool({0,1} & set(s)) for s in cases) / len(cases)
        self.assertAlmostEqual(score.chance(5, 2, 3), expected)
        self.assertEqual(score.chance(0, 0, 6), 0)
        self.assertEqual(score.chance(3, 1, 6), 1)
        det = dict(subject=dict(matches=["a", "b"]), object=dict(matches=["a", "c"]))
        self.assertEqual(score.possible(det), {"a:b", "a:c", "b:c"})

    def test_direction_and_relaxed_rule(self):
        det = dict(subject=dict(matches=["p"]), object=dict(matches=["b"]))
        gt = dict(predicate="on", object=dict(label="bicycle"))
        result = score.assess_edges(gt, det, [dict(subject_id="p", object_id="b", predicate="riding"),
                                              dict(subject_id="b", object_id="p", predicate="on")])
        self.assertEqual((result["hit"], result["reverse"], result["relaxed"]), (0,1,1))
        gt["predicate"] = "holding"
        self.assertEqual(score.assess_edges(gt, det, [dict(subject_id="p", object_id="b",
                                                        predicate="riding")])["relaxed"], 0)

    def test_distinct_assignment_count(self):
        r = dict(key="k", query="q", score=.3, best_count=1, raw_sha256="s", status="matched",
                 eligible=[[dict(index=0, score=.4), dict(index=1, score=.3)],
                           [dict(index=0, score=.3)]])
        self.assertEqual(rank.small(r)["alternatives"], 1)
        with self.assertRaises(ValueError):
            rank.small(dict(r, best_count=2))


class Development(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.rows = rank.load()
        prior = rank.read(score.REFERENCE)
        spec = rank.read(rank.RUN/"manifest.json")["config"]
        if spec["phase"] != "dev40":
            raise ValueError("only development")
        gts, _ = score.core.targets(score.SimpleNamespace(config=spec))
        cls.targets = []
        for row, gt, original, base in zip(cls.rows, gts, prior["v03"]["rows"], prior["rows"]["D00"], strict=True):
            _, detail = score.prepare(row, gt, original, base)
            cls.targets.extend(detail)

    def test_common_and_unseen(self):
        by_arm = {a: score.comparison(self.rows, a, 6) for a in rank.RANKS}
        self.assertEqual(by_arm["hash"]["target_images"], 3)
        self.assertEqual(by_arm["hash"]["V03_upper"], 0)
        self.assertEqual(by_arm["score"]["target_images"], 15)
        self.assertEqual(by_arm["spatial"]["target_images"], 22)
        self.assertEqual(by_arm["spatial"]["V03_upper"], 21)
        for r in by_arm.values():
            self.assertEqual(r["logical"], 2400)
            self.assertEqual(r["target_images"], 3+r["gain"]-r["loss"])
            self.assertEqual(r["V03_observed"], 0)
        self.assertEqual(score.comparison(self.rows, "hash", "all")["V03_upper"], 25)

    def test_actual_target_reasons(self):
        a, b, c = self.targets
        self.assertLess(a["reverse_gap"], 0)
        self.assertEqual(a["reverse_decision"]["reason"], "accepted")
        self.assertLess(b["noun_gap"], 0)
        self.assertEqual(c["reverse"]["alternatives"], 39)
        self.assertLess(c["forward"]["score"], .30)
        self.assertTrue(all(v["decision"]["reason"] != "accepted" for v in self.targets))

    def test_reject_mutated_source(self):
        row = self.rows[0]
        prior = rank.read(score.REFERENCE)
        corrupted = dict(prior["v03"]["rows"][0], hit=True)
        with self.assertRaisesRegex(ValueError, "score differs"):
            score.prepare(row.copy(), row["gt"], corrupted, prior["rows"]["D00"][0])


if __name__ == "__main__":
    unittest.main()
