import unittest
from linked_changes import difference


class ChoiceChange(unittest.TestCase):
    def setUp(self):
        self.m = {"n1": "n7", "n2": "n8", "n3": "n9"}
        self.a = dict(outcome="ok", subject="n1", link=["n1", "on", "n2"])
        self.b = dict(outcome="ok", subject="n7", link=["n7", "on", "n8"])

    def test_object_correspondence(self):
        self.assertEqual(difference(self.a, self.b, self.m), "unchanged")
        self.assertEqual(difference(self.a, self.b, {"n1":"n7"}), "unmapped")
        self.assertEqual(difference(self.a, self.a, self.m), "subject")
        self.assertEqual(difference(self.a, dict(self.b,link=["n7","on","n9"]), self.m), "partner")
        self.assertEqual(difference(self.a, dict(self.b,link=["n7","inside","n8"]), self.m), "predicate")

    def test_abstention(self):
        self.assertEqual(difference(self.a, dict(self.b,link=None), self.m), "withheld")
        self.assertEqual(difference(dict(self.a,link=None), self.b, self.m), "started")
        empty = dict(outcome="ok",subject=None,link=None)
        self.assertEqual(difference(empty, empty, self.m), "unchanged")
        self.assertEqual(difference(self.a, empty, {}), "unmapped")

    def test_invalid_outputs(self):
        bad = dict(outcome="invalid")
        self.assertEqual(difference(self.a, bad, self.m), "now_invalid")
        self.assertEqual(difference(bad, self.b, self.m), "now_valid")
        self.assertEqual(difference(bad, bad, self.m), "both_invalid")


if __name__ == "__main__":
    unittest.main()
