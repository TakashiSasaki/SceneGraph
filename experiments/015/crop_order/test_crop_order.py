import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run
import results


class CropOrderTest(unittest.TestCase):
    def setUp(self):
        pair=[dict(id="A",label="bottle",bbox=[.1,.3,.3,.6]),dict(id="B",label="person",bbox=[.2,.1,.9,.7])]
        self.prompt="Check. Candidates: "+run.packed(pair).decode()
        self.req=dict(prompt=self.prompt,schema={"answer":["A","B"]},image_sha256=run.digest(b"crop"))

    def test_score_needs_both_static_and_recropped_graphs(self):
        codes=["A-OQ-PQ","A-OG-PG"]+[
            f"H05-{m}-{rule}-{mode}" for m in "QG" for rule in ("D","mean")
            for mode in ("static","recrop")]
        rows=[dict(task_id="graph/"+k+"/test",condition_id=k,unit_id="test",
                   state="finished",outcome="ok") for k in codes]
        result=results.scoring_parents(["test"],[dict(rows[2],state="planned"),*rows])
        self.assertEqual(len(result),10)
        self.assertEqual(result["graph/H05-Q-D-static/test"]["state"],"finished")
        for invalid in ([r for r in rows if "-static" not in r["task_id"]],
                        [*rows,dict(rows[2],state="running")],
                        [*rows,dict(rows[2],unit_id="other")]):
            with self.assertRaises(ValueError):
                results.scoring_parents(["test"],invalid)

    def test_keeps_schema_and_box_identity(self):
        r=run.swapped(self.req)
        p=json.loads(r["prompt"].split("Candidates: ")[1])
        self.assertEqual(r["schema"],self.req["schema"])
        self.assertEqual(r["image_sha256"],self.req["image_sha256"])
        self.assertEqual((p[0]["id"],p[0]["label"],p[0]["bbox"]),("A","person",[.2,.1,.9,.7]))
        self.assertEqual(run.swapped(r),self.req)
        with self.assertRaises(ValueError):
            run.swapped(dict(self.req,prompt=self.prompt.replace('"B"','"A"')))

    def test_no_posthoc_relation_inversion(self):
        raw=dict(data=dict(edges=[dict(subject_id="A",predicate="holding",object_id="B")]))
        meta=dict(display={"A":"x","B":"y"})
        r=run.graphs.decode(raw,meta)
        self.assertEqual(run.edges(r),{("x","holding","y")})
        self.assertEqual(results.change(0,1),"gained")
        self.assertEqual(results.change(1,0),"lost")

    def test_journal_and_copy(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run,"RUN",Path(tmp)):
            cfg=dict(test=True)
            run.write(run.RUN/"manifest.json",dict(config_sha256=run.digest(cfg)))
            j=run.Journal(run.RUN,run.digest(cfg))
            todo=[]
            for tid in ("a","b"):
                fixed={"A":"n2","B":"n1"}
                t=dict(task=tid,id="i",change=True,fixed=fixed,source=tid,request=run.digest(self.req))
                todo.append(t)
                j.plan(tid,"c","P","i",meta=dict(fixed=fixed,source=tid))
            def reply(f):
                run.write(f/"crop.jpg",b"crop")
                return dict(data=dict(edges=[]))
            for t in todo:
                j.execute(t["task"],self.req,reply)
            out,states,n=results.child(cfg,todo)
            self.assertEqual(n,1)
            self.assertEqual(states,{"reused":1,"finished":1})
            self.assertEqual(out["a"],out["b"])
            file=next(run.RUN.rglob("crop.jpg"))
            file.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                results.child(cfg,todo)


if __name__=="__main__":
    unittest.main()
