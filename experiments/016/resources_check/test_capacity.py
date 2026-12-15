"""CPU-only accounting tests. Never writes to any existing experiment or queue."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest

import capacity
import forecast
import measure as m

HERE = Path(__file__).resolve().parent


class Accounting(unittest.TestCase):
    def test_active_log_tail(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            path = Path(tmp)/"tasks.jsonl"
            row = dict(run_id=path.parent.name,task_id="probe",event_seq=1,state="running")
            before = m.packed(row)+b'\n{"event_seq":2'
            path.write_bytes(before)
            count = len(m.WARNINGS)
            self.assertEqual(m.task_rows(path.parent),{"probe":row})
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(len(m.WARNINGS),count+1)
            m.WARNINGS.pop()
            path.write_bytes(m.packed(dict(row,event_seq=2))+b"\n")
            with self.assertRaisesRegex(ValueError,"wrong task"):
                m.task_rows(path.parent)

    def test_watch(self):
        GiB = m.GIB
        def poll(free,seconds):
            return capacity.state(free*GiB,10*GiB,seconds,30*GiB,lead_hours=5)
        self.assertEqual(poll(9,0)["status"],"below_reserve")
        self.assertEqual(poll(10,3600)["status"],"below_reserve")
        self.assertEqual(poll(20,59)["status"],"above_reserve")
        self.assertEqual(poll(25,3600)["status"],"trend_warning")
        self.assertEqual(poll(25,3600)["hours_to_reserve"],3)
        self.assertEqual(poll(29,3600)["status"],"above_reserve")
        self.assertIsNone(poll(30,3600)["drain_gib_per_hour"])
        self.assertIsNone(poll(31,3600)["hours_to_reserve"])

    def test_r5_mixed(self):
        rows = [dict(id=x) for x in ("new","det","graph","done")]
        modes = ["global","local"]
        def end(result=None,outcome="ok"):
            return dict(state="finished",outcome=outcome,result=result)
        def val(item):
            return item["result"]
        tasks = {"global/done":end(),"local/done":end(outcome="incomplete"),
                 "proposed/graph":end(),"global/graph":end(),
                 "r5-pool/graph":end(dict(nodes=[None]*13)),
                 "proposed/det":end(),"r5-words/det":end(dict(names=["box","pen"],rects=[0,1,2])),
                 "dino/1/0/det":end(),"dino/1/0.0/det":end(),"dino/0/1/det":end(),
                 "dino/2/1/det":dict(state="running")}
        counts = forecast.r5_counts(rows,modes,tasks,val,12)
        self.assertEqual(counts["unknown_dino_inputs"],1)
        self.assertEqual(counts["unsuccessful"],1)
        self.assertEqual(counts["ended_records"],3)
        self.assertEqual(counts["known_batches"],2)
        self.assertEqual(counts["known_initial_left"],4)
        self.assertEqual(counts["known_crop_left"],3)
        self.assertEqual(forecast.r5_model(counts,2,12,2),
                         dict(inventory=2,judgement=10,reduce=15,crops=33,dino=40))

    def test_staged_cost(self):
        # One final record per global/local mode, proposals shared; no JPEG in frame_stage.
        ops = forecast.stage_counts(1,2,2)
        self.assertEqual(ops,dict(inventory=4,judgement=8,reduce=9,crops=6))
        units = {k:dict(mean_seconds=2,mean_bytes=4) for k in ("R1","R3","reduce","D")}
        self.assertEqual(forecast.cost(ops,units,4096),dict(bytes=6*4096+21*4,seconds=42))
        self.assertEqual(m.allocated(4097,4096),8192)

    def test_matrix(self):
        plan = m.matrix()
        total = Counter()
        for tasks in plan.values():
            total.update("stage" if "staged" in tid else "one" for tid in tasks)
        self.assertEqual(total,dict(stage=75848,one=37924))
        self.assertEqual(sum(total.values()),113772)

    def test_snapshot_replay(self):
        s = m.read(HERE/"snapshot.json")
        self.assertEqual(s["code"],{p:m.digest((HERE/p).read_bytes()) for p in s["code"]})
        self.assertEqual(s["inputs"]["logical"],149424)
        self.assertEqual(sum(item["registered"] for item in s["r5"].values()),8400)
        self.assertEqual(s["other"]["perception"]["remaining"]+
                         sum(x["n"] for x in s["reference"]["uniform-v1"].values()),6200)
        self.assertEqual(sum(v["n"] for v in s["npz"]["dev40_crops"].values()),1760)
        for key,values in s["npz"]["dev40_crops"].items():
            self.assertEqual(values["high_rounded"],s["npz"]["rounded"][key.split("/")[-1]]["high"])
        by = {tuple(k.split("/")):v for k,v in s["r1_remaining"].items()}
        for name,case in forecast.CASES.items():
            _,detail = forecast.frame_costs(case,by,s["r5"],s["crop_jpeg"],s["reference"])
            expected = s["scenarios"][name]
            self.assertEqual(detail,expected["detail"])
            for field in ("estimated_gib","estimated_worker_days"):
                reconstructed = s["other_subtotal"][field] + sum(row[field] for row in detail.values())
                self.assertAlmostEqual(expected[field],reconstructed,delta=.00003)
                self.assertAlmostEqual(s["other_subtotal"][field],
                    sum(row[field] for row in s["other"].values()),delta=.0001)

    def test_queue_read(self):
        work = capacity.queue()
        self.assertGreaterEqual(work["rows"],work["pending"])
        self.assertEqual(sum(work["by_script"].values()),work["pending"])


if __name__=="__main__":
    unittest.main()
