"""Only synthetic results from the existing child scoring fixture."""
import copy
import sys
import unittest
from unittest.mock import patch

import extension_tables as ext

# The fixture imports test_extensions.py by basename. Keep the identically
# named namespace package usable for the independent registration checks.
with patch.object(sys,"path",sys.path.copy()), patch.dict(sys.modules):
    sys.modules.pop("test_extensions",None)
    sys.path.insert(0,str(ext.EXP/"selected_scoring"))
    import test_scope as ts


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ts.Cohorts().evaluate()
        cls.groups = {t["id"]:t["group"] for t in ts.TARGETS}

    def evaluate(self,version="first",mutate=None):
        data = self.data[version]
        child = copy.deepcopy(data) if mutate else data
        if mutate:
            mutate(child)
        with patch.object(ts.ec,"REPS",40):
            return ext.replay(version,child,data["core_controls"],self.groups,ts.SAMPLE)

    def test_both_views(self):
        for view,hits in (("first",18),("selected",19)):
            rows,pairs = self.evaluate(view)
            self.assertEqual((len(rows),len(pairs)),(52,100))
            by_code = {r["condition"]:r for r in rows}
            self.assertEqual(by_code["V03"]["score"],hits)
            self.assertEqual(by_code["V03"]["images"],20)
            self.assertEqual(by_code["V00-shared-D"]["metric"],"both_endpoints")
            self.assertEqual(by_code["V00-shared-D"]["edges"],"-")
            tiles = by_code["D07-full-tiles"]
            self.assertEqual((tiles["non_ok"],tiles["normal_empty"],tiles["score"]),(1,1,58))
            contrast = next(r for r in pairs if r["other"]=="D07-full-tiles")
            self.assertEqual((contrast["images"],contrast["lost"],contrast["net"]),(60,2,-2))

    def test_wrong_population(self):
        with self.assertRaisesRegex(ValueError,"wrong panel"):
            self.evaluate(mutate=lambda v:v["phrase"]["rows"]["V03"][0].update(id=ts.IDS[0]))

    def test_unmatched_pairs(self):
        with self.assertRaisesRegex(ValueError,"unmatched pairs"):
            self.evaluate(mutate=lambda v:v["phrase"]["rows"]["V03"][0].update(sampled_pairs=0))

    def test_parent_drift(self):
        with self.assertRaisesRegex(ValueError,"parent drift"):
            self.evaluate(mutate=lambda v:v["core_controls"]["A-D-PG"][1].update(e=2))

    def test_false_precision(self):
        with self.assertRaisesRegex(ValueError,"paired replay"):
            self.evaluate(mutate=lambda v:v["comparisons"][0].update(delta_ci95=[1.0,1.0]))
