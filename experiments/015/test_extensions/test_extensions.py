"""Small CPU-only integration tests. No independent input or actual model is used."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

from selection import HERE,PENDING,resolve,summary,outputs
import run
import score
import sg_log as log
import graphs
import dispatch as x
import detector as d
import detector_extras as dx
import combinations as c
import vision
from test_detector import stub_prediction
from test_combinations import SimulatedVLM,node,source

ORIGINAL=[node("n1","person",[.10,.10,.50,.85]),node("n2","hat",[.20,.10,.30,.24])]
DETECTED=[node("n1","person",[.12,.10,.50,.85]),node("n2","hat",[.21,.10,.30,.24])]
GT=dict(id="cpu",group="wearing",subject=ORIGINAL[0],object=ORIGINAL[1],predicate="wearing")


def mock_raw(folder,obj):
    body=log.packed(obj)
    log.write(folder/"response.bin",body)
    return dict(**obj,response_sha256=log.digest(body))


class Server(SimulatedVLM):
    def call(self,folder,req,image,stage):
        return mock_raw(folder,super().call(folder,req,image,stage))


class Model:
    environment={"mock":True}

    def predict(self,raw,query,path):
        obj=stub_prediction(raw,query)
        np.savez_compressed(path,query=query,image_sha256=obj["image_sha256"],
                            pred_boxes=np.array([[.25,.25,.2,.2],[.6,.5,.1,.1]]),
                            logits=np.ones((2,1)),offset_mapping=np.array([[0,len(query)]]))
        return dict(obj,raw_sha256=log.sha(path))


def make_source(root):
    item=source()
    cfg=dict(phase="fixture",sources=[item],conditions=list(run.catalog.catalog()))
    fp=log.digest(cfg)
    log.write(root/"manifest.json",dict(config=cfg,config_sha256=fp,run_id=root.name))
    j=log.Journal(root,fp)
    run.run_core.plan_sources(j,[item])
    raw=c._read(item)
    for m in "QG":
        for stage in ("objects","joint","description"):
            value={"text":"wearing"} if stage=="description" else dict(nodes=ORIGINAL,data=dict(edges=[]))
            j.execute(f"{m}/{stage}/cpu",dict(model=m,stage=stage),lambda f:mock_raw(f,value))
    parents=x.rd._base_plan(j,item)
    for key,q in zip(parents,d.QUERIES,strict=True):
        x.rd._query(j,Model,key,raw,q)
    x.rd._reduce(j,"D00","cpu",parents,lambda:dict(status="ok",nodes=DETECTED))
    for m in "QG":
        requests,_=graphs.expand(j,item,m)
        for key,(req,_,stage,_) in requests.items():
            j.execute(key,req,lambda f:mock_raw(f,dict(data=dict(edges=[]))))
    graphs.assemble(j,[item])
    return run.Source(root)


def selected(d=None,h=None,t=None,ids=None):
    return dict(mode="reviewed",sample_ids=ids or ["cpu"],detector=d,hybrid=h,triple=t)


class Plan(unittest.TestCase):
    def test_smaller_common_scope(self):
        ids=[f"dummy{i}" for i in range(60)]
        sample=ids[::3]
        plan=resolve(dict(mode="pending_review",sample_ids=sample,**PENDING),ids,sample,"test")
        counts=summary(plan)["by_family"]
        self.assertEqual(counts,{"V00":180,"V01":180,"V02":180,"V03":20,"BUD1":480,"BUD2":360,
                                 "D07":60,"H05":240,"T03":480})
        self.assertTrue(all(r["v03"]==(r["id"] in sample) and not r["t02"] for r in plan["records"]))
        plan=resolve(selected(t="T02",ids=sample),ids,sample,"test")
        self.assertEqual(sum(k.startswith("graph/T02-") for k in outputs(plan)),160)
        self.assertEqual(sum(k.startswith("consensus/T02-") for k in outputs(plan)),80)
        self.assertTrue(all(r["id"] in sample for r in plan["records"] if r["t02"]))
        for bad in (dict(mode="pending_review",sample_ids=sample,**dict(PENDING,triple="T02")),
                    selected(ids=sample[::-1]),selected(h="H03-Q-plus1",ids=sample),
                    selected(t="T01",ids=sample)):
            with self.assertRaises(ValueError):
                resolve(bad,ids,sample,"test")
        with self.assertRaises(ValueError):
            resolve(selected(ids=ids[:8]),ids,ids[:8],"test")

    def test_dev_preview_only(self):
        dev=run.run_core.select("dev8")
        self.assertEqual(summary(run.plan_for("dev8",dev))["planned_outputs"],296)
        with self.assertRaisesRegex(ValueError,"No overrides"):
            run.plan_for("test",[{"id":"x"}],development={})
        with self.assertRaisesRegex(ValueError,"not been frozen"):
            run.plan_for("test",[{"id":"x"}],freeze=HERE/"absent-fixture-marker")

    def test_selected_families_and_aliases(self):
        from selection import DETECTOR,HYBRIDS
        for hybrid in HYBRIDS:
            p=resolve(selected(h=hybrid),["cpu"],["cpu"],"fixture")
            for m in "QG":
                self.assertTrue(any(k.startswith(hybrid[:3]+"-"+m+"-") for k in p["records"][0]["graphs"]))
        for variant,view in DETECTOR.items():
            p=resolve(selected(d=variant),["cpu"],["cpu"],"fixture")
            self.assertIn(view,p["detector_views"])
        self.assertEqual(x.query_groups(["D02-text035"]),{"D02-text035":["D01-forward"]})

    def test_development_parity(self):
        # Inspect the selected candidate sets, parent roles, crops and budget counts
        # against the development implementation without dispatching any calls.
        class Fixture:
            def __init__(self):
                self.data={}
                self.tasks={}
            def result(self,key):
                return self.data[key]
        j=Fixture()
        i="cpu"
        raw=c._read(source())
        for name,values in (("OQ",ORIGINAL),("OG",ORIGINAL),("JQ",ORIGINAL),("JG",ORIGINAL),("D",DETECTED)):
            third=node("n3","bottle" if name=="D" else "cup",[.55,.6,.68,.7])
            extra=[node("n4","dog",[.77,.7,.86,.8])] if name!="D" else []
            j.data[graphs.source_ids(name,i)[0]]=dict(nodes=values+[third]+extra)
        for k,q in enumerate(d.QUERIES):
            j.data[f"D00/cpu/{k}"]=stub_prediction(raw,q)
        for code,variant in (("D07","D07-full-tiles"),("D03","D03-020")):
            j.data[code+"/cpu"]={variant:dict(status="ok",nodes=DETECTED)}
            j.tasks[code+"/cpu"]={}
        pools=graphs.pools(j,i)
        for m in "QG":
            answers={}
            om,dinos=pools["O"+m],pools["D"]
            for k,spec,im,stage,meta in c._questions(i,m,raw,om,dinos):
                tid="fake/"+k
                answers[k]=tid
                j.tasks[tid]={"meta":meta}
                j.data[tid]=SimulatedVLM(m,None).call(None,spec,im,stage)
            for n in c._unmatched(om,dinos):
                tid=c._dkey(i,m,n)
                crop,rect,_=vision.crop(raw,[n],.20)
                j.data[tid]=stub_prediction(crop,"a "+n["label"]+".")
                j.tasks[tid]={"meta":{"rect":rect}}
            with patch.object(c,"_select_names",side_effect=lambda p,n: ([],list(n))),patch.object(
                    d,"select",return_value={"nodes":[],"status":"ok"}):
                baseline=c._variants(j,i,m,pools,answers,(960,640),True)
                sizes=(960,640)
                actual=x.make_sets(j,i,m,pools,answers,sizes,list(baseline))
                self.assertEqual(set(actual),set(baseline))
                for k in baseline:
                    self.assertEqual(set(actual[k]["parents"]),set(baseline[k]["parents"]),k)
                    for field in ("nodes","log","static","mode","pairs"):
                        self.assertEqual(actual[k][field],baseline[k][field],k+" "+field)


class Execution(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.stack=contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.stack.enter_context(patch.object(run.run_core,"monitor",return_value=contextlib.nullcontext()))
        self.stack.enter_context(patch.object(vision,"Server",Server))
        self.stack.enter_context(patch.object(x.d,"Detector",Model))
        self.source=make_source(self.root/"parent")
        self.folder=self.root/"ext"
        self.folder.mkdir()

    def open(self,decision,resume=False):
        plan=resolve(decision,["cpu"],["cpu"],"fixture")
        self.cfg=dict(**self.source.config,source_run=self.source.run_id,source_sha256=self.source.hashes,
                      source_config_sha256=self.source.fp,kind="scoped-extensions",plan=plan,
                      code={k:log.sha(run.EXP/k) for k in run.FILES})
        return run.open_run(self.folder,self.cfg,self.source,resume)

    def test_empty_resume_and_reuse(self):
        sel=selected(h="H05-D-recrop",t="T03")
        j=self.open(sel)
        run.execute(j,self.cfg,["prepare","D"])
        snap=score.Snapshot(self.folder,self.source)
        self.assertFalse(score.audit(snap)["terminal"])
        with self.assertRaisesRegex(ValueError,"Complete scoped"):
            score.evaluate(snap,[GT])
        with self.assertRaisesRegex(ValueError,"Changed scope"):
            self.open(selected(t="T02"),True)
        j=self.open(sel,True)
        run.execute(j,self.cfg,["Q","G","assemble"])
        snap=score.Snapshot(self.folder,self.source)
        result=score.evaluate(snap,[GT])
        self.assertTrue(result["inventory"]["terminal"])
        self.assertGreater(result["inventory"]["external_references"],0)
        self.assertEqual(result["first"],result["selected"])
        self.assertEqual(result["first"]["phrase"]["summary"]["V03"]["images"],1)
        self.assertIn("BUD1-G-OM:F",result["first"]["rows"])
        self.assertIn("T03-Q-noD:F-agree",result["first"]["rows"])
        self.assertFalse(any(k.startswith(("D07/","graph/T02","combo/H09")) for k in j.local))
        self.assertEqual(sum(k.startswith("V03/cpu/") for k in j.local),10)
        before=run.seal(self.folder)
        j=self.open(sel,True)
        run.execute(j,self.cfg,["D"])
        run.execute(j,self.cfg,["Q","G","assemble"])
        self.assertEqual(run.seal(self.folder),before)
        self.assertEqual(run.seal(self.source.folder),self.source.hashes)
        self.assertEqual(log.packed(result),log.packed(score.evaluate(score.Snapshot(self.folder,self.source),[GT])))
        fs=next(self.folder.glob("raw/*/*/raw.npz"))
        fs.write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError,"Corrupt extension"):
            score.Snapshot(self.folder,self.source)

    def test_t02_only(self):
        j=self.open(selected(t="T02"))
        run.execute(j,self.cfg,["D"])
        run.execute(j,self.cfg,["Q","G","assemble"])
        result=score.evaluate(score.Snapshot(self.folder,self.source),[GT])
        self.assertIn("T02-QGD:union",result["selected"]["rows"])
        self.assertNotIn("T03-Q-noD",result["selected"]["rows"])
        self.assertNotIn("D00/cpu",j.local["graph/T02-Q-QG/cpu"]["parent_task_ids"])
        self.assertIn("D00/cpu",j.local["graph/T02-G-QGD/cpu"]["parent_task_ids"])
        self.assertEqual(run.seal(self.source.folder),self.source.hashes)

    def test_pending_d07(self):
        def stub(pred,labels,**kwargs):
            return dict(trace=[],nodes=[],status="ok")
        j=self.open(dict(mode="pending_review",sample_ids=["cpu"],**PENDING))
        with patch.object(dx,"select",stub):
            run.execute(j,self.cfg,["D"])
        self.assertEqual(sum(k.startswith("D07/cpu/") for k in j.local),40)
        self.assertNotIn("D07-tiles",j.result("D07/cpu"))
        self.assertFalse(any(k.startswith(("D02/","D03/","D08/")) for k in j.local))
        run.execute(j,self.cfg,["Q","G","assemble"])
        result=score.evaluate(score.Snapshot(self.folder,self.source),[GT])
        self.assertIn("D07-full-tiles",result["selected"]["detector"]["rows"])

    def test_chosen_tiling_control(self):
        j=self.open(selected(h="H10-low"))
        with patch.object(dx,"sweeps",return_value={"D03-020":dict(status="ok",nodes=DETECTED)}):
            run.execute(j,self.cfg,["D"])
        run.execute(j,self.cfg,["Q","G","assemble"])
        self.assertEqual(sum(k.startswith("solo/") for k in j.local),8)
        self.assertFalse(any("per-class" in k for k in j.local))
        result=score.evaluate(score.Snapshot(self.folder,self.source),[GT])
        self.assertIn("X02-Q-tiles",result["first"]["rows"])

    def test_reviewed_text_control_and_h11(self):
        j=self.open(selected(d="D02-D-text15",h="H11-S1-recheck"))
        with patch.object(d,"select",return_value={"nodes":[],"status":"ok"}):
            run.execute(j,self.cfg,["D"])
        self.assertIn("D01/cpu/forward",j.local)
        self.assertNotIn("D01/cpu/reverse",j.local)
        self.assertEqual(set(j.result("D02/cpu")),{"D02-text015"})
        run.execute(j,self.cfg,["G","Q","assemble"])
        result=score.evaluate(score.Snapshot(self.folder,self.source),[GT])
        self.assertIn("H11-Q-S1-recheck:own",result["selected"]["rows"])
        self.assertNotIn("T03-Q-noD",result["selected"]["rows"])
        self.assertNotIn("T02-G-QG",result["selected"]["rows"])

    def test_failed_v03_is_not_an_empty_prediction(self):
        class Broken(Model):
            def predict(self,raw,query,path):
                if " holding " in query:
                    raise ValueError("synthetic failure")
                return super().predict(raw,query,path)
        j=self.open(selected())
        with patch.object(x.d,"Detector",Broken):
            run.execute(j,self.cfg,["D"])
        run.execute(j,self.cfg,["Q","G","assemble"])
        result=score.evaluate(score.Snapshot(self.folder,self.source),[GT])
        self.assertEqual(result["inventory"]["local_failures"]["failed"],2)
        self.assertEqual(result["first"]["phrase"]["rows"]["V03"][0]["state"],"upstream_failed")
        self.assertEqual(result["first"]["phrase"]["rows"]["V01"][0]["state"],"ok")
        self.assertTrue(result["inventory"]["terminal"])

    def test_budgets_and_no_d_independent(self):
        pools=graphs.pools(self.source_adapter(),"cpu")
        pools["D"]=None
        pools["OQ+D"]=None
        specs=x.make_sets(None,"cpu","Q",pools,{},(100,100),
                          ["T02-Q-QG","T02-Q-QGD","BUD1-Q-D","BUD2-Q-OM"])
        self.assertIsNotNone(specs["T02-Q-QG"]["nodes"])
        for k in ("T02-Q-QGD","BUD1-Q-D","BUD2-Q-OM"):
            self.assertIsNone(specs[k]["nodes"])

    def source_adapter(self):
        class Read:
            def result(inner,k):
                return self.source.result(k,False)
        return Read()


if __name__=="__main__":
    unittest.main()
