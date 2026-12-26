"""The number of rows in a grid differs from the number of model invocations."""
import unittest
from verification_load import forecast, observed, remaining, cutoff
from pathlib import Path
from tempfile import TemporaryDirectory
import json


def parent_case(*states):
    return [dict(id="i",condition=k,outcome=x,nodes=n) for k,(x,n) in
            zip(("R1-Q","R1-G","R2-D"),states,strict=True)]


class TestCalls(unittest.TestCase):
    def predict(self,rows):
        return forecast(rows,1,dict(Q=2.,G=3.))

    def test_missing_beats_empty(self):
        data = self.predict(parent_case(("invalid",0),("ok",0),("ok",0)))
        valid = [x["task"] for x in data if x["branch"]=="no_candidates"]
        self.assertEqual(valid,["R3-Q/i","R3-G/i","R4-G/i"])
        self.assertEqual(sum(x["branch"]=="upstream_failed" for x in data),5)
        self.assertFalse(sum(x["seconds"] for x in data))

    def test_dino_augments_without_replacing_parents(self):
        data = self.predict(parent_case(("ok",0),("ok",0),("ok",1)))
        self.assertEqual([x["task"] for x in data if x["branch"]!="call"],["R6-noD-Q/i","R6-noD-G/i"])
        self.assertEqual(sum(x["seconds"] for x in data),15.)
        result = [dict(task=x["task"],kind="reply" if x["branch"]=="call" else x["branch"],seconds=2.)
                  for x in data]
        self.assertEqual(observed(data,result)[1],12.)
        result[1]["kind"]="reused"
        self.assertEqual(observed(data,result)[1],10.)
        result[1]["kind"]="upstream_failed"
        with self.assertRaises(ValueError):
            observed(data,result)

    def test_earlier_stage(self):
        a = parent_case(("invalid",0),("ok",0),("ok",2))
        data = forecast(a+[dict(x,id="k") for x in a],2,dict(Q=1.,G=2.))
        old = [r for r in data if r["task"].endswith("/k")]
        self.assertEqual(remaining(data,old,1),[x for x in data if x not in old])
        for wrong in [old[:7],old+[old[-1]],old[:7]+old[:1],data[:8]]:
            with self.assertRaises(ValueError):
                remaining(data,wrong,1)
        with TemporaryDirectory() as t:
            folder = Path(t)
            records = [dict(run_id=folder.name,task_id=x["task"],condition_id=x["task"].split("/")[0],
                            state="planned") for x in data]
            saved = [dict(r,state="finished") for r in records if r["task_id"].endswith("/k")]
            path = folder/"tasks.jsonl"
            def write(items):
                path.write_text("".join(json.dumps(r)+"\n" for r in items),encoding="utf8")
            write(records+saved)
            self.assertEqual({x["task"] for x in cutoff(folder,data,1)},{x["task"] for x in old})
            for tail in (saved[:-1],saved+[dict(records[0],state="running")]):
                write(records+tail)
                with self.assertRaises(ValueError):
                    cutoff(folder,data,1)

    def test_coverage(self):
        data = parent_case(("ok",1),("ok",1),("ok",1))
        for rows in (data[1:],data+data[:1],data[:2]+data[:1]):
            with self.assertRaises(ValueError):
                self.predict(rows)
        expected = self.predict(data)
        with self.assertRaises(ValueError):
            observed(expected,[])


if __name__=="__main__":
    unittest.main()
