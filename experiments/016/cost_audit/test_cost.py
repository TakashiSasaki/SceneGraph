"""Tiny synthetic cases and repeatable checks of the committed snapshot. Reads no run directory."""
import unittest

from capture import stage_rows, stage_for, static, target, essential, expected
from reduce import Frozen, switches, server_cost, reduce_all
from clocks import breakdown, clocks


def example():
    a1 = dict(attempt_id="a1",attempt_no=1,retry_of=None,parent_attempt_ids=[],duration_s=None,
              outcome="interrupted",files={"x":{"bytes":5,"id":"k1"}},model="Q",server=None)
    a2 = dict(a1,attempt_id="a2",attempt_no=2,retry_of="a1",duration_s=2.5,outcome="ok",
              files={"x":{"bytes":10,"id":"k2"}},server="Q-a")
    b = dict(a1,attempt_id="b",duration_s=1.,model="G",outcome="invalid",parent_attempt_ids=["a2"],
             files={"x":{"bytes":6,"id":"k3"}},server="G-b")
    parent = dict(state="finished",stage="record",outcome="ok",parent_task_ids=[],
                  selected_attempt_id="a2",request_sha256="x",response_artifact_id="k2")
    retry = dict(parent,state="reused",reused_from="a")
    invalid = dict(parent,outcome="invalid",selected_attempt_id="b",parent_task_ids=["a"])
    skipped = dict(state="upstream_failed",stage="record",parent_task_ids=["b"])
    return dict(tasks={"a":parent,"cache":retry,"b":invalid,"c":skipped},
                servers={"Q-a":{"ready":{"seconds":3.}}},history={"a":[a1,a2],"b":[b]})


def t(s):
    return f"2026-01-01T00:00:{s:02d}+00:00"


class TestCosts(unittest.TestCase):
    def test_reuse_retry_and_failure(self):
        v = Frozen(example())
        m = v.metric(["a","cache","c"],True)
        self.assertEqual((m["roots"],m["logical_tasks"],m["skipped"],m["committed"],m["reused"]),(3,4,1,2,1))
        self.assertEqual((m["attempts"],m["retries"],m["artifact_bytes"],m["failed_bytes"]),(3,1,21,11))
        self.assertEqual((m["all_s"],m["failed_s"],m["failed_attempts"],m["missing_duration"]),(3.5,1,2,1))
        self.assertEqual((m["startup_known_s"],m["missing_ready"],m["server_unknown_attempts"]),(3,1,1))

    def test_failed_upstream(self):
        v = Frozen(example())
        self.assertEqual(v.metric(["c"],False)["all_s"],0)
        self.assertEqual(v.metric(["c"],True)["all_s"],3.5)
        self.assertEqual(v.metric(["b"],False)["all_s"],1)
        self.assertEqual(v.metric(["cache"],True)["all_s"],2.5)

    def test_missing_ready(self):
        c = server_cost({"G":dict(start={})},{"G","Q"})
        self.assertEqual((c["missing_ready"],c["missing_stop"],c["missing_start"]),(2,2,1))

    def test_no_candidates_is_not_inference(self):
        d = example()
        d["history"]["b"][0].update(model="empty",server=None)
        m = Frozen(d).metric(["b"],False)
        self.assertEqual((m["attempted_inference"],m["empty_pool"],m["attempts"]),(0,1,1))

    def test_future_dependencies(self):
        for model in "QG":
            for stem,parents in (("R3",["R2-D"]), ("R4",["R1-"+model,"R2-D"]),
                                 ("R6-noD",["R1-Q","R1-G"]), ("R6-withD",["R1-Q","R1-G","R2-D"])):
                self.assertEqual(expected(stem+"-"+model+"/img","img",[]),[p+"/img" for p in parents])

    def test_broken_sources(self):
        for change in ("cache","parent","retry","attempt","selected","file"):
            d = example()
            if change=="cache":
                d["tasks"]["cache"]["request_sha256"]="other"
            elif change=="parent":
                d["history"]["b"][0]["parent_attempt_ids"]=[]
            elif change=="retry":
                d["history"]["a"][1]["retry_of"]=None
            elif change=="attempt":
                d["history"]["b"][0]["duration_s"]=-1
            elif change=="selected":
                d["tasks"]["b"]["selected_attempt_id"]="a2"
            else:
                d["history"]["b"][0]["files"]["x"]["id"]="k2"
            with self.assertRaises(ValueError,msg=change):
                Frozen(d).metric(["b"],True)

    def test_missing_stage(self):
        begin = dict(stage="Q",event="start",utc=t(1),pid=42)
        end = dict(stage="Q",event="error",utc=t(2))
        series = stage_rows([begin,end])
        self.assertEqual(stage_for(series,t(2)),0)
        self.assertIsNone(stage_for(series,t(3)))
        for broken in ([begin],[end],[begin,begin],[begin,dict(end,stage="D")]):
            with self.assertRaises(ValueError):
                stage_rows(broken)

    def test_transition_with_missing_evidence(self):
        q = dict(group="common",pid=12,stage="Q",start=t(0),end=t(9),last_end=t(7))
        g = dict(q,stage="G",start=t(10),end=t(20),first_attempt=t(15))
        self.assertFalse(switches([q,dict(g,pid=123)],{}))
        records = switches([q,g],{"q":{"stop":{"utc":t(8)}}})
        self.assertEqual(records[0]["between_attempts_s"],8)
        self.assertIsNone(records[0]["stop_to_ready_s"])

    def test_unadjusted_clock_difference(self):
        w = dict(group="g",stage="Q",index=0,pid=3,start=t(0),end=t(8),elapsed_s=8,attempt_s=10)
        d = breakdown(w,[dict(attempt_id="x",task_id="t",start=t(1),end=t(7),duration_s=10)])
        self.assertEqual((d["min_difference_s"],d["shorter_than_timer"]),(-4,1))

    def test_expanded_live_log_not_part_of_previous_scope(self):
        run = dict(physical={"total":4},attempts=[1,2])
        self.assertEqual(essential(run),essential(dict(run,physical={"total":6})))
        self.assertNotEqual(essential(run),essential(dict(run,attempts=[1,3])))

    def test_replay(self):
        data = static("base-v1")
        report,files = reduce_all(data)
        t = report["totals"]
        self.assertEqual((t["attempts"],t["roots"],t["attempted_inference"],t["failed_attempts"]),(1632,576,1152,41))
        self.assertGreater(t["sum_conditions_s"],t["all_s"])
        self.assertEqual(t["observed_directory_bytes"],63857970)
        for name,buf in {**files,**clocks(data)}.items():
            self.assertEqual((target("base-v1")/name).read_bytes(),buf)


if __name__=="__main__":
    unittest.main()
