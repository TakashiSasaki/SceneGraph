"""Checkpoint invariants and negative tests. No additional downloads."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

import checkpoints as c
import restore


class Checkpoint(TestCase):
    def test_final_records_are_separate(self):
        with (c.TABLES/"runs.tsv").open(encoding="utf8",newline="") as f:
            rows = {r["run"]:r for r in csv.DictReader(f,delimiter="\t")}
        self.assertEqual(rows.keys(), c.COUNTS.keys())
        with gzip.open(c.TABLES/"images.tsv.gz","rt",encoding="utf8",newline="") as f:
            images = list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len({(r["run"],r["condition"],r["image"]) for r in images}),5176)
        self.assertEqual(Counter(r["status"] for r in images),
                         {"ok":1257,"incomplete":2,"pending":3892,"truncated":15,"invalid":10})
        self.assertTrue(all((r["output_path"]=="-")==(r["status"]=="pending") for r in images))
        with gzip.open(c.TABLES/"tasks.tsv.gz","rt",encoding="utf8",newline="") as f:
            tasks = list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len({r["attempt"] for r in tasks}),2896)
        self.assertEqual(len({(r["run"],r["task"]) for r in tasks}),2896)
        outputs = {(r["run"],r["task"],r["output_path"]) for r in tasks if r["stage"]=="record"}
        self.assertEqual(outputs,{(r["run"],r["task"],r["output_path"]) for r in images if r["status"]!="pending"})
        for name in c.FRAME:
            self.assertEqual(rows[name]["tasks"],rows[name]["finished"])
            self.assertEqual((rows[name]["pending"],rows[name]["exported"]),("118","2"))
        for name in c.BLANK:
            self.assertEqual((rows[name]["tasks"],rows[name]["pending"]),("0","36"))

    def test_checkpoint_scope(self):
        allowed = ("fixture01/summary.json", "ego-pilot-v1/recipe/recognition.py")
        for p in [c.CHECKPOINT+n for n in allowed]+[restore.FIXTURE_MOVIE,c.DEMO+"media/s02_t1_05.png"]:
            self.assertEqual(restore.destination(c.ROOT,p), c.ROOT/p)
        for p in (c.CHECKPOINT+"../summary.json",c.CHECKPOINT+"other/summary.json",
                  c.CHECKPOINT+"ego-pilot-v1/recipe/other.py",
                  restore.FIXTURE_MOVIE.replace("vfr.mkv","other.mkv"),
                  c.DEMO+"media/other.png",c.DEMO+"sources.py"):
            with self.assertRaises(ValueError):
                restore.destination(c.ROOT,p)

    def test_record_rejects_missing_export(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/c.FRAME[0]
            folder.mkdir()
            req = dict(task_id="A/id",state="planned",run_id=folder.name,condition="A",unit_id="id")
            (folder/"requests.jsonl").write_text(json.dumps(req)+"\n",encoding="utf8")
            (folder/"predictions.jsonl").write_bytes(b"")
            (folder/"record_status.json").write_text(json.dumps(dict(planned_records=1,exported_records=1,
                                         pending_records=0,outcomes={"ok":1})),encoding="utf8")
            with self.assertRaisesRegex(ValueError,"record status"):
                list(c.predictions(folder,{"id":{}},["A"],{},{}))

    def test_changed_trace(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            task = dict(event_seq=1,state="planned",unit_id="image",task_id="one",run_id=folder.name,
                        config_sha256="fixed")
            running = dict(task,event_seq=2,state="running")
            def check(x,pattern):
                (folder/"tasks.jsonl").write_text(json.dumps(task)+"\n"+json.dumps(x)+"\n",encoding="utf8")
                with self.assertRaisesRegex(ValueError,pattern):
                    c.history(folder,"fixed",{})
            check(dict(running,state="finished"),"state transition")
            check(dict(running,event_seq=3),"bad event")
            check(dict(running,unit_id="different"),"task fields changed")

    def test_reject_partial_line(self):
        with TemporaryDirectory() as temp:
            p = Path(temp)/"test.jsonl"
            p.write_bytes(b'{"key": 1}')
            with self.assertRaisesRegex(ValueError,"incomplete line"):
                list(c.rows(p))


if __name__=="__main__":
    main()
