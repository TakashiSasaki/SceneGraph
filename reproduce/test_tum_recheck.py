"""Exercise terminal gating and compare stored pilot rechecks without starting a server."""
import unittest

import tum_recheck as v


class Recheck(unittest.TestCase):
    def test_unfinished_or_missing_tasks_are_not_failures(self):
        items = [{"id":"first"}]
        jobs = [dict(run="test", task=m+"/first",condition=m,state="upstream_failed",
                     kind="upstream_failed",attempt="") for m in v.methods("Q")]
        v.rows_for(jobs,items,"test","Q")
        with self.assertRaises(ValueError):
            v.rows_for(jobs[:-1],items,"test","Q")
        jobs[-1].update(state="running",kind="running")
        with self.assertRaises(ValueError):
            v.rows_for(jobs,items,"test","Q")

    def test_reply_required_to_count_an_intersection(self):
        record = dict(frame="f",clip="test",attempt="example",payload="p",body="t",nodes=3,
                      edges=2,kind="reply",status="edges",call_us=100)
        a = dict(record,condition="R3-G")
        b = dict(record,condition="R4-G")
        pair, = v.common([a,b])
        self.assertEqual((pair["joint"],pair["same_payload"],pair["same_payload_same_body"]),(1,1,1))
        b.update(body="other")
        pair, = v.common([a,b])
        self.assertEqual((pair["same_payload"],pair["same_payload_same_body"]),(1,0))
        b.update(kind="no_candidates",nodes=0,edges=0)
        pair, = v.common([a,b])
        self.assertEqual((pair["left_edges"],pair["right_edges"],pair["joint_left_edges"],pair["joint"]),(1,0,0,0))

    def test_no_signal_from_blocked_rows(self):
        data = [dict(condition="R6-withD-Q",model="Q",Q="truncated",kind="upstream_failed",
                     status="upstream_failed",nodes=0,edges=0,call_us=0)]
        for summary in v.summarize(data):
            self.assertEqual((summary["calls"],summary["cut"],summary["prompt_max"]),(0,0,"-"))

    def test_reference_pilot_is_balanced(self):
        jobs, records = v.pilot_block()
        self.assertEqual(len(records),27)
        self.assertEqual(len(jobs),48)
        self.assertEqual(sum(t["kind"]=="upstream_failed" for t in jobs),21)
        ids = {s["task"].split("/")[1] for s in jobs}
        v.rows_for(jobs,[dict(id=i) for i in ids],v.PILOT,"both")


if __name__=="__main__":
    unittest.main()
