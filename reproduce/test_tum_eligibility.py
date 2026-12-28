"""Check the difference between upstream rejection and an empty candidate list."""
import unittest

from tum_eligibility import REFINE, aggregate, classify, route


class Routing(unittest.TestCase):
    def setUp(self):
        self.s = {"R2-D":("ok",4), "R1-Q":("truncated",0), "R1-G":("edges",12)}

    def test_a_failed_parent_does_not_disable_the_dino_branch(self):
        self.assertEqual(route("R3-Q",self.s), ("reply","ready",True))
        self.assertEqual(route("R4-G",self.s), ("reply","ready",False))
        for c in ("R4-Q","R6-noD-G","R6-withD-Q"):
            self.assertEqual(route(c,self.s), ("upstream_failed","truncated",False))

    def test_two_reasons_one_blocked_task(self):
        self.s["R1-G"] = ("invalid",0)
        self.assertEqual(route("R6-withD-G",self.s), ("upstream_failed","mixed",False))
        self.assertEqual(route("R4-G",self.s), ("upstream_failed","invalid",False))

    def test_empty_is_a_valid_input(self):
        self.s["R1-Q"] = self.s["R1-G"] = ("empty",0)
        self.assertEqual(route("R6-noD-G",self.s), ("no_candidates","empty",False))
        self.assertEqual(route("R6-withD-G",self.s), ("reply","ready",True))
        self.assertEqual(route("R4-Q",self.s), ("reply","ready",True))
        self.s["R2-D"] = ("ok",0)
        for c in REFINE:
            self.assertEqual(route(c,self.s), ("no_candidates","empty",False))

    def test_all_historical_routes_are_verified_against_distinct_tasks(self):
        data = classify(None)
        summary = [s for s in aggregate(data) if s["clip"]=="all"]
        self.assertEqual(len(summary),8)
        self.assertTrue(all(s["checked"]==288 for s in summary))
        self.assertEqual([sum(s[k] for s in summary) for k in
                          ("eligible","no_candidates","upstream_failed")], [1761,112,431])


if __name__ == "__main__":
    unittest.main()
