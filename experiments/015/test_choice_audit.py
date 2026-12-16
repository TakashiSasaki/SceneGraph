"""Small invariants for the X06/X07 diagnosis. No model calls."""
import unittest

from choice_audit import classify_order, emitted, ec


class ChoiceTest(unittest.TestCase):
    def test_no_direction(self):
        for ans in ("none","uncertain","no"):
            self.assertFalse(emitted("z","a","on",ans))
        with self.assertRaises(ValueError):
            emitted("a","a","on","both")
        with self.assertRaises(ValueError):
            emitted("a","b","on","off_schema")

    def test_display_order_is_not_sorted(self):
        self.assertEqual("AB",classify_order("z","a",("z","a")))
        self.assertEqual("BA",classify_order("a","z",("z","a")))
        for pair in (("x","z"),("a","a")):
            with self.assertRaises(ValueError):
                classify_order(*pair,("a","a"))

    def test_binary_means_asked_direction(self):
        pos = emitted("a","z","on","yes")
        neg = emitted("z","a","on","yes")
        self.assertEqual(pos,emitted("z","a","on","reverse"))
        self.assertEqual(neg,emitted("z","a","on","forward"))
        self.assertEqual(pos|neg,emitted("z","a","on","both"))
        self.assertFalse(pos & neg)

    def test_same_nodes_opposite_predicate_not_conflict(self):
        words = {("z","holding","a"),("a","on","z")}
        self.assertFalse(any((b,p,a) in words for a,p,b in words))
        det = {"subject":{"matches":["a"]},"object":{"matches":["z"]}}
        edges = [dict(subject_id=a,predicate=p,object_id=b) for a,p,b in words]
        matches, rev, _, _ = ec.match({"predicate":"on"},det,edges)
        self.assertEqual(len(matches),1)
        self.assertFalse(rev)


if __name__=="__main__":
    unittest.main()
