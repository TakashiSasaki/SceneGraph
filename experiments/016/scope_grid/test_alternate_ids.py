import unittest
from alternate_ids import candidates, witnesses


class SensitivityTests(unittest.TestCase):
    def test_ambiguous_parent(self):
        initial = {"c":dict(shown=["c", "p2"])}
        leaf = {"c":dict(shown=["c", "p3"], valid=True, limited=False)}
        found = witnesses({"c"}, {"p1", "p2", "p3"}, "inside", initial, leaf,
                          {"c", "p3"}, {("c", "inside", "p3")})
        self.assertEqual(found["both"], ("c","p1"))
        self.assertEqual(found["initial"], ("c","p2"))
        self.assertEqual(found["linked"], ("c","p3"))

    def test_no_self(self):
        self.assertEqual(witnesses({"c"}, {"c"}, "on", {}, {}, set(), set()), {})

    def test_only_suitable_requests(self):
        req = {"c":dict(shown=["c", "p"], valid=True, limited=True)}
        w = witnesses({"c"}, {"p"}, "inside", req, req, {"c", "p"}, {("c","inside","p")})
        self.assertEqual(set(w), {"both", "initial", "leaf"})

    def test_threshold_and_label(self):
        nodes = [dict(id="a", label="container", bbox=[0, 0, 1, .5]),
                 dict(id="b", label="battery", bbox=[0,0,1,1]),
                 dict(id="c", label="container", bbox=[0,0,1,.49])]
        got = candidates(nodes, {"k":dict(bbox=[0,0,1,1],category="box")})
        self.assertEqual(got, {"box":{"k":{"a","b"}}, "typed":{"k":{"a"}}})


if __name__ == "__main__":
    unittest.main()
