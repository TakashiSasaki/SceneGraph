"""Tests for the frozen-ID, fixed-call layout projection."""
import unittest
import copy

import layouts as a
from test_parent_context import node


class LayoutTests(unittest.TestCase):
    def test_no_additional_calls_or_id_loss(self):
        for size in [0, 1, 12, 13, 23, 24, 25, 37, 88]:
            nodes = [node(str(i),[i/100,.05,i/100+.02,.4]) for i in range(size)]
            originals = copy.deepcopy(nodes)
            for order in a.ORDERS:
                gs = a.group_ids(nodes,order)
                self.assertEqual([len(g["primary"]) for g in gs],
                                 [12]*(size//12)+([size%12] if size%12 else []))
                self.assertCountEqual([n["id"] for n in nodes],[x for g in gs for x in g["primary"]])
            self.assertEqual(nodes,originals)

    def test_layers_defer_overlaps_and_keep_them(self):
        base = [node(str(i),[i/20,0.,(i+1)/20,.9]) for i in range(12)]
        alt = dict(base[0],id="copy",score=.91)
        gs = a.group_ids(base+[alt],"layers")
        self.assertIn("copy",gs[0]["primary"])
        self.assertEqual(["0"],gs[1]["primary"])

    def test_enclosure_excludes_self_peers_and_near_duplicates(self):
        c = node("child",[.1,.1,.3,.3])
        peer = node("peer",[.11,.11,.31,.31])
        inner = node("small",[.05,.05,.4,.4])
        outer = node("large",[0.,0.,1.,1.])
        partial = node("cut",[.2,.2,.75,.75])
        self.assertEqual(a.enclose([c,peer], [c]), [])
        self.assertEqual(a.enclose([c,peer,outer,inner,partial,dict(inner,id="z")], [c]), ["small"])

    def test_flexible_matches_exclude_reused_endpoint(self):
        groups = [dict(primary=["a","b"],extra={"none":[]})]
        pairs = [dict(both=False,child_ids=["a"],parent_ids=["a"]),
                 dict(both=False,child_ids=["a"],parent_ids=["a","b"])]
        self.assertEqual(a.score(groups,pairs,"none"),dict(fixed=[],flexible=[1],extra=0))

    def test_closest_axis_is_not_assumed_vertical(self):
        nodes = [node(str(i),[i/30,.1,(i+1)/30,.2]) for i in reversed(range(24))]
        self.assertEqual([n["id"] for n in a.layout(nodes,"split")[0]],[str(i) for i in range(12)])
