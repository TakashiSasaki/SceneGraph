import copy
from collections import Counter
import unittest

import summarize as s


class Audits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.specs, cls.ids, cls.sample, _ = s.inputs("dev40")
        cls.out, _ = s.analyze("dev40")

    def test_populations(self):
        self.assertEqual({k:len(v) for k,v in self.out.items()},
                         dict(images=80, conditions=432, detectors=108, contrasts=348, groups=1392, changes=688))
        for r in self.out["conditions"]:
            self.assertEqual(r["count"],{"all":40, "subset":8}.get(r["scope"],10))
            self.assertLessEqual(r["hit"],r["both"])
            self.assertEqual(r["hit"],r["forward_only"]+r["bidirectional"])
        self.assertEqual(Counter(r["category"] for r in self.out["images"] if r["view"]=="first"),
                         {"found":23,"reverse":6,"missing_endpoint":5,"no_relation":6})

    def test_leaves_no_cases_out(self):
        cases = Counter((v["view"],v["base"],v["other"],v["change"]) for v in self.out["changes"])
        for r in self.out["contrasts"]:
            self.assertEqual(r["gain"]-r["loss"],r["after"]-r["before"])
            if r["scope"]=="all":
                for tag in ("gain","loss"):
                    self.assertEqual(r[tag],cases[r["view"],r["base"],r["other"],tag])

    def test_detect_changed_inputs(self):
        for key, value in (("id","swapped"),("hit",False),("reverse",True)):
            view = copy.deepcopy(self.data["first"])
            row = next(x for rows in view["rows"].values() for x in rows if x["direction"]=="forward")
            row[key] = value
            with self.assertRaises(ValueError):
                s.validate(view, self.specs, self.ids, self.sample)

    def test_comparison_by_key(self):
        other = {"contrasts":list(reversed(self.out["contrasts"]))}
        result = list(s.comparison(self.out,other))
        self.assertEqual(len(result),174)
        self.assertTrue(all(r["dev_delta"]==r["test_delta"] for r in result))
        with self.assertRaises(ValueError):
            list(s.comparison(self.out, {"contrasts":[]}))

    def test_direction_priority(self):
        miss = dict(hit=False,reverse=False,both=False)
        wrong = dict(miss,both=True,reverse=True)
        self.assertEqual(s.coverage([miss,wrong]),"reverse")
        self.assertEqual(s.coverage([wrong,dict(wrong,hit=True)]),"found")


if __name__=="__main__":
    unittest.main()
