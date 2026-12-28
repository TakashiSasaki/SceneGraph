"""Test direct-reply checks on invented examples without loading model packages."""
import random
import re
import unittest

import direct_patterns as p
import direct_stops as d


def reference(s):
    tokens = list(re.finditer("[0-9]+", s))
    best = (0, 0, 0)
    for a, first in enumerate(tokens):
        if len(first[0]) > 9:
            continue
        lo = int(first[0])
        sep = []
        for b in range(a+1, len(tokens)):
            gap = s[tokens[b-1].end():tokens[b].start()]
            v = tokens[b][0]
            if len(v)>9 or int(v) != lo+b-a or not 1 <= len(gap) <= 16 or "\\" in gap:
                break
            sep.append(gap)
            if sep[2:] != sep[:-2]:
                break
            if b-a+1 >= 32 and b-a+1 > best[0]:
                best = b-a+1, lo, int(v)
    return best


def example(i, label="box", bbox=None):
    return dict(id=f"n{i}", label=label, bbox=bbox or [0,0,1000,1000], kind="container")


class Numbers(unittest.TestCase):
    def test_changing_numbers_do_not_require_identical_words(self):
        seq = "".join(str(i)+("(x) - " if i%2 else "(x) + ") for i in range(2,551))
        self.assertEqual(p.consecutive(seq), (549,2,550))
        self.assertEqual(p.consecutive("_".join(map(str,range(31)))), (0,0,0))
        self.assertEqual(p.consecutive("9"*10000), (0,0,0))

    def test_unclosed_scalar_and_no_cross_field_matching(self):
        s = "_".join(map(str,range(1,33)))
        self.assertEqual(p.numeric('{"label":"shelf_'+s, True)["counter"], 32)
        self.assertEqual(p.numeric('{"kind":"'+s, True)["counter"], 0)
        self.assertEqual(p.numeric('{"text":"' + s.replace("14_",'14","label":"'),True)["counter"],0)
        self.assertEqual(p.numeric('{"bbox":[' + ",".join(map(str,range(100))),True)["counter"],0)

    def test_comparison_to_exhaustive_search(self):
        rng = random.Random(2901)
        for _ in range(100):
            n = rng.randrange(5,90)
            i = rng.randrange(n)
            s = "".join(str(k) + ("/" if k==i else ("_" if k%2 else " + ")) for k in range(n))
            self.assertEqual(p.consecutive(s), reference(s))


class Geometry(unittest.TestCase):
    def test_static_duplicates_do_not_count_as_translation(self):
        self.assertEqual(p.translation([[1,3,20,50]]*8),0)
        boxes = [[0,i,50,i+25] for i in range(0,1400,100)]
        self.assertEqual(p.translation(boxes),14)
        rows = [example(i+1,bbox=b) for i,b in enumerate(boxes)]
        result = p.structure(rows, [], "Q")
        self.assertEqual((result["outside"], result["prefix_blocked"]), (4, 1))
        self.assertEqual(p.structure(rows[:8], [], "G")["prefix_blocked"],0)

    def test_completed_nodes_only(self):
        edges = [dict(subject_id="n1",object_id="n2"), dict(subject_id="n1",object_id="n3")]
        info = p.structure([example(1)], edges, "G")
        self.assertEqual((info["endpoints"],info["multi_parent"],info["prefix_blocked"]), (3,1,0))
        for nodes in ([example(1,"  ")],[example(1),example(1)],[example(97)],
                      [example(2,bbox=[20,0,20,20])]):
            self.assertEqual(p.structure(nodes, [], "Q")["prefix_blocked"],1)

    def test_stop_and_signal_counts_must_not_be_added(self):
        row = dict(edge8=1,node8=0,words10=0,fixed=1,old=1,wide=1,extra=0,
                   marked=1,outcome="truncated",boundary="context",spare=0,call_us=3)
        data = d.totals([row,dict(row,outcome="ok",boundary="stop"),
                         dict(row,outcome="invalid",boundary="stop")])
        self.assertEqual([data[k] for k in ("cut","context_cap","marked","ok_marked","invalid_marked")],
                         [1]*5)


if __name__ == "__main__":
    unittest.main()
