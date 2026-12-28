"""Matched interventions, checked against stored responses and negative controls."""
from collections import Counter
import unittest

import repetition_comparison as rc


class Counterfactuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,_ = rc.measure(False,False,False)

    def test_only_a_requested_change_is_made(self):
        original = {"prompt":"List items.", "schema":{"type":"object"},
                    "settings":dict(repeat_penalty=1.0,temperature=0,max_tokens=4096)}
        brief,penalty = [rc.change(original,k) for k in ("brief","penalty")]
        self.assertEqual([k for k in original if original[k]!=brief[k]],["prompt"])
        self.assertEqual([k for k in original if original[k]!=penalty[k]],["settings"])
        self.assertEqual(penalty["settings"],dict(original["settings"],repeat_last_n=128,repeat_penalty=1.1))
        self.assertNotIn("repeat_last_n",original["settings"])

    def test_same_three_tum_frames_and_two_ways_to_shorten(self):
        part = [r for r in self.rows if r["condition"]=="R1-Q" and r["sample"]=="tum"
                and r["base_status"]=="truncated"]
        self.assertEqual(len(part),12)
        self.assertEqual(len({r["source"] for r in part}),3)
        cut = [r for r in part if r["variant"] in ("base","brief")]
        self.assertEqual(len({r["body"] for r in cut}),1)
        self.assertTrue(all(r["boundary"]=="output" and r["last_edge"]=="n96 on n96"
                            and r["edge_run"]==37 and r["spare"]>0 for r in cut))
        penalized = [r for r in part if r["variant"]=="penalty"]
        self.assertEqual(sorted(r["output"] for r in penalized),[79,79,225])
        self.assertEqual(Counter(r["status"] for r in penalized),{"nodes":1,"empty":2})
        self.assertEqual(sum(r["edges"] for r in part if r["variant"]=="dino"),30)

    def test_completed_is_not_the_same_as_informative(self):
        sums = {(x["sample"],x["condition"],x["variant"]):x for x in rc.summarize(self.rows)}
        self.assertEqual(sums["tum","R1-G","base"]["invalid"],2)
        self.assertEqual(sums["tum","R1-G","penalty"]["invalid"],5)
        self.assertEqual(sums["all","R1-Q","penalty"]["has_edges"],0)
        self.assertEqual(sum(r["same_in_main"]==1 for r in self.rows),12)

    def test_no_arms_lost(self):
        self.assertEqual(len(self.rows),210)
        self.assertEqual(len({r["source"] for r in self.rows}),15)
        for row in rc.summarize(self.rows):
            self.assertEqual(row["originally_cut"],sum(row[k] for k in
                ("still_cut","now_invalid","now_empty","now_nodes_only","now_edges","now_caption")))
            self.assertEqual(row["cut"],row["still_cut"]+row["new_cut"])


if __name__=="__main__":
    unittest.main()
