import json
import unittest
from signals import detect


def triples(indices):
    return '{"edges":[' + ','.join(json.dumps(dict(subject_id=a, predicate="inside", object_id=b))
                                  for a, b in indices)


class PrefixTests(unittest.TestCase):
    def test_boundaries(self):
        text = '"x' + "abc" * 200
        self.assertEqual(detect(text), dict(len128=129, len256=257, len512=513, exact128=130,
                                            exact256=258, exact512=514, early=130, main=258, strict=514))

    def test_requires_four_full_cycles(self):
        raw = '"' + ("a" * 78 + "b") * 4
        self.assertNotIn("early", detect(raw[:-1]))
        self.assertEqual(detect(raw)["main"], 317)
        self.assertEqual(detect(raw)["early"], 317)

    def test_protect_boundaries(self):
        self.assertFalse(detect("x" * 1024))
        self.assertFalse(detect(json.dumps(["abc" * 42] * 30)))
        self.assertNotIn("main", detect(json.dumps(['a' * 220, 'a' * 220])))
        self.assertNotIn("edge4", detect(triples([("a", "b"), ("b", "a")] * 3)))

    def test_delimiters_and_word_overlap(self):
        value = '"' + "A_a_" * 6 + "A"
        self.assertNotIn("words10", detect(value))
        self.assertEqual(detect(value + '"')["words10"], len(value) + 1)
        self.assertNotIn("words10", detect('"' + "a_" * 6 + '", "' + "a_" * 7 + '"'))

    def test_edges(self):
        pairs = [("a", "b"), ("b", "a")] * 20
        text = triples(pairs)
        for n in (4, 8, 16):
            stop = len(triples(pairs[:2*n-1]))
            rule = "edge" + str(n)
            self.assertNotIn(rule, detect(text[:stop-1]))
            self.assertEqual(detect(text)[rule], stop)
        self.assertEqual(detect(text)["main"], len(triples(pairs[:15])))

    def test_online(self):
        for text in ('{"label":"' + r'a\"b\\c' * 44 + '"}', '"' + 'p_' * 25 + '\\',
                     triples([("A", "B")] * 9), '"' + "a" * 127 + '\\' + '"x'):
            flags = detect(text)
            for k in range(len(text) + 1):
                self.assertEqual(detect(text[:k]), {r: i for r, i in flags.items() if i <= k})


if __name__ == "__main__":
    unittest.main()
