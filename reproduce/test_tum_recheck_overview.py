"""Same-frame comparisons for sent, skipped, empty and truncated paths."""
import unittest

import tum_recheck_overview as report


class Comparison(unittest.TestCase):
    def test_outcomes_and_rejections(self):
        q = report.load("Q",0)
        g = report.load("G",0)
        self.assertEqual(len(q),len(g))
        self.assertEqual(len(q),24)
        by = {(v["condition"],v["first"]):v for v in report.compare(q+g)}
        self.assertEqual(by["R3-Q","truncated"]["edges_new"],3)
        self.assertEqual(by["R4-Q","truncated"]["upstream_failed"],3)
        self.assertEqual(by["R3-G","all"]["edges_new"],1)
        lost = by["R6-noD-G","all"]
        self.assertEqual((lost["edges_lost"],lost["edges_lost_unsent"]),(2,2))
        first, = [x for x in report.cross(q,g) if x["method"]=="R3"]
        self.assertEqual((first["joint"],first["all_edges_both"],first["all_edges_Q"]),(6,5,1))
        with self.assertRaises(ValueError):
            list(report.cross(q,g[:-1]))
        with self.assertRaises(ValueError):
            list(report.cross(q,[dict(g[0],source="changed"),*g[1:]]))

    def test_skips_and_failures_are_different(self):
        sample = dict(condition="R3-Q",kind="reply",status="truncated",first="edges",pilot=0,nodes=0,edges=0,
                      edge_run=1,span=0,call_us=1500000,boundary="output")
        cases = [sample,dict(sample,boundary="context",edge_run=12,span=96),
                 dict(sample,boundary="both",edge_run=0,span=105),
                 dict(sample,kind="upstream_failed",status="upstream_failed",boundary="-",call_us=0),
                 dict(sample,first="nodes",kind="no_candidates",status="empty",boundary="-",call_us=0)]
        r = next(x for x in report.compare(cases) if x["first"]=="all")
        self.assertEqual((r["frames"],r["calls"],r["cut"],r["seconds"]),(5,3,3,4.5))
        self.assertEqual((r["output"],r["context"],r["both"]),(1,1,1))
        self.assertEqual((r["edges_lost"],r["edges_lost_unsent"],r["nodes_lost_unsent"]),(4,1,2))
        self.assertEqual((r["repeated_edge_end"],r["periodic_end"],r["no_signal"]),(1,2,1))

    def test_total_consistency(self):
        for m in "QG":
            block = report.load(m,0)
            prev = {x["condition"]:x for x in report.rc.summarize(block) if x["direct"]=="all"}
            for row in report.compare(block):
                if row["first"]!="all":
                    continue
                match = prev[row["condition"]]
                for key in ("frames","calls","cut","upstream_failed","no_candidates","with_nodes","with_edges"):
                    self.assertEqual(row[key],match[key])
                for k in ("nodes","edges"):
                    self.assertEqual(row["with_"+k],row[k+"_both"]+row[k+"_new"])


if __name__=="__main__":
    unittest.main()
