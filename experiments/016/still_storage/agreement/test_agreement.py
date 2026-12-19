import unittest
from build import combine, orient, paired


def node(i, label):
    return dict(id=str(i), label=label, bbox=[0, 0, 0.5, 0.5], origin="R2-D")


def edge(a, b, p="inside"):
    return dict(subject_id=str(a), predicate=p, object_id=str(b))


class TestCombine(unittest.TestCase):
    def setUp(self):
        self.pool = [node(1, "can"), node(2, "box"), node(3, "bottle")]
        self.pair = {"Q": dict(outcome="ok", nodes=self.pool, edges=[edge(1, 2), edge(3, 2)]),
                     "G": dict(outcome="ok", nodes=[node(1, "CAN"), node(2, "basket")], edges=[edge(1, 2)])}

    def test_agree(self):
        _, nodes, edges = combine(self.pool, self.pair, "both", "G")
        self.assertEqual([x["label"] for x in nodes], ["CAN", "basket"])
        self.assertEqual(edges, [edge(1, 2)])

    def test_language(self):
        _, nodes, edges = combine(self.pool, self.pair, "label", "Q")
        self.assertEqual(nodes, self.pool[:1])
        self.assertEqual(edges, [])

    def test_reverse(self):
        self.assertEqual(orient([edge(1, 2), edge(2, 3, "left_of")], "reverse"),
                         [edge(2, 1), edge(2, 3, "left_of")])
        self.pair["G"]["edges"] = [edge(2, 1)]
        self.assertEqual(combine(self.pool, self.pair, "both", "Q")[2], [])

    def test_empty(self):
        self.pair["G"] = dict(outcome="ok", nodes=[], edges=[])
        self.assertEqual(combine(self.pool, self.pair, "both", "G"), ("ok", [], []))
        self.assertEqual(combine(self.pool, self.pair, "union", "G")[1], self.pool)

    def test_failure(self):
        self.pair["G"] = dict(outcome="invalid", nodes=[], edges=[])
        self.assertEqual(combine(self.pool, self.pair, "union", "Q"), ("incomplete", [], []))
        self.assertEqual(combine(self.pool, self.pair, "fallback", "G")[1], self.pool)
        self.pair["Q"] = dict(outcome="truncated", nodes=[], edges=[])
        self.assertEqual(combine(self.pool, self.pair, "fallback", "Q"), ("incomplete", [], []))

    def test_wrong_box(self):
        self.pair["G"]["nodes"][0]["bbox"][-1] = .9
        with self.assertRaises(ValueError):
            paired.indicators(self.pool, self.pair["Q"], self.pair["G"])


if __name__ == "__main__":
    unittest.main()
