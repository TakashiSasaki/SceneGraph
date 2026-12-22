"""Unit checks for the direction and evidence of a parent selection."""
from copy import deepcopy
import sys
import unittest

import budget_groups as b


class SelectionTests(unittest.TestCase):
    def test_direction(self):
        primary, slots = b.indexes([(["child"], []), (["parent"], ["child"])])
        x = b.inspect("child", "parent", {"child"}, {"parent"}, primary, slots)
        self.assertEqual((x["both"], x["shown"], x["possible"], x["group"]), (1, 0, 0, 0))
        self.assertEqual(b.inspect("parent", "child", {"parent"}, {"child"}, primary, slots)["shown"], 1)

    def test_alternative_only(self):
        primary, slots = b.indexes([(["a", "b2"], []), (["b"], [])])
        x = b.inspect("a", "b", {"a"}, {"b", "b2"}, primary, slots)
        self.assertEqual((x["shown"], x["possible"], x["witness"]), (0, 1, "a/b2"))
        self.assertEqual(b.inspect(None, None, {"a"}, {"a"}, primary, slots)["possible"], 0)

    def test_bad_group(self):
        for invalid in ([([], [])], [(["x"], ["x"])], [(["x"], ["y"])],
                        [(["x"], []), (["x"], [])], [(list(range(13)), [])]):
            with self.assertRaises(ValueError):
                b.indexes(invalid)

    def test_existing(self):
        self.assertNotIn("tesserocr", sys.modules)
        self.assertTrue(b.holder(dict(label="storage box")))
        self.assertFalse(b.holder(dict(label="boxcar")))
        old = b.reference("Q", 2)
        key = (b.FRAME_IDS[0], "registered", "same")
        with self.assertRaisesRegex(ValueError, "inputs disagree"):
            b.cross_check(deepcopy(old), key, "altered", [])
        case = old[1][key + ("focus",)]
        altered = dict(parent=case["parent"], child="focus", typed_child_id="drift", typed_parent_id="-")
        with self.assertRaisesRegex(ValueError, "assignment drift"):
            b.cross_check(old, key, old[0][key], [altered])

    def test_missing_case_or_parent(self):
        with self.assertRaisesRegex(ValueError, "inconsistent endpoints"):
            b.inspect("a", "b", {"a"}, {"c"}, {"a": 0}, [{"a", "c"}])
        with self.assertRaisesRegex(ValueError, "unknown candidate"):
            b.indexes([(["a"], ["b"])])


if __name__ == "__main__":
    unittest.main()
