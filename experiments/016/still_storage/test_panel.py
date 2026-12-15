import copy
import unittest
from unittest.mock import patch
from contextlib import nullcontext
from pathlib import Path
import tempfile
import json

import base_runs as runs
from panel import index, stream_rows, HERE, digest, require
import metric as m


def data():
    return index("still_storage/evaluation/reference"),list(stream_rows(HERE/"evaluation/queries.jsonl"))


def perfect(r):
    nodes = [dict(id=k,label=x["category"] or "untyped",bbox=x["bbox"],text=x["code"] or "")
             for k,x in r["nodes"].items()]
    edges = [dict(subject_id=k,predicate=n["relation"],object_id=n["parent"])
             for k,n in r["nodes"].items() if n["parent"]]
    return dict(id=r["id"],condition="control",nodes=nodes,edges=edges,outcome="ok")


class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs,cls.questions = data()

    def score(self,g):
        k = g["id"]
        return m.score(g,self.refs[k],[q for q in self.questions if q["image"]==k])

    def test_oracle(self):
        self.assertEqual(len(self.refs),24)
        self.assertEqual(len(self.questions),36)
        for r in self.refs.values():
            c = self.score(perfect(r))["counts"]
            for left,right in [("ref","box"),("named","typed"),("refs_edges","box_edges"),
                               ("refs_typed","hits"),("lists","members_ok"),("lists","count_ok")]:
                self.assertEqual(c[left],c[right],(left,r["id"]))
            if r["complete"]:
                self.assertEqual(c["full"],1)
            self.assertFalse(c["other_parent"] or c["cyclic"])

    def test_unanswerable_and_bad_outputs(self):
        for i in ("p16","p24"):
            row = self.score(dict(id=i,nodes=[],edges=[],condition="empty",outcome="truncated"))
            c = row["counts"]
            self.assertTrue(c["ref"] and c["refs_typed"] and c["where"])
            self.assertFalse(c["ok"] or c["guide"] or c["no_claim"] or c["count_ok"])
        g = perfect(self.refs["p16"])
        with self.assertRaises(ValueError):
            self.score(dict(g,outcome="invalid"))
        g["edges"].append(dict(subject_id="53413",object_id="53414",predicate="inside"))
        self.assertEqual(self.score(g)["counts"]["claims"],1)

    def test_wrong_parent_and_reversal(self):
        g = perfect(self.refs["p24"])
        edge = next(e for e in g["edges"] if e["subject_id"]=="focus")
        edge["object_id"]="small1"
        c = self.score(g)["counts"]
        self.assertEqual((c["misdirected"],c["other_parent"],c["full"]),(1,1,0))
        edge.update(subject_id="small0",object_id="focus")
        c = self.score(g)["counts"]
        self.assertEqual((c["reverse"],c["multiple"],c["full"]),(1,1,0))

    def test_ambiguity_cycle_and_duplicate(self):
        g = perfect(self.refs["p24"])
        g["edges"].extend([dict(subject_id="small0",object_id="focus",predicate="inside"),
                           dict(subject_id="focus",object_id="small1",predicate="inside")])
        g["nodes"].append(dict(g["nodes"][0],id="duplicate"))
        c = self.score(g)["counts"]
        self.assertEqual((c["multiple"],c["cyclic"],c["guide"]),(2,1,0))
        self.assertGreaterEqual(c["duplicate_boxes"],1)
        self.assertEqual(c["ref"],c["box"])
        self.assertEqual(c["ref"]+1,c["nodes"])

    def test_wrong_category_and_coincidental_count(self):
        g = perfect(self.refs["p05"])
        n = next(n for n in g["nodes"] if n["id"]=="a1576")
        n["label"]="book"
        c = self.score(g)["counts"]
        self.assertEqual(c["box"],c["typed"]+1)
        self.assertFalse(c["first"])
        self.assertEqual(c["members_ok"],1)
        n["bbox"]=[0,0,.01,.01]
        c = self.score(g)["counts"]
        self.assertEqual((c["count_ok"],c["members_ok"]),(1,0))

    def test_reference_files(self):
        for key in ("queries","reference"):
            lock = json.loads((HERE/"evaluation/lock.json").read_bytes())
            self.assertEqual(digest(list(stream_rows(HERE/("evaluation/"+key+".jsonl")))),lock[key])
        with self.assertRaises(ValueError):
            self.score(dict(perfect(self.refs["p22"]),nodes=[]))

    def test_fill_original_rows_only(self):
        # Exercise the real queue entry point on a separate, model-free temporary run.
        original = runs.r
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dest = root/"test"
            dest.mkdir()
            (root/".local").mkdir()
            units = []
            for i in ("x","y"):
                raw = i.encode()
                (root/i).write_bytes(raw)
                units.append(dict(id=i,clip_id=i,frame_id=i+":0",path=i,sha256=digest(raw),time_s=0.,t_ms=0))
            cfg = dict(sources=units,assets={})
            test_panel = [dict(src="x",graphs="test")]
            j = runs.Journal(dest,digest(cfg))
            original.plan(j,units)
            calls = []
            def call(server,folder,spec,raw,method):
                calls.append((raw,method,server.m))
                return dict(data=dict(nodes=[],edges=[]))
            with patch.object(runs,"ROOT",root),patch.object(original,"ROOT",root), \
                 patch.object(runs,"RUNS",[dest]),patch.object(runs,"check",return_value=(test_panel,{"test":cfg})), \
                 patch.object(original,"check_model_files",return_value={}), \
                 patch.object(original,"monitor",lambda *a:nullcontext()), \
                 patch.object(original.v.Server,"running",lambda server:nullcontext(server)), \
                 patch.object(original.v.Server,"call",call):
                runs.fill("Q")
                runs.fill("Q")
                runs.fill("G")
            self.assertEqual(calls,[(b"x","graph","Q"),(b"x","graph","G")])
            end = runs.Journal(dest,digest(cfg))
            self.assertEqual({k for k,t in end.tasks.items() if t["state"]!="planned"},{"R1-Q/x","R1-G/x"})
            self.assertEqual(len(list(stream_rows(dest/"predictions.jsonl"))),2)


if __name__=="__main__":
    unittest.main()
