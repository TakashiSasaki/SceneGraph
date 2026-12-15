"""CPU-only, offline protocol tests. Never load weights, call an OCR engine or run a model."""
from collections import Counter
from contextlib import contextmanager
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import staged as s


def forbidden(*a,**k):
    raise AssertionError("Model access forbidden during protocol tests")


class Stub:
    def __init__(self,overflow=None):
        self.overflow=overflow
        self.calls=Counter()
        self.prompts=[]
        self.detections=[]

    def call(self,folder,req,data,stage):
        self.calls[stage]+=1
        self.prompts.append(req)
        assert req["image_sha256"]==s.digest(data)
        assert req["stage"]==stage
        s.write(folder/"response.bin",b"Mock response\n")
        is_first=self.calls[stage]==1
        if self.overflow==stage and is_first or self.overflow=="repeat" and stage=="objects":
            return dict(_outcome="truncated",text="do not use",finish_reason="length")
        loc=[100,200,450,600] if req["model"]=="Q" else [200,100,600,450]
        if stage=="names":
            data=dict(names=["tea strainer","Tea Strainer","Wooden spoon."],more=False)
        elif stage=="zones":
            item=dict(label="tray",bbox=loc,kind="container",color="",text="")
            data=dict(nodes=[item],more=False)
        elif stage=="objects":
            if self.overflow=="invalid":
                loc=[10,10,0,0]
            item=dict(label="tea strainer",bbox=loc,kind="item",color="blue",text="")
            data=dict(nodes=[item],more=is_first and self.overflow=="cap")
        elif stage=="read":
            item=dict(label="title",text="Ｂ７",bbox=loc,volume="",title="",
                      model_number="",box_number="Ｂ７",partial=False)
            data=dict(nodes=[item],more=False)
        elif stage in ("relationships","review"):
            ids=req["schema"]["properties"]["nodes"]["items"]["properties"]["id"]["enum"]
            objects=[dict(id=k,label="item",kind="item",color="gray",text="") for k in ids]
            edges=[dict(subject_id=ids[0],predicate="inside",object_id=ids[-1])] if len(ids)>1 else []
            data=dict(nodes=objects,edges=edges)
        else:
            raise AssertionError(stage)
        return dict(data=data,text=s.packed(data).decode(),finish_reason="stop")

    def predict(self,raw,query,path):
        self.detections.append(query)
        if self.overflow=="detector_failure":
            raise ValueError("Mock fail at detector")
        w,h=Image.open(io.BytesIO(raw)).size
        np.savez_compressed(path,logits=np.zeros((1,1)),query=query)
        rows=[dict(index=42,score=.27,decoded={"0.25":""},xyxy=[.2*w,.2*h,.5*w,.5*h])]
        return dict(image_sha256=s.digest(raw),raw_sha256=s.sha(path),width=w,height=h,query=query,rows=rows)

    def ocr(self,folder,image,spec):
        s.write(folder/"raw.tsv",b"Mock OCR")
        count=60 if self.overflow=="hints" else 1
        return dict(words=[dict(raw="B7",normalized="b7",conf=50,bbox=[.1,.2,.2,.5])]*count)


@contextmanager
def setup(modes=s.MODES,model="G",overflow=None,depth=2,tiled=False):
    temp=s.HERE/".local"
    temp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp) as folder,patch.object(s.base,"Detector",forbidden),\
         patch.object(s.v,"Server",forbidden),patch.object(s.base,"monitor",forbidden),\
         patch.object(s.base,"check_model_files",forbidden):
        data=io.BytesIO()
        Image.new("RGB",(160,100),"white").save(data,format="PNG")
        raw=data.getvalue()
        src=dict(id="case",clip_id="camera",frame_id="camera:00000000",t_ms=0,time_s=0,
                 sha256=s.digest(raw),path="mock.png")
        cfg=dict(model=model,steps=s.steps(modes),modes=list(modes),tiles=tiled,max_depth=depth,
                 box=.20,batch=3,sources=[src],mock=True,ocr_specs={"mock":{}},
                 conditions=[s.condition(model,m) for m in modes])
        p=Path(folder)
        status=s.register(p,cfg)
        assert status["pending_records"]==len(modes) and not (p/"predictions.jsonl").exists()
        stub=Stub(overflow)
        def resume():
            j=s.Journal(p,s.digest(cfg))
            return s.Frame(j,cfg,src,raw,stub,lambda:stub,stub.ocr)
        yield p,cfg,resume,stub


class TestStages(unittest.TestCase):
    def test_all_modes_both_models_and_resume(self):
        for model in "QG":
            with self.subTest(model=model),setup(model=model) as (p,cfg,resume,stub):
                frame=resume()
                with self.assertRaises(ValueError):
                    s.pending(frame.j,cfg,"verify")
                frame.propose()
                words=frame.result(frame.task("r5-words"))
                self.assertEqual(words["names"],["tea strainer","wooden spoon"])
                self.assertEqual(len(words["rects"]),2)
                with self.assertRaises(ValueError):
                    s.pending(frame.j,cfg,"verify")
                self.assertEqual(s.pending(frame.j,cfg,"propose"),[])
                frame=resume()
                frame.detect()
                self.assertEqual(Counter(stub.detections),{"tea strainer.":2,"wooden spoon.":2})
                nodes=frame.result(frame.task("r5-pool"))["nodes"]
                self.assertTrue(any(n["label"]=="tea strainer" and n["decoded"]["0.25"]=="" for n in nodes))
                frame=resume()
                frame.verify()
                self.assertEqual(s.export(frame.j,cfg)["outcomes"],{"ok":6})
                rows=list(s.stream_rows(p/"predictions.jsonl"))
                self.assertEqual(len(rows),6)
                self.assertEqual(rows[-1]["nodes"][0]["normalized"],"b7")
                self.assertEqual(rows[-1]["nodes"][0]["bbox"],[.1,.2,.45,.6])
                hints=[r["prompt"] for r in stub.prompts if r["stage"]=="read"]
                self.assertNotIn("B7",hints[0])
                self.assertIn("B7",hints[1])
                for fam in ("r1","r5"):
                    passes=[frame.result(frame.task(f"{fam}-{field}/relationships-merged"))
                            for field in ("global","local")]
                    self.assertEqual(passes[0]["group_ids"],passes[1]["group_ids"])
                    self.assertEqual([x["bbox"] for x in passes[0]["nodes"]],
                                     [x["bbox"] for x in passes[1]["nodes"]])
                self.assertTrue(any(t["rect"]!=frame.full for t in stub.prompts if t["stage"]=="review"))
                self.assertGreater(stub.calls["review"],0)
                tries=len(list(s.stream_rows(p/"attempts.jsonl")))
                original=s.sha(p/"predictions.jsonl")
                frame=resume()
                for stage in cfg["steps"]:
                    self.assertEqual(s.pending(frame.j,cfg,stage),[])
                frame.propose()
                frame.detect()
                frame.verify()
                s.export(frame.j,cfg)
                self.assertEqual(s.sha(p/"predictions.jsonl"),original)
                self.assertEqual(len(list(s.stream_rows(p/"attempts.jsonl"))),tries)

    def test_subdivision_and_retry_boundaries(self):
        for case in ("objects","cap","relationships"):
            with self.subTest(case=case),setup(["r1-global"],overflow=case) as (p,cfg,resume,stub):
                f=resume()
                f.propose()
                f.verify()
                self.assertEqual(s.export(f.j,cfg)["outcomes"],{"ok":1})
                if case=="relationships":
                    self.assertEqual(stub.calls[case],3)
                else:
                    self.assertEqual(stub.calls["objects"],6)
                if case!="cap":
                    self.assertTrue(any(t.get("outcome")=="truncated" for t in f.j.tasks.values()))

    def test_unresolved_overflow_never_counted_as_success(self):
        with setup(["r1-local"],overflow="repeat",depth=1) as (p,cfg,resume,stub):
            f=resume()
            f.propose()
            f.verify()
            self.assertEqual(stub.calls["objects"],10)
            self.assertEqual(s.export(f.j,cfg)["outcomes"],{"incomplete":1})
            entry,=s.stream_rows(p/"predictions.jsonl")
            self.assertEqual(entry["nodes"],[])
            self.assertEqual(len(s.read(p/entry["source_ref"])["result"]["incomplete"]),8)

    def test_failed_detector_and_bad_box(self):
        for mode,case in [("r1-global","invalid"),("r5-global","detector_failure")]:
            with self.subTest(case=case),setup([mode],overflow=case) as (p,cfg,resume,stub):
                f=resume()
                f.propose()
                if "D" in cfg["steps"]:
                    f.detect()
                f.verify()
                self.assertEqual(s.export(f.j,cfg)["outcomes"],{"incomplete":1})
                failures=[r for r in s.stream_rows(p/"attempts.jsonl") if r.get("outcome") in ("invalid","failed")]
                self.assertTrue(failures)

    def test_tiles_and_tamper(self):
        with setup(["reading"],tiled=True) as (p,cfg,resume,stub):
            f=resume()
            f.propose()
            f.verify()
            self.assertEqual(stub.calls["read"],5)
            self.assertEqual(s.tiles(f.full)[-1],[64,40,160,100])
            s.export(f.j,cfg)
            row,=s.stream_rows(p/"predictions.jsonl")
            self.assertEqual(len(row["nodes"]),5)
            (p/row["source_ref"]).write_bytes(b"tamper")
            with self.assertRaises(ValueError):
                resume()

    def test_ocr_limit_expansion(self):
        with setup(["ocr-reading"],overflow="hints",depth=1) as (p,cfg,resume,stub):
            f=resume()
            f.propose()
            f.verify()
            self.assertEqual(stub.calls["read"],5)
            self.assertEqual(stub.prompts[0]["available_hints"],60)
            self.assertEqual(stub.prompts[0]["shown_hints"],48)
            self.assertEqual(s.export(f.j,cfg)["outcomes"],{"incomplete":1})

    def test_cli_simulated_three_processes(self):
        with tempfile.TemporaryDirectory(dir=s.HERE/".local") as d:
            dest=Path(d)/"mock"
            mock=Stub()
            mock.environment={"test":"stub"}
            mock.running=lambda:s.nullcontext(mock)
            req=SimpleNamespace(run="mock",dataset="synthetic",selection="pilot",model="Q",
                  modes=["r1-local","r5-global"],tiles=False,max_depth=2,box=.20,batch=4,limit=1)
            # Exercise the real phase dispatcher in a disposable sandbox with all runtimes replaced.
            with patch.object(s,"run_path",return_value=dest),patch.object(s,"runtime_hashes",return_value={}), \
                 patch.object(s,"lock",lambda *_:s.nullcontext()), \
                 patch.object(s.base,"Detector",return_value=mock),patch.object(s.v,"Server",return_value=mock), \
                 patch.object(s.base,"monitor",lambda *_:s.nullcontext()):
                s.prepare(req)
                self.assertFalse((dest/"predictions.jsonl").exists())
                for stage in ("propose","D","verify"):
                    s.execute("mock",stage)
                self.assertEqual(s.read(dest/"record_status.json")["outcomes"],{"ok":2})
                tries=s.sha(dest/"attempts.jsonl")
                s.execute("mock","verify")
                self.assertEqual(s.sha(dest/"attempts.jsonl"),tries)

    def test_input_contracts(self):
        with self.assertRaises(ValueError):
            s.clean_name("book. bag.")
        with self.assertRaises(ValueError):
            s.run_path("../unsafe")
        for dataset in ("public","synthetic","tum","ego"):
            if (s.HERE/"inputs"/(dataset+".jsonl")).exists():
                self.assertTrue(s.base.sources(dataset,"pilot"))


if __name__=="__main__":
    unittest.main(verbosity=2)
