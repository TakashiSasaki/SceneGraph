"""Adversarial toy examples for the parent option audit, with no external data."""
import unittest

from parent_options import measure, registered


class Options(unittest.TestCase):
    ids = {"can", "box", "bin"}
    matches = {"a": "can", "b": "box", "c": "bin"}
    parents = {"a": "b", "b": "c"}

    def evaluate(self, groups, matches=None, baseline=None):
        return measure(groups, self.ids, self.matches if matches is None else matches,
                       self.parents, {"a"}, baseline)

    def test_chain_can_span_groups(self):
        ids = set(range(13))
        groups = [([0], [1]), (list(range(1, 13)), [])]
        counts, sets = measure(groups, ids, {"a": 0, "b": 1, "c": 2}, self.parents, {"a"}, set())
        self.assertEqual(sets["chain"], {"a"})
        self.assertEqual(counts["item_gain"], 1)
        self.assertEqual(counts["helpers"], 1)

    def test_helper_child_does_not_choose_here(self):
        groups = [([0], []), (list(range(1, 13)), [0])]
        counts, sets = measure(groups, set(range(13)), {"a": 0, "b": 1, "c": 2},
                               self.parents, {"a"}, {"a", "b"})
        self.assertEqual(sets["both"], {"a", "b"})
        self.assertEqual(sets["shown"], {"b"})
        self.assertEqual(sets["loss"], {"a"})
        self.assertEqual(counts["item_chain"], 0)

    def test_same_image_distinct_matches(self):
        groups = [(["can", "box", "bin"], [])]
        with self.assertRaisesRegex(ValueError, "matches"):
            self.evaluate(groups, {"a": "box", "b": "box"})
        with self.assertRaisesRegex(ValueError, "matches"):
            self.evaluate(groups, {"a": "out_of_frame"})

    def test_empty_and_missing_parent(self):
        empty, _ = measure([], set(), {}, self.parents, {"a"})
        self.assertEqual((empty["calls"], empty["items"]), (0, 1))
        counts, _ = self.evaluate([(["can", "box", "bin"], [])], {"a": "can", "c": "bin"})
        self.assertEqual((counts["item_both"], counts["item_shown"]), (0, 0))

    def test_wrong_membership(self):
        for groups in [[(["can", "can", "box", "bin"], [])],
                       [(["can", "box"], ["bin"])],
                       [(["can", "box", "bin"], ["can"])],
                       [(["can", "box", "bin"], ["alien"])],
                       [(["can", "box"], []), (["can", "bin"], [])]]:
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                self.evaluate(groups)

    def test_limits(self):
        for groups in [[(list(range(13)), [])],
                       [([0], [1, 2, 3, 4]), (list(range(1, 13)), [])]]:
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                measure(groups, set(range(13)), {}, {}, set())

    def test_wrong_reference_image(self):
        frame = {"id": "01", "nodes": {
            "a": {"relation": "inside", "parent": "b", "category": "can"},
            "b": {"relation": None, "parent": None, "category": "box"}}}
        self.assertEqual(registered(frame, [{"image": "01", "items": ["a"]}]), ({"a"}, {"a": "b"}))
        with self.assertRaises(ValueError):
            registered(frame, [{"image": "02", "items": ["a"]}])
        with self.assertRaises(ValueError):
            registered(frame, [{"image": "01", "items": []}])


if __name__ == "__main__":
    unittest.main()
