import unittest
from copy import deepcopy

import name_check as c


class Names(unittest.TestCase):
    def test_existing(self):
        for name in c.metric.ALIASES:
            for policy in c.POLICIES:
                self.assertIsNone(c.replace(name, policy))
        self.assertIsNone(c.replace("Keyboard", "head"))
        with self.assertRaises(ValueError):
            c.replace("a", "unexpected")

    def test_object_and_support(self):
        self.assertEqual([c.replace("keyboard on desk surface", p) for p in c.POLICIES],
                         [None, "keyboard", "keyboard", None])
        self.assertEqual(c.replace("blue plastic box with a bottle", "head"), "box")
        self.assertIsNone(c.replace("blue plastic box with a bottle", "cut"))
        self.assertEqual(c.replace("camera (blue) near a table", "head"), None)

    def test_no_substrings_or_ambiguous_guesses(self):
        for text in ["desk or table", "not a keyboard", "bottle without lid", "keyboard and box",
                     "boxed", "possibly a book", "box/shelf", "", "on the desk"]:
            self.assertIsNone(c.replace(text, "head"), text)
        self.assertEqual(c.replace("mouse with cable", "cut"), "mouse")

    def test_preserve_id_and_raw_text(self):
        node = dict(id="n1", bbox=[0,0,1,1], label="keyboard on desk surface", text="x")
        source = [dict(task="G/"+cap+"/p11", attempt=cap, nodes=[node]) for cap in ("12","24")]
        before = deepcopy(source)
        selected, edits = c.prepared("original", "head", source)
        self.assertEqual(before, source)
        self.assertEqual(selected[0], before[0])
        self.assertEqual(selected[1]["nodes"], [dict(node, label="keyboard")])
        self.assertEqual(len(edits), 1)
        self.assertEqual(edits[0]["before"], c.log.digest(node["label"].encode()))


if __name__ == "__main__":
    unittest.main()
