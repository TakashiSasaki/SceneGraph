"""No model calls. Exercise I5/I6 with a stand-alone synthetic, immutable DINO source."""
from collections import Counter
from copy import deepcopy
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import requery as q


def forbidden(*args,**kwargs):
    raise AssertionError("real model or GPU access")


class Runtime:
    def __init__(self):
        self.count=Counter()
        self.fail_one=False
        self.truncate=False

    def predict(self,raw,query,path):
        self.count["D"]+=1
        if self.fail_one:
            self.fail_one=False
            raise ValueError("synthetic missing proposal")
        q.write(path,b"fixture")
        im=Image.open(io.BytesIO(raw))
        active=im.getpixel((0,0))[0]%2
        words=[dict(score=.29,index=11,xyxy=[1,2,4,6],decoded={"0.25":"box"})] if active else []
        return dict(image_sha256=q.digest(raw),query=query,raw_sha256=q.sha(path),
                    rows=words,width=10,height=10)

    def call(self,folder,spec,raw,stage):
        assert stage=="question" and spec["image_sha256"]==q.digest(raw)
        assert spec["question"]["at_ms"]>=int(spec["frame_id"].split(":")[1])*1000
        self.count[spec["method"]]+=1
        q.write(folder/"response.bin",b"mock")
        if self.truncate:
            self.truncate=False
            return dict(_outcome="truncated",text="ignore incomplete reply")
        item=dict(label="box",color="blue",text="B4",location="on the desk",
                  parent="desk",predicate="on",parent_bbox=[0,0,900,900])
        if spec["method"].startswith("I6-D-"):
            item.update(id="d11")
        else:
            item.update(bbox=([100,200,400,600] if spec["model"]=="Q" else [200,100,600,400]))
        return dict(data=dict(items=[item],more=False))


class QueryTests(unittest.TestCase):
    def setUp(self):
        root=q.HERE/".local"
        root.mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for p in (patch.object(q,"ROOT",self.root),patch.object(q,"folder",lambda name:self.root/name),
                  patch.object(q.base,"Detector",forbidden),patch.object(q.v,"Server",forbidden),
                  patch.object(q.base,"monitor",forbidden),patch.object(q.base,"check_model_files",forbidden)):
            p.start()
            self.addCleanup(p.stop)
        self.parent=self.root/"fixed"
        self.dest=self.root/"fresh"
        self.runtime=Runtime()
        self.clip=dict(clip_id="cam",kind="video",offset_ms=0)
        self.ask=dict(query_id="cam-q03",text="箱を最後に見た場所",at_ms=8000,segment="cam")
        self.raw={}
        self.rows=[]
        assets=[]
        preds=[]
        refs=[]
        for i in range(11):
            key=f"cam:{i:08d}"
            f=dict(frame_id=key,clip_id="cam",number=i,t_ms=i*1000,size=[10,10],scene_id="office",
                   split="development",time_scope="independent",through_ms=None,selected=["untrusted"],
                   difference=i/12+1,sharpness=i+1,sources_sha256="mock",pts=i,time_base="1/1")
            png=io.BytesIO()
            im=Image.new("RGB",(10,10),(i,2,3))
            f["rgb_sha256"]=q.digest(im.tobytes())
            im.save(png,format="PNG")
            self.raw[key]=png.getvalue()
            self.rows.append(f)
            rel=f"{i}.png"
            q.write(self.root/rel,self.raw[key])
            source=dict(id=f"row{i}",frame_id=key,t_ms=i*1000,time_s=i,clip_id="cam",
                        path=rel,sha256=q.digest(self.raw[key]))
            assets.append(source)
            nodes=[dict(id="x",label="box",kind="container",bbox=[.1,.2,.4,.6],text="",color="")]
            response=dict(outcome="ok",result=dict(nodes=nodes if i in (5,7,10) else [],edges=[]))
            info=dict(run_id="fixed",source_ref=f"response-{i}.json",condition="R2-low",
                      task_id=f"R2-low/row{i}",outcome="ok")
            # Intentionally omit all responses after the deadline. Looking them up would fail.
            if i<=8:
                q.write(self.parent/info["source_ref"],response)
                refs.append(dict(kind="response",task_id=info["task_id"],path=info["source_ref"],
                            artifact_id=f"ref{i}",sha256=q.sha(self.parent/info["source_ref"])))
            preds.append(dict(source,**info,**response["result"]))
        cfg=dict(dataset="ego",sources=assets)
        q.write(self.parent/"manifest.json",dict(config=cfg,config_sha256=q.digest(cfg)))
        for name,items in [("artifacts",refs),("predictions",preds)]:
            q.write(self.parent/(name+".jsonl"),b"".join(q.packed(x)+b"\n" for x in items))
        self.prefix=q.prefix_rows(self.rows,self.clip,self.ask["at_ms"])

    def before(self):
        return q.baseline("fixed","ego",self.prefix,self.ask,"R2-low")

    def config(self,methods=q.METHODS,seed=True):
        plan=q.plan_question(self.ask,self.prefix,methods,self.before() if seed else None)
        return dict(mock=True,methods=list(methods),plans=[plan],box=.20,
                    frames={r["frame_id"]:r for r in self.prefix})

    def stage(self,cfg,stage,budget=None,root=None):
        j=q.Journal(root or self.dest,q.digest(cfg))
        q.register(j,cfg)
        work=q.stage_jobs(j,cfg,stage,budget)
        pictures=[(f,self.raw[f["frame_id"]]) for f in self.prefix if f["frame_id"] in work]
        q.dispatch(j,cfg,work,pictures,lambda:self.runtime,lambda:self.runtime)
        q.export(j,cfg)
        return j

    def test_prefix_and_top_three_union(self):
        self.assertEqual(len(self.rows),11)
        self.assertEqual(len(self.prefix),9)
        self.assertTrue(all(x["through_ms"]==8000 for x in self.prefix))
        self.assertTrue(all("untrusted" not in r["selected"] for r in self.prefix))
        before=self.before()
        ranked=before["result"]["ranked"]
        self.assertEqual([z["last_seen_ms"] for z in ranked],[7000,5000])
        cfg=self.config()
        plan=cfg["plans"][0]
        self.assertEqual(len(plan["windows"]),7)
        self.assertEqual(len(set(plan["windows"])),7)
        self.assertEqual(max(x["stop"] for x in plan["anchors"]),8000)
        self.assertEqual(len(plan["full"]),9)
        fake=deepcopy(before)
        fake["result"]["ranked"]=ranked*2
        self.assertEqual(len(q.plan_question(self.ask,self.prefix,q.METHODS,fake)["anchors"]),3)
        with self.assertRaises(ValueError):
            q.plan_question(self.ask,self.rows,q.METHODS,before)

    def test_requery_budget_failure_and_idempotence(self):
        locked={p:q.sha(p) for p in self.parent.iterdir()}
        cfg=self.config()
        q.register_run(self.dest,cfg)
        with self.assertRaises(ValueError):
            self.stage(cfg,"Q")
        self.stage(cfg,"D",budget=3)
        self.assertEqual(self.runtime.count["D"],3)
        self.stage(cfg,"D")
        self.assertEqual(self.runtime.count["D"],9)
        self.stage(cfg,"Q",budget=2)
        self.assertFalse((self.dest/"answers.jsonl").exists())
        self.stage(cfg,"Q")
        self.assertEqual(len(q.snapshot(self.dest/"answers.jsonl")),3)
        self.stage(cfg,"G")
        records=q.snapshot(self.dest/"answers.jsonl")
        self.assertEqual(len(records),6)
        self.assertEqual(self.runtime.count["I5-G"],7)
        self.assertEqual(self.runtime.count["I6-Q"],9)
        self.assertEqual(self.runtime.count["I6-D-Q"],4)
        self.assertEqual(self.runtime.count["I6-D-G"],4)
        for r in records:
            self.assertEqual(r["state"],"candidate")
            for group in r["ranked"]:
                for e in group["evidence"]:
                    self.assertLessEqual(e["t_ms"],8000)
                    self.assertEqual(e["bbox"],[.1,.2,.4,.6])
                    self.assertEqual(q.sha(self.dest/e["source_ref"]),e["sha256"])
        counts=self.runtime.count.copy()
        old=q.sha(self.dest/"answers.jsonl")
        for phase in ("D","Q","G"):
            self.stage(cfg,phase)
        self.assertEqual(self.runtime.count,counts)
        self.assertEqual(q.sha(self.dest/"answers.jsonl"),old)
        self.assertEqual(locked,{p:q.sha(p) for p in self.parent.iterdir()})

    def test_dino_and_generation_failures_are_explicit(self):
        cfg=self.config(["I6-D-Q","I6-Q"],False)
        q.register_run(self.dest,cfg)
        self.runtime.fail_one=True
        self.stage(cfg,"D")
        self.runtime.truncate=True
        self.stage(cfg,"Q")
        records=q.snapshot(self.dest/"answers.jsonl")
        self.assertEqual(records[0]["state"],"incomplete")
        self.assertEqual(records[0]["counts"]["upstream_failed"],1)
        # The first detector failed. On this same frame the direct VLM is the first
        # model that actually receives a request, so its independent reply truncates.
        self.assertEqual(records[1]["state"],"incomplete")
        self.assertEqual(records[1]["counts"]["truncated"],1)
        self.assertEqual(records[1]["counts"]["vlm_frames"],8)

    def test_no_seed_and_multiple_questions(self):
        cfg=self.config(["I5-Q","I6-Q","I6-D-Q"])
        other=dict(self.ask,query_id="cam-q99")
        seed=self.before()
        seed["result"]["ranked"]=[]
        cfg["plans"].append(q.plan_question(other,self.prefix,cfg["methods"],seed))
        q.register_run(self.dest,cfg)
        self.stage(cfg,"D")
        self.stage(cfg,"Q")
        # Same prompt and pixels, independent observations for the second question.
        self.assertEqual(self.runtime.count["D"],18)
        self.assertEqual(self.runtime.count["I6-Q"],18)
        self.assertEqual(self.runtime.count["I5-Q"],7)
        records=q.snapshot(self.dest/"answers.jsonl")
        self.assertEqual(len(records),6)
        self.assertEqual(records[3]["state"],"no_seed")

    def test_bad_inputs_rejected(self):
        with self.assertRaises(ValueError):
            self.config(["I5-Q"],False)
        with self.assertRaises(ValueError):
            q.box("G",[100,900,0,999])
        with self.assertRaises(ValueError):
            q.plan_question(dict(self.ask,segment="another"),self.prefix,["I6-Q"])
        cfg=self.config()
        cfg["frames"]["cam:00000001"]["t_ms"]=10000
        q.register_run(self.dest,cfg)
        with self.assertRaises(ValueError):
            q.stage_jobs(q.Journal(self.dest,q.digest(cfg)),cfg,"D",None)
        q.write(self.parent/"response-4.json",dict(outcome="changed"))
        with self.assertRaises(ValueError):
            self.before()


if __name__=="__main__":
    unittest.main(verbosity=2)
