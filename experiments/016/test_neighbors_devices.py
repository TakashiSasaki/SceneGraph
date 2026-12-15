import unittest

import devices
import render_neighbors as n


def node(key,x,y,name="book",score=.6):
    return dict(id=key,category=name,label=name,score=score,bbox=[x,y,x+.1,y+.2])


class TestNeighbors(unittest.TestCase):
    def setUp(self):
        self.nodes={r["id"]:r for r in (node("b",.1,.1),node("a",.3,.12),node("c",.15,.6))}
        self.rows={"X":(1,0),"Y":(1,1),"Z":(2,0)}

    def test_flat_vs_row(self):
        flat=n.neighbours(self.nodes,"flat","front")
        byrow=n.neighbours(self.nodes,"row","front")
        self.assertEqual(len(flat["pairs"]),2)
        self.assertEqual(byrow["pairs"],[["b","left_neighbour","a",1]])
        self.assertEqual(n.assess_nearby(flat,{"a":"Y","b":"X","c":"Z"},self.rows,set(self.rows))["counts"]["different_rows"],2)

    def test_no_reference_orientation(self):
        result=n.neighbours(self.nodes,"row","unknown")
        self.assertEqual(result["pairs"],[["a","next_to","b",1]])
        self.assertEqual(n.assess_nearby(result,{"a":"Y","b":"X"},self.rows,set(self.rows))["counts"]["ok"],1)

    def test_skipped_occluded_book(self):
        result=n.neighbours(self.nodes,"row","front")
        rows={"X":(1,0),"Y":(1,2),"W":(1,1)}
        m=n.assess_nearby(result,{"a":"Y","b":"X"},rows,{"X","Y"})["counts"]
        self.assertEqual((m["nonconsecutive"],m["eligible"],m["ok"]),(1,0,0))

    def test_direction(self):
        result=n.neighbours(self.nodes,"row","front")
        counts=n.assess_nearby(result,{"a":"X","b":"Y"},self.rows,set(self.rows))["counts"]
        self.assertEqual(counts["reversed"],1)
        self.assertEqual((counts["eligible"],counts["both_boxes"],counts["ok"]),(1,1,0))

    def test_duplicate_suppression(self):
        self.nodes["d"]=node("d",.10,.10,"box",.4)
        result=n.neighbours(self.nodes,"row_nms","front")
        self.assertEqual(result["pairs"],[["b","left_neighbour","a",1]])

    def test_relation_labels_and_unmatched(self):
        f=dict(inv={"item":dict(parent="table",relation="on"),"table":dict(parent=None)},boxes={"item":1,"table":1})
        m=n.assess_parent([["x","inside","t"],["t","on","z"]],{"x":"item","t":"table"},f)["counts"]
        self.assertEqual((m["eligible"],m["both_boxes"],m["ok"],m["unresolved"],m["wrong_relation"]),(1,1,0,1,1))


class TestDeviceComparison(unittest.TestCase):
    def test_coverage_before_iou(self):
        # L1 can match either right box, L2 must use R1.
        left=[node("l1",.1,.3),node("l2",.13,.3)]
        right=[node("r1",.1,.3),node("r2",.07,.3)]
        m=devices.pairs(left,right,.5)
        self.assertEqual({(p["cpu"],p["cuda"]) for p in m},{("l1","r2"),("l2","r1")})
        self.assertEqual(len(devices.pairs(left,right,.95)),1)

    def test_require_label_agreement(self):
        a=node("i",.1,.3)
        self.assertEqual(devices.pairs([a],[node("j",.1,.3,"box")],.5),[])
        self.assertEqual(devices.pairs([],[a],.5),[])


if __name__=="__main__":
    unittest.main()
