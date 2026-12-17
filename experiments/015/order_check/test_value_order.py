import unittest
import value_order as v


class ValueOrder(unittest.TestCase):
    def test_same_letters_are_opposite(self):
        a = v.unpack('{"edges":[{"object_id":"B","predicate":"on","subject_id":"A"}]}',v.PREVIOUS)
        b = v.unpack('{"edges":[{"subject_id":"B","predicate":"on","object_id":"A"}]}',v.CURRENT)
        self.assertEqual(v.compare(a,b),"identical_reversal")
        self.assertEqual(v.compare(a,[["A","on","B"]]),"semantic_same")
        self.assertEqual(v.compare(a,[["A","holding","B"]]),"different_predicates_or_count")

    def test_empty_self_and_multiple_edges(self):
        self.assertEqual(v.compare([],[]),"empty")
        self.assertEqual(v.compare([],[["A","on","B"]]),"added")
        x = [["A","on","A"]]
        self.assertEqual(v.compare(x,x),"identical_self")
        y = x+[["B","on","A"]]
        self.assertEqual(v.compare(y,y),"identical_reversal")

    def test_reordered_keys_fail(self):
        with self.assertRaises(ValueError):
            v.unpack('{"edges":[{"subject_id":"A","predicate":"on","object_id":"B"}]}',v.PREVIOUS)

    def test_aliases_counted_once_per_unique_attempt(self):
        xs = [dict(task=m+n,trial=m,model=m,image="1",change="empty",before=[],after=[])
              for m in "QG" for n in "12"]
        self.assertEqual([r["calls"] for r in v.summary(xs)], [2,1,2,1])
        xs[0]["after"] = [["B","on","A"]]
        with self.assertRaises(ValueError):
            v.summary(xs)
