"""Small counterexamples for tracking with missing, conflicting or ambiguous observations."""
from collections import Counter, defaultdict
import unittest

import rank_moves as m
import score_moves as s

LABEL = (0, "position_rgb", "none")
ANY = (2, "histogram", "none")


def features(gate=0, distance=.2, reading=0, conf=70):
    return (gate, .1, .75, distance, reading, conf)


class MoveTests(unittest.TestCase):
    def test_color_bins(self):
        dark = m.np.zeros((1, 2, 3), dtype=m.np.uint8)
        bright = dark + 255
        both = m.np.concatenate([dark, bright], axis=0)
        h = m.hist(dark)
        self.assertEqual(len(h), 512)
        self.assertAlmostEqual(float(h @ h), 1)
        self.assertAlmostEqual(float(h @ m.hist(bright)), 0)
        self.assertAlmostEqual(float(h @ m.hist(both)), .5**.5)
        self.assertEqual(m.hist(bright)[511], 1)

    def test_name_and_kind(self):
        for x in range(3):
            for y in range(3):
                result = m.score(features(gate=x), (y, "rgb", "none"))
                self.assertEqual(result, .75 if x <= y else None)
        self.assertAlmostEqual(m.score(features(), LABEL), .1+.35*.75)
        self.assertAlmostEqual(m.score(features(), (2,"combined","none")), .6*.75+.4*.2+.05*.1)

    def test_text(self):
        strict, bonus = (2,"histogram","strict"), (2,"histogram","bonus")
        self.assertIsNone(m.score(features(reading=-1), strict))
        self.assertEqual(m.score(features(reading=-1), bonus), .2)
        self.assertEqual(m.score(features(reading=0), strict), .2)
        self.assertEqual(m.score(features(reading=1,conf=69), bonus), .2)
        self.assertEqual(m.score(features(reading=1), bonus), .4)
        self.assertEqual(m.score(features(reading=1), strict), 2)

    def test_rank_and_ties(self):
        self.assertEqual(m.choose([]), [[],None,0])
        value = m.choose([(-.8,"y"),(-.1,"w"),(-.8,"x"),(-.3,"z")])
        self.assertEqual(value, [["x","y","z"],0,2])
        self.assertFalse(s.confident(value, value))
        self.assertFalse(s.confident([["x"],None,1],[["y"],.2,1]))
        self.assertTrue(s.confident([["x","u"],.03,1],[["y","v"],.2,1]))

    def test_nonmutual_and_unknown(self):
        vals = {("a","c"):features(distance=.92),("b","c"):features(distance=.98)}
        item = m.select(["a","b"], ["c"], vals, ANY)
        counts = defaultdict(Counter)
        s.suggestions(item, {"a":"z","c":"x"}, counts)
        self.assertEqual(counts["forward"], Counter(links=2, wrong=1, unknown=1))
        self.assertEqual(counts["mutual"], Counter(links=1, unknown=1))
        self.assertFalse(counts["margin"])
        pair = dict(left="a",right="c",status="matched")
        outcome = s.check_transition(pair,item,vals,ANY)
        self.assertEqual((outcome["first"],outcome["mutual"],outcome["margin"]),(1,0,0))

    def test_missing_and_rejected(self):
        vals = {("a","b"):features(gate=1)}
        item = m.select(["a"], ["b"], vals, LABEL)
        pair = dict(left="a",right="b",status="matched")
        outcome = s.check_transition(pair,item,vals,LABEL)
        self.assertEqual((outcome["visible"],outcome["matched"],outcome["eligible"],outcome["three"]),
                         (1,1,0,0))
        self.assertEqual(s.check_transition(dict(left=None,right="b",status="missing"), {}, {}, LABEL),
                         dict(visible=1))

    def test_controls_have_no_label_leak(self):
        self.assertEqual(len(set(m.POLICIES)),36)
        self.assertEqual(set(x[0] for x in m.POLICIES),set(s.GATES))
        eq = ("a", "b")
        vals = {eq:features()}
        item = m.select(["a"],["b"],vals,LABEL)
        invalid = {eq:features(gate=2)}
        with self.assertRaises(ValueError):
            s.check_transition(dict(left="a",right="b",status="matched"),item,invalid,LABEL)


if __name__ == "__main__":
    unittest.main()
