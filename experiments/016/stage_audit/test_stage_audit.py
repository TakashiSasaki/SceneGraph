"""Mock all model calls inside an ephemeral ledger and replay with the production CPU code."""
from collections import Counter
from contextlib import contextmanager,redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import requests

import replay as rp
import observations as obs
import scales
import collect_stage as app
from replay import s,read,lines,digest,sha
from test_staged import Stub,forbidden
from stage_v2 import InventoryServer


class StubServer(Stub,InventoryServer):
    raw_call = InventoryServer.call

    def __init__(self,root,m,overflow):
        super().__init__(overflow)
        self.m = m
        self.folder = root/"servers"/(m+"-012345abcdef")
        self.url = "http://fixture.invalid"
        self.client = SimpleNamespace(post=self.post)
        i = 0 if m=="Q" else 2
        self.model,projection = [x["path"] for x in s.v.WEIGHTS[i:i+2]]
        s.write(self.folder/"start.json",dict(cmd=[str(s.v.BINARY),"-m",self.model,"--mmproj",projection]))
        s.write(self.folder/"props.json",dict(model_path=self.model))

    def call(self,folder,req,data,stage):
        self.value = super().call(folder,req,data,stage)
        return self.raw_call(folder,req,data,stage)

    def post(self,url,**kw):
        r = requests.Response()
        r.status_code = 200
        r._content = s.packed(dict(model=self.model,choices=[dict(message=dict(content=self.value["text"]),
                                                            finish_reason=self.value["finish_reason"])]))
        return r

    def predict(self,raw,query,path):
        if self.overflow=="detector_failure":
            raise ValueError("detector unavailable")
        size = Image.open(io.BytesIO(raw)).size
        meta = dict(query=query,image_sha256=digest(raw),input_ids=[10],offset_mapping=[[0,0]])
        np.savez_compressed(path,logits=np.zeros((1,1)),pred_boxes=np.array([[.5,.5,.5,.5]]),
                            image_size_wh=list(size),**meta)
        w,h = size
        rows = [dict(index=0,score=.5,xyxy=[w/4,h/4,3*w/4,3*h/4],decoded={"0.25":""})]
        return dict(meta,raw_sha256=sha(path),width=w,height=h,rows=rows)

    def ocr(self,folder,im,spec):
        image = rp.ocr_input(im,spec)
        tsv = "5\t1\t1\t1\t1\t1\t5\t5\t15\t10\t95\tB7"
        s.write(folder/"raw.tsv",tsv.encode())
        return dict(text="B7",normalized="b7",size=list(image.size),original=list(im.size),
                    words=rp.ocr.words(tsv,*image.size,spec["angle"]),processed_sha256=digest(image.tobytes()))


@contextmanager
def demo(m="G",overflow=None):
    tmp = rp.HERE/".local"
    tmp.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=tmp) as f, patch.object(s.base,"Detector",forbidden), \
         patch.object(s.v,"Server",forbidden),patch.object(s.base,"monitor",forbidden), \
         patch.object(s.base,"check_model_files",forbidden),patch.object(requests.Session,"send",forbidden), \
         patch("sg_log.os.fsync",return_value=None):
        folder = Path(f)/"mock"
        photo = Path(f)/"mock.png"
        Image.new("RGB",(160,100),"white").save(photo)
        source = dict(id="demo",clip_id="test",frame_id="test:00000000",t_ms=0,time_s=0,
                      path=photo.relative_to(rp.ROOT).as_posix(),sha256=sha(photo))
        cfg = dict(sources=[source],model=m,modes=list(s.MODES),conditions=[s.condition(m,k) for k in s.MODES],
                   mock=True,batch=3,tiles=False,max_depth=1,box=.2,ocr_specs=dict(rp.ocr.configs()))
        s.register(folder,cfg)
        cfg = read(folder/"manifest.json")["config"]
        j = s.Journal(folder,digest(cfg))
        stub = StubServer(folder,m,overflow)
        frame = s.Frame(j,cfg,source,photo.read_bytes(),stub,lambda:stub,stub.ocr)
        frame.propose()
        frame.detect()
        frame.verify()
        s.export(j,cfg)
        yield rp.Archive(folder),source


class Tests(unittest.TestCase):
    def test_both_models(self):
        for model in "QG":
            with self.subTest(model=model),demo(model) as (arc,frame):
                events = rp.replay(arc)
                rows,info = obs.frame_cases(arc,frame)
                self.assertEqual(len(rows),10)
                self.assertEqual(info["names"],["tea strainer","wooden spoon"])
                self.assertEqual(len(events),len(arc.tasks))
                self.assertEqual(info["scheduled_queries"],4)
                self.assertTrue(all(r["outcome"]=="ok" for r in rows))
                self.assertEqual(Counter(r["method"] for r in rows),dict(single_vlm=6,vlm_ocr=1,vlm_dino=3))
                self.assertEqual(sum(e["stage"]=="grounding" for e in events),4)
                self.assertEqual(info["ocr_words"],5)
                self.assertEqual(info["graphs"][s.condition(model,"r1-global")]["groups"],
                                 info["graphs"][s.condition(model,"r1-local")]["groups"])
                self.assertTrue(any(n["decoded"]["0.25"]=="" for n in info["pools"]["r5-pool"]["nodes"]))

    def test_failures(self):
        for case in ("repeat","invalid","detector_failure","relationships"):
            with self.subTest(case=case),demo(overflow=case) as (arc,frame):
                events = rp.replay(arc)
                rows,_ = obs.frame_cases(arc,frame)
                if case=="relationships":
                    self.assertTrue(any(e["outcome"]=="truncated" for e in events))
                    self.assertTrue(all(r["outcome"]=="ok" for r in rows))
                    continue
                expected = "vlm_dino" if case=="detector_failure" else "single_vlm"
                broken = [r for r in rows if r["method"]==expected and r["level"]!="reading"]
                self.assertTrue(all(r["outcome"]=="incomplete" and not r["nodes"] and r["blocked_by"] for r in broken))
                self.assertTrue(all(r["outcome"]=="ok" for r in rows if r["method"]!=expected))
                if case=="repeat":
                    self.assertGreater(sum(r["partial_nodes"] for r in broken),0)

    def test_v2_open_vocabulary_and_legacy_risk(self):
        with demo(overflow="legacy") as (arc,frame):
            events = rp.replay(arc)
            checked = [e["legacy_check"] for e in events if e["stage"]=="objects"]
            self.assertEqual(len(checked),2)
            self.assertTrue(all(v["would_reject_015"] and v["items"]==1 for v in checked))
            self.assertEqual(obs.stage_counts(events)["objects"]["legacy_diagnostic"]["would_reject_015"],2)
            rows,_ = obs.frame_cases(arc,frame)
            self.assertTrue(all(r["outcome"]=="ok" and r["nodes"] for r in rows
                                if r["condition"].startswith("R1-G-staged")))
            self.assertEqual(rows[0]["nodes"][1]["label"],"tea strainer")
            self.assertTrue(all(r["outcome"]=="ok" for r in rows if r["method"]=="vlm_dino"))

    def test_allowlist(self):
        previous = rp.variants.FAMILIES["staged"].copy()
        with rp.render_names() as names:
            self.assertEqual(names,["render-stage-Q-v2","render-stage-G-v2"])
            self.assertFalse(set(names)&set(previous))
            self.assertEqual(list(rp.variants.FAMILIES["staged"]),names)
        self.assertEqual(rp.variants.FAMILIES["staged"],previous)

    def test_tamper(self):
        with demo() as (arc,frame):
            path = next(arc.folder.rglob("raw.npz"))
            path.write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError,"bad artifact"):
                rp.replay(arc)

    def test_wrong_parent(self):
        with demo() as (arc,frame):
            arc.tasks["r5-pool/demo"]["meta"]["dependencies"] = []
            with self.assertRaisesRegex(ValueError,"invalid dependency"):
                rp.replay(arc)

    def test_nominal_stage_tables(self):
        # Models are mocked. Real baseline observations are replayed only for the existing-control checks.
        fake = {}
        for m in "QG":
            with demo(m) as (arc,frame):
                fake[m] = obs.frame_cases(arc,frame)[0]
        for dataset in ("render","tum"):
            with self.subTest(dataset=dataset),redirect_stdout(io.StringIO()):
                pilot,rows,pins = obs.base_cases(dataset)
                for m in "QG":
                    for source in pilot["sources"]:
                        for sample in fake[m]:
                            row = dict(sample,**source)
                            row["task_id"] = row["task_id"].replace("/demo","/"+source["id"])
                            rows.append(row)
                states = scales.state_summary(rows)
                result,data = scales.render_score(rows,pins) if dataset=="render" else scales.tum_score(rows)
                self.assertEqual(len(result["comparisons"]),len(list(obs.contrasts(dataset))))
                self.assertEqual(len(result["groups"]),len(states)-4)
                report = app.markdown(dataset,dict(proof={"runs":{}},states=states,results=result))
                self.assertIn(b"R5-G-D-G-local",report)
                temp = rp.HERE/".local"
                with TemporaryDirectory(dir=temp) as f:
                    folder = Path(f)
                    app.preserve(folder,data,True)
                    app.preserve(folder,data,False)
                    (folder/next(iter(data))).write_bytes(b"tamper")
                    self.assertRaises(ValueError,app.preserve,folder,data,False)


if __name__=="__main__":
    unittest.main()
