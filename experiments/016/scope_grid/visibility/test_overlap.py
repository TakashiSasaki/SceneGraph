"""Fast, synthetic boundary and scoring checks for the extra visibility comparison."""
import unittest
import overlap as o


def node(i="a", label="can", bbox=(0,0,1,1), text=""):
    return dict(id=i, label=label, bbox=bbox, text=text)


def ref(i="r", category="can", parent=None, code=None):
    return dict(id=i, bbox=(0,0,1,1), category=category, parent=parent,
                relation="inside" if parent else None, code=code)


def single(nodes, level=.5):
    return o.assess(nodes, [], [ref()], level, True)["r"]


class TestVisibility(unittest.TestCase):
    def test_threshold_is_inclusive(self):
        n = node(bbox=(0,0,.5,1))
        self.assertEqual([single([n], q)["cause"] for q in (.3,.5,.7)], ["typed","typed","no_box"])

    def test_different_miss_causes(self):
        wrong = node("b","box")
        far = node(bbox=(0,0,.1,1))
        self.assertEqual(single([wrong])["cause"], "name")
        self.assertIsNone(single([wrong])["nearest_same"])
        self.assertEqual(single([wrong,far])["nearest_same"]["iou"], .1)
        self.assertEqual(single([far])["cause"], "no_box")
        self.assertEqual(o.assess([],[],[ref()],.5,False)["r"]["cause"], "incomplete")
        with self.assertRaises(ValueError):
            o.assess([wrong],[],[ref()],.5,False)

    def test_assignment_competition(self):
        results = o.assess([node()], [], [ref(), ref("s")], .5, True)
        self.assertCountEqual([r["cause"] for r in results.values()], ["typed", "shared"])

    def test_rematched_name_and_code(self):
        nodes = [node("x","box"),node("y","soda can",(0,0,.55,1),"M3")]
        rec = o.assess(nodes,[],[ref(code="M3")],.5,True)["r"]
        self.assertEqual(rec["position"]["id"],"x")
        self.assertEqual(rec["typed"]["id"],"y")
        self.assertTrue(rec["code_hit"])
        self.assertFalse(o.assess(nodes,[],[ref(code="M")],.5,True)["r"]["code_hit"])

    def test_parent_must_match(self):
        nodes = [node(),node("b","box")]
        refs = [ref(parent="s"), ref("s","box")]
        for src,dst,hit in [("a","b",True),("b","a",False)]:
            edges = [dict(subject_id=src,object_id=dst,predicate="inside")]
            r = o.assess(nodes,edges,refs,.5,True)["r"]
            self.assertEqual((r["paired"],r["hit"],r["reverse"]), (True,hit,not hit))
        with self.assertRaises(ValueError):
            o.assess(nodes[:1],edges,refs,.5,True)

    def test_class_count_includes_unknown(self):
        count = o.count_error([node("a","other-unknown"), node("b","can")], [ref(),ref("s")])
        self.assertEqual((count["total_abs"],count["class_abs"],count["found"]["unknown"]),(0,2,1))

    def test_verify_old_match_ids(self):
        x = dict(objects=[dict(id="r",pool=dict(box="a",typed="a"))])
        o.confirm(x,"pool",{"r":single([node()])})
        x["objects"][0]["pool"]["typed"] = "other"
        with self.assertRaises(ValueError):
            o.confirm(x,"pool",{"r":single([node()])})


if __name__ == "__main__":
    unittest.main()
