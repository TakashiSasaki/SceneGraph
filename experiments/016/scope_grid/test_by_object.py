"""Controls for the difference between position-first and label-constrained matches."""
import unittest
import by_object as obj


class ItemTests(unittest.TestCase):
    def test_wrong_label_at_best_overlap(self):
        nodes = {k:dict(label=L, bbox=[0,0,1,1], id=k) for k,L in (("u","marker"),("v","bottle"))}
        ref = dict(category="bottle", parent="holder", pool=dict(box="u",typed="v",typed_both=True))
        counts = obj.observation(nodes,ref,"pool")["counts"]
        self.assertEqual((counts["position"],counts["fixed"],counts["typed"],counts["reassigned"]),(1,0,1,1))
        self.assertEqual((counts["paired"],counts["hit"],counts["unique"]),(1,0,0))

    def test_missing(self):
        ref = dict(category="can", parent="b", scored=dict(box=None,typed=None))
        self.assertEqual(obj.observation({},ref,"scored")["counts"],
                         dict(visible=1,position=0,fixed=0,typed=0,reassigned=0,parents=1,paired=0,hit=0,unique=0))

    def test_reject_unmatched_category(self):
        node = dict(id="a",label="box",bbox=[.1,.1,.6,.6])
        ref = dict(category="battery",parent="b",pool=dict(box="a",typed="a"))
        with self.assertRaisesRegex(ValueError,"class mismatch"):
            obj.observation({"a":node},ref,"pool")

    def test_alias_and_reverse(self):
        node = dict(id="b",label="container",bbox=[.1,.1,.6,.6])
        ref = dict(category="box",parent="c",scored=dict(box="b",typed="b",typed_both=True,
                                                         typed_hit=True,typed_unique=False))
        counts=obj.observation({"b":node},ref,"scored")["counts"]
        self.assertEqual((counts["fixed"],counts["typed"],counts["hit"],counts["unique"]),(1,1,1,0))


if __name__=="__main__":
    unittest.main()
