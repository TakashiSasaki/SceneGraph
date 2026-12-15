"""Mock staged and extended outputs, with no writes outside temporary directories under this module."""
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image

from variants import (HERE, EXP, Archive, base, digest, extended, staged, extended_output, evaluate,
    lineage, readings, repeat_request, validate, FAMILIES)
from test_audit import fixture


def image():
    stream = BytesIO()
    Image.new("RGB",(192,120),(22,48,150)).save(stream,format="PNG")
    return stream.getvalue()


def detector_arc(mode,condition,raw):
    calls, tasks, groups = {}, {}, defaultdict(list)
    regions = list(extended.regions(raw)) if mode=="tile" else [(0,None,raw)]
    ids = []
    for k,rect,blob in regions:
        queries = [x+"." for x in extended.VOCAB] if mode=="single" else base.VOCAB
        for i,q in enumerate(queries):
            tid = "d/frame/"+str(len(ids))
            ids.append(tid)
            req = dict(image_sha256=digest(blob),query=q)
            rows = []
            if i==0:
                rows = [dict(score=.8,index=0,xyxy=[1,1,40,40],decoded={"0.25":"shelf"})]
            w,h=Image.open(BytesIO(blob)).size
            source = dict(req,raw_sha256="mock",width=w,height=h,rows=rows)
            calls[tid] = (req,source,None,0)
            tasks[tid]=dict(response_artifact_id="response/"+tid,outcome="ok",parent_task_ids=[])
            groups[k].append(source)
    tid = condition+"/frame"
    result = extended.tile_output(groups,condition,[r for k,r,b in regions]) if mode=="tile" else \
        extended.single_output(groups[0],.20 if condition.endswith("low") else .30,"fixed" in condition)
    calls[tid] = (dict(condition=condition,inputs=[tasks[t]["response_artifact_id"] for t in ids]),result,None,0)
    tasks[tid]=dict(parent_task_ids=ids,outcome="ok")
    return SimpleNamespace(cfg={"mode":mode},tasks=tasks,evidence=lambda t:calls[t]), dict(
        id="frame",task_id=tid,condition=condition,outcome="ok")


class VariantTests(unittest.TestCase):
    def test_staged_sources(self):
        with patch.object(base.v,"Server",side_effect=RuntimeError("No GPU")):
            out, batches=evaluate("staged",list(FAMILIES["staged"]))
        self.assertEqual(sum(map(len,batches.values())),72)
        self.assertEqual(len(out["reading"]),4)
        with self.assertRaises(ValueError):
            evaluate("staged",["render-single-v1"])

    def test_staged_lineage(self):
        raw = image()
        src = dict(id="frame",frame_id="fake:0",clip_id="fake",sha256=digest(raw),time_s=0,t_ms=0)
        cfg = dict(model="Q",modes=["r1-global"],sources=[src],conditions=["R1-Q-staged-global"])
        with TemporaryDirectory(dir=HERE) as tmp:
            folder=Path(tmp)
            base.write(folder/"manifest.json",dict(config=cfg,config_sha256=digest(cfg),run_id=folder.name))
            journal = base.Journal(folder,digest(cfg))
            fake = staged.Frame(journal,cfg,src,raw)
            first = fake.reduce("r1-pool","pool",[],dict(nodes=[],edges=[],incomplete=[]))
            tid = fake.reduce("R1-Q-staged-global","record",[first],dict(nodes=[],edges=[]))
            staged.export(journal,cfg)
            arc = Archive(folder)
            self.assertEqual(arc.row(tid)["outcome"],"ok")
            token,counts=lineage(arc,tid,raw,True)
            self.assertEqual(counts,{"ok":2})
            self.assertEqual(len(token),2)
            arc.tasks[tid]["meta"]["dependencies"]=[]
            with self.assertRaises(ValueError):
                lineage(arc,tid,raw,True)

    def test_single_tile_rebuild(self):
        raw=image()
        for mode in ("single","tile"):
            for condition in extended.variants(mode):
                arc,row=detector_arc(mode,condition,raw)
                extended_output(arc,row,raw)
                arc.evidence(row["task_id"])[1]["nodes"]=[]
                with self.assertRaises(ValueError):
                    extended_output(arc,row,raw)

    def test_repeat_controls(self):
        raw=image()
        for condition in extended.variants("repeat"):
            req=repeat_request(condition,raw)
            if condition.endswith("brief"):
                self.assertIn("Be concise.",req["prompt"])
            else:
                self.assertEqual(req["settings"]["repeat_last_n"],128)
            value = dict(response_sha256="mock",text="caption",data=dict(nodes=[],edges=[]),
                         nodes=[],edges=[],issues=[])
            arc = SimpleNamespace(cfg={"mode":"repeat"},evidence=lambda t:(req,value,None,0))
            row = dict(condition=condition,id="frame",task_id=condition+"/frame",text="caption",outcome="ok")
            extended_output(arc,row,raw)
            req["image_sha256"]="changed"
            with self.assertRaises(ValueError):
                extended_output(arc,row,raw)

    def test_extended_manifests(self):
        pilot=dict(sources=[{"id":"mock"}],assets={})
        for name,mode in FAMILIES["extended"].items():
            cfg=dict(sources=pilot["sources"],dataset="render3d",selection="pilot",weights={},mode=mode,
                     vocabulary=list(extended.VOCAB),conditions=list(extended.variants(mode)))
            man=dict(run_id=name,experiment="016",split="exploratory",config=cfg,config_sha256=digest(cfg))
            validate(name,"extended",man,pilot,"pilot")
            with self.assertRaises(ValueError):
                validate(name,"extended",man,pilot,"other")
            with self.assertRaises(ValueError):
                validate(name,"staged",man,pilot,"pilot")

    def test_text_region_scoring(self):
        unit=fixture()
        unit["objects"]["hidden"]["code"]="Z9"
        rows=[dict(id=str(i),text=s,partial=(i==4),bbox=[.20,.45,.40,.65])
              for i,s in enumerate(["A1","A1","A2","Z9","A1","XX",""])]
        counts,evidence=readings(unit,dict(nodes=rows,outcome="ok"))
        self.assertEqual(counts["exact_center"],2)
        self.assertEqual(counts["distinct_center_hits"],1)
        self.assertEqual(counts["center_elsewhere"],1)
        self.assertEqual(counts["hidden_only"],1)
        self.assertEqual(counts["partial"],1)
        self.assertEqual(counts["empty"],1)
        self.assertEqual(len(evidence),7)
        self.assertEqual(readings(unit,None)[1],[])
        self.assertEqual(readings(unit,dict(nodes=rows,outcome="incomplete"))[1],[])


if __name__ == "__main__":
    unittest.main()
