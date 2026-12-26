"""Controls for the stimulus, run pairing, malformed responses and failed-image denominators."""
from copy import deepcopy
import unittest

import compare_repetition as c


class Comparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scope = c.check_plan(False)["household"]
        cls.base = c.baseline("household")
        cls.changed = c.load(c.OUT/"household",cls.scope["run"],c.audit.REPEATS,
                            c.SAMPLES["household"][2],False)

    def test_paired(self):
        data = c.align(self.scope,self.base,self.changed)
        contrasts = list(c.comparisons(data,c.SAMPLES["household"][2]))
        self.assertEqual((len(data),len(contrasts)),(36,48))
        for p in contrasts:
            self.assertEqual(p["both"]+p["only_a"]+p["only_b"]+p["neither"],3)
        rec, = [r for r in contrasts if r["method"]=="R1-Q" and r["a"]=="brief" and
                r["b"]=="penalty" and r["metric"]=="nonempty"]
        self.assertEqual((rec["only_b"],rec["neither"]),(2,1))

    def test_unplanned_variant(self):
        key = ("R1-Q-penalty","y049_00000300")
        for field,value in [("repeat_penalty",1.0),("repeat_last_n",127),("temperature",.1)]:
            copy = deepcopy(self.changed)
            copy[key][0]["request"]["settings"][field] = value
            with self.assertRaises(ValueError):
                c.align(self.scope,self.base,copy)
        for field in ("prompt","image_sha256"):
            copy = deepcopy(self.changed)
            copy[key][0]["request"][field] += "1"
            with self.assertRaises(ValueError):
                c.align(self.scope,self.base,copy)

    def test_no_promotion(self):
        for outcome in ("invalid","truncated"):
            flags = c.indicators(dict(condition="R1-Q",outcome=outcome,nodes=3,edges=1))
            self.assertFalse(flags["ok"] or flags["nonempty"] or flags["has_edge"])
        self.assertNotIn("nonempty",c.indicators(dict(condition="R0-Q",outcome="ok")))
        self.assertFalse(c.indicators(dict(condition="R1-G",outcome="ok",nodes=0,edges=0))["nonempty"])

    def test_missing_or_extra(self):
        for extra in [False,True]:
            changed = self.changed.copy()
            if extra:
                changed["foreign","abc"] = next(iter(changed.values()))
            else:
                changed.popitem()
            with self.assertRaises((KeyError,ValueError)):
                c.align(self.scope,self.base,changed)

    def test_visible_edges(self):
        items = [dict(truth_id=k,parent=p,pixels=n) for k,p,n in (
            ("room",None,3),("shelf","room",1),("box","shelf",0),("book","box",1),("can","shelf",5))]
        self.assertEqual(c.visible_edges(items),2)
        for x in items:
            x["eligible"] = False
        self.assertEqual(c.visible_edges(items),2)

    def test_method_names(self):
        self.assertEqual(c.audit.model_of("R0-G-brief"),"G")
        self.assertEqual(c.audit.model_of("R6-withD-Q"),"Q")
        for bad in ("R0-G-new","R2-G","R3-Q-brief","R1-Q-penalty-brief"):
            with self.assertRaises(ValueError):
                c.audit.model_of(bad)


if __name__=="__main__":
    unittest.main()
