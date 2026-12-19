import unittest
from empty_labels import recover_labels, recover


def node(k, label, kind="item"):
    return dict(id=k, kind=kind, label=label, color="red", text="S3")


def link(a, b):
    return dict(subject_id=a, predicate="inside", object_id=b)


class TestRecovery(unittest.TestCase):
    def setUp(self):
        self.scope = [dict(node("a", "can"), bbox=[0, 0, .2, .3]), dict(
            node("b", "box", "container"), bbox=[0, 0, 1, 1])]
        self.a, self.b = node("a", ""), node("b", "crate", "container")

    def compare(self, *nodes):
        return recover_labels("G", self.scope, dict(nodes=list(nodes), edges=[link("a", "b")]))

    def test_empty_name_only(self):
        old, new, rescued = self.compare(self.a, self.b)
        self.assertEqual((len(old["nodes"]), old["edges"]), (1, []))
        self.assertEqual(rescued, {"a": "can"})
        self.assertEqual(new["nodes"][0]["text"], "S3")
        self.assertEqual(new["nodes"][1]["label"], "crate")
        self.assertEqual(new["edges"], [link("a", "b")])
        self.assertEqual(self.a["label"], "")

    def test_identical(self):
        _, new, rescued = self.compare(self.a, self.a, self.b)
        self.assertEqual(rescued, {"a": "can"})
        self.assertEqual(len(new["nodes"]), 2)

    def test_contradictory(self):
        for other in (dict(self.a, label="can"), dict(self.a, color="blue"), dict(self.a, text="")):
            old, new, rescued = self.compare(self.a, other, self.b)
            self.assertEqual((old, {}), (new, rescued))

    def test_block(self):
        for bad in (node("c", ""), node("a", "", "invalid")):
            _, new, rescued = self.compare(bad, self.b)
            self.assertEqual(rescued, {})
            self.assertEqual(new["edges"], [])
        self.scope[0]["label"] = "  "
        self.assertEqual(self.compare(self.a, self.b)[2], {})

    def test_conflicting_parents(self):
        g = dict(nodes=[node(k, "box") for k in "abc"], edges=[link("a", "b"), link("a", "c"), link("b", "c")])
        self.assertEqual(recover.unambiguous(g)["edges"], [link("b", "c")])


if __name__ == "__main__":
    unittest.main()
