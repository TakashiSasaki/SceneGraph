"""Tests for paired, frame-level agreement without using one arm as ground truth."""
from collections import defaultdict
import unittest

from requery_contrasts import agreement, flags, overlap, paired

ONE = dict(bbox=[0.,0.,.25,.25],parent_bbox=[0.,.25,.25,.5],predicate="on")
TWO = dict(bbox=[.5,.5,.75,.75],parent_bbox=[.5,.75,.75,1.],predicate="on")


class Contrasts(unittest.TestCase):
    def test_intersection(self):
        self.assertEqual(overlap(ONE["bbox"],ONE["bbox"]),1.)
        self.assertEqual(overlap(ONE["bbox"],TWO["bbox"]),0.)
        self.assertEqual(overlap(ONE["bbox"],[0,0,.5,.25]),.5)

    def test_same_pair_required(self):
        self.assertEqual(agreement([ONE],[ONE,TWO])["shared_relation"],1)
        other = dict(TWO,parent_bbox=ONE["parent_bbox"])
        self.assertEqual(agreement([ONE],[other,dict(ONE,predicate="inside")]),
                         dict(both_nonempty=1,shared_box=1,shared_relation=0))
        self.assertEqual(agreement([ONE],[dict(ONE,parent_bbox=None)])["shared_relation"],0)
        self.assertEqual(agreement([ONE],[])["both_nonempty"],0)

    def test_grid(self):
        a = dict(status="ok",observations=1,parents=1,parent_zero=0,time=1,attempt=1)
        b = dict(a,status="invalid",observations=0,parents=0,parent_zero=2,attempt=2)
        self.assertTrue(flags(b)["parent_zero"])
        self.assertFalse(flags(b)["parent"])
        records = {"a":{"a1":a},"b":{"a1":b}}
        d = defaultdict(list)
        d["a","a1"] = [ONE]
        result = list(paired("a","b",records,d))
        self.assertEqual(len(result),7)
        self.assertEqual(result[0]["only_a"],1)
        self.assertEqual(result[-1]["shared_box"],0)
        for case in ({"a2":b},{"a1":dict(b,time=2)},{"a1":dict(b,attempt=1)}):
            with self.assertRaises(ValueError):
                list(paired("a","b",dict(records,b=case),d))


if __name__=="__main__":
    unittest.main()
