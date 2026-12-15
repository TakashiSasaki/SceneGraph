"""CPU replay of the frozen single-30 requests, simulated replies and six-way scores."""
from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import compare as score
from compare import s, a


class Individual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.jobs = s.config(verify_models=False)

    def test_identical_images_and_prompt_boundaries(self):
        grouped = list(a.stream_rows(s.PARENT/"registration/augmented/tasks.jsonl"))
        solo = list(a.stream_rows(s.PARENT/"registration/solo/tasks.jsonl"))
        counts = [[], []]
        for i,(t,u,v) in enumerate(zip(self.jobs, grouped, solo, strict=True)):
            self.assertEqual(t["stage"]+"S", t["condition"])
            for key in ("image","unit","stage"):
                self.assertEqual((t[key],u[key]),(v[key],v[key]))
            self.assertEqual(v["query"], a.PROMPT)
            self.assertNotEqual(t["query"], u["query"])
            if i%2:
                self.assertEqual(t["query"], self.jobs[i-1]["query"])
                continue
            for job, group in zip((t,u), counts, strict=True):
                self.assertTrue(job["query"].startswith(v["query"]+a.AUGMENT))
                items = json.loads(job["query"].removeprefix(v["query"]+a.AUGMENT))
                self.assertEqual(set(items), {"1","3","5"})
                for hints in items.values():
                    self.assertLessEqual(len(hints), 12)
                    group.append(len(hints))
                    for word,*box in hints:
                        self.assertIn(word, a.WORDS)
                        self.assertTrue(len(box)==4 and all(type(v) is int and 0<=v<=1000 for v in box))
        self.assertEqual([(len(x),x.count(0),sum(x)) for x in counts], [(612,0,3732),(612,320,392)])

    def test_failure_repetition_and_cap(self):
        view = dict(id="i",frame=75,t_us=125)
        row = dict(id="q",clip="c",views=[view]*8,sha256="grid")
        nodes = [dict(label="bag",bbox=[i/100.,0,1,1]) for i in range(14)]
        det = dict(view,clip="c",status="ok",nodes=nodes)
        q,g = s.individual_jobs([row], {"i":det})
        self.assertEqual(q["query"],g["query"])
        hints = json.loads(q["query"].removeprefix(a.PROMPT+a.AUGMENT))
        self.assertTrue(all(len(v)==12 and v[-1][1]==110 for v in hints.values()))
        for state,expected in [("ok",[]),("upstream_failed","failed")]:
            text = a.hints(row, {"i":dict(det,status=state,nodes=[])})
            self.assertEqual(json.loads(text),dict.fromkeys(["1","3","5"],expected))
        with self.assertRaisesRegex(ValueError,"foreign"):
            list(s.individual_jobs([row], {"i":dict(det,t_us=124)}))

    def test_mock_http_replay_and_tamper(self):
        sample = self.cfg["sources"][0]
        cfg = dict(self.cfg,sources=[sample],count=2,study=s.digest(self.jobs[:2]))
        with TemporaryDirectory(dir=s.HERE/".local") as temp, patch.object(s,"HERE",Path(temp)), \
             s.isolated(), patch.object(a.base,"VER",s.VERSIONS), \
             patch.object(a.r.v.Server,"running",side_effect=AssertionError("no GPU")):
            raw = (s.PARENT/sample["path"]).read_bytes()
            s.local(Path(temp)/sample["path"],raw,True)
            run = a.folder(s.SCOPE)
            journal = a.base.reserve(run,cfg,self.jobs[:2])
            body = {"events":[dict(item="book",container="bag",action="in",view=3,x=120,y=310)]}
            reply = dict(choices=[dict(finish_reason="stop",message=dict(content=json.dumps(body)))])
            fake = SimpleNamespace(status_code=200,ok=True,content=a.packed(reply),json=lambda:reply)
            for task in self.jobs[:2]:
                server = a.r.v.Server(task["stage"],run)
                server.url = "mock"
                spec = a.spec(task,raw)
                with patch.object(server.client,"post",return_value=fake):
                    journal.execute(task["task_id"],spec,lambda p:a.invoke(server,p,spec,raw),cacheable=False)
            out = a.derive(cfg,self.jobs[:2],True)
            self.assertEqual(out,a.derive(cfg,self.jobs[:2],False))
            self.assertEqual([x["condition"] for x in out],["QS","GS"])
            score.verify_rows(out,cfg,self.jobs[:2])
            wrong = deepcopy(out)
            wrong[0]["events"][0]["evidence"]["frame"] += 1
            with self.assertRaisesRegex(ValueError,"evidence"):
                score.verify_rows(wrong,cfg,self.jobs[:2])
            next(run.rglob("response.bin")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                a.derive(cfg,self.jobs[:2],False)
        self.assertEqual(a.HERE,s.PARENT)

    def test_six_way_and_original_contrasts(self):
        gt = score.assess.refs()
        arms = ["Q","G","QD","GD","QS","GS"]
        out = [dict(clip=r["clip"],start=r["start"],condition=k,status="ok",events=[],
                    task=k+"/"+r["id"]) for r in self.cfg["sources"] for k in arms]
        summary, records = score.collect(arms,out,gt)
        self.assertEqual(len(records["events"]),468)
        self.assertEqual(len(records["last"]),600)
        self.assertEqual(len(summary["comparisons"]),18)
        self.assertEqual(summary["comparisons"]["QD/QS/events"]["neither"],78)
        self.assertEqual(summary["comparisons"]["GD/GS/last"]["n"],
                         summary["summary"]["GS"]["search"]["relevant"])
        for left,right in (("Q","G"),("Q","QD"),("G","GD"),("QD","GD")):
            previous = [x for x in records["paired"] if x["a"]==left and x["b"]==right]
            self.assertEqual(previous,list(score.contrast(records,left,right)))
        with self.assertRaises(ValueError):
            score.collect(arms,out[1:],gt)

    def test_gains_losses_and_unlabelled(self):
        events, last = [], []
        for k,states in [("QD",[0,1]),("QS",[1,0])]:
            events.extend(dict(condition=k,key=str(i),matched=hit) for i,hit in enumerate(states))
            last.extend(dict(condition=k,clip=str(i),item="bag",relevant=i==0,hit=hit)
                        for i,hit in enumerate(states))
        units = list(score.contrast(dict(events=events,last=last),"QD","QS"))
        self.assertEqual([r["change"] for r in units],[1,-1,1])

    def test_three_export_receipts(self):
        with TemporaryDirectory(dir=s.HERE/".local") as temp, redirect_stdout(StringIO()):
            root = Path(temp)
            for name in score.SETS["all"]:
                original = s.HERE if name == s.SCOPE else s.PARENT
                where = root/"new" if name == s.SCOPE else root
                for file in ("tasks.jsonl","config.json"):
                    rel = Path("registration")/name/file
                    (where/rel).parent.mkdir(parents=True,exist_ok=True)
                    (where/rel).write_bytes((original/rel).read_bytes())
                cfg = s.read(where/"registration"/name/"config.json")
                jobs = list(s.stream_rows(where/"registration"/name/"tasks.jsonl"))
                images = {r["id"]:r for r in cfg["sources"]}
                folder = where/"predictions"/name
                folder.mkdir(parents=True)
                outputs = [dict(task=t["task_id"],condition=t["condition"],status="ok",events=[],
                            clip=images[t["unit"]]["clip"],start=images[t["unit"]]["start"],grid=t["image"])
                           for t in jobs]
                docs = {"events.jsonl":b"".join(a.packed(x)+b"\n" for x in outputs),
                        "attempts.jsonl.gz":a.replay.compress([])}
                for file,raw in docs.items():
                    (folder/file).write_bytes(raw)
                receipt = dict(job=a.digest(cfg),outcomes={"ok":len(outputs)},
                               hashes={k:a.digest(v) for k,v in docs.items()})
                (folder/"receipt.json").write_bytes(a.packed(receipt))
            with patch.object(s,"PARENT",root),patch.object(s,"HERE",root/"new"), \
                    patch.object(s,"config",return_value=(self.cfg, self.jobs)):
                score.main("all", True)
                score.main("all", False)
                summary = a.read(s.HERE/"assessment/all/summary.json")
                self.assertEqual(len(summary["summary"]),6)
                self.assertEqual(summary["comparisons"]["GD/GS/events"]["n"],78)
                self.assertFalse((root/"assessment").exists())
                (root/"predictions/augmented/events.jsonl").write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError,"archive drift"):
                    score.main("all",False)


if __name__ == "__main__":
    unittest.main()
