"""Artificial detections, texts and vectors only. Never launch a model or open probe answers."""
from contextlib import nullcontext,redirect_stdout
from io import StringIO
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import scene_plan as plan
import run_scene as worker
import evaluate_scene as scoring
import retrieve
import numpy as np
sys.path.insert(0,str(plan.EXP))
import recognition as rec


def node(label="box",bbox=(0,0,.5,.5),ident="n1"):
    return dict(id=ident,label=label,kind="item",text="",color="",bbox=list(bbox))


def source(key,clip="a",stamp=0):
    return dict(id="i"+key,sha256=key,frame_id=key,clip_id=clip,t_ms=stamp,time_s=stamp/1000)


def records(inputs):
    return [dict(**s,condition=c,task_id=c+"/"+s["id"],outcome="ok",edges=[],
                 nodes=[] if c in plan.CAPTIONS else [node()],text="visible" if c in plan.CAPTIONS else "")
            for s in inputs for c in plan.CONDITIONS]


def frame(key):
    return dict(frame_id=key,clip_id="clip",group_id="group",source_frame=0,t_ms=0)


class FakeServer:
    def __init__(self,m,folder):
        self.m = m

    def running(self):
        return nullcontext(self)

    def call(self,folder,spec,raw,method):
        if method=="description":
            return dict(text="a blue box")
        return dict(data=dict(nodes=[node(bbox=[0,0,500,500])],edges=[]))


class FakeDetector:
    environment = {"type":"test"}

    def predict(self,data,query,path):
        box = dict(decoded={"0.25":"box"},score=.8,xyxy=[0,0,5,5],index=0)
        return dict(query=query,width=10,height=10,rows=[box] if "box." in query else [])


class SceneTests(unittest.TestCase):
    def test_private_manifest(self):
        table = plan.manifest()
        self.assertEqual(plan.rows(plan.MANIFEST),table)
        self.assertEqual(len(table),36)
        self.assertEqual(len(set(x["clip_id"] for x in table)),11)
        self.assertEqual(len(plan.questions()),72)
        for x in table:
            self.assertEqual(set(x),{"id","clip_id","frame_id","sha256","path","t_ms","time_s"})
            self.assertEqual(x["path"].split("/")[-1],x["sha256"]+".png")
        self.assertEqual(plan.CONDITIONS,rec.CONDITIONS)
        if (plan.HERE/".local").is_dir():
            with patch.object(rec,"HERE",plan.HERE):
                self.assertEqual(rec.sources("independent","all"),table)

    def test_stages(self):
        worker.validate_stages(["D"])
        worker.validate_stages(["Q","G","verifyQ","verifyG"])
        for stages in ([],["D","G"],["G","G"],["dev"]):
            with self.assertRaises(ValueError):
                worker.validate_stages(stages)
        for name in ("..","dir/data","x.y",""):
            with self.assertRaises(ValueError):
                plan.run_folder(name)

    def test_history_clock_and_missing(self):
        inputs = [source("a",stamp=3000),source("b",stamp=2000),source("c",stamp=1000),
                  source("d","b",5000)]
        data = records(inputs)
        result = retrieve.build_index(inputs,data)
        idx = result["index"]["R1-Q"]
        self.assertEqual(idx["a"][0]["previous"]["key"],"b")
        self.assertEqual(idx["b"][0]["previous"]["key"],"c")
        self.assertEqual(idx["b"][0]["previous"]["delta_ms"],1000)
        self.assertIsNone(idx["c"][0]["previous"])
        self.assertIsNone(idx["d"][0]["previous"])
        self.assertEqual(idx["c"][0]["position"],idx["c"][0]["history"])
        self.assertNotEqual(idx["a"][0]["position"],idx["a"][0]["history"])
        b = next(r for r in data if r["sha256"]=="b" and r["condition"]=="R1-Q")
        b.update(nodes=[],outcome="truncated")
        result = retrieve.build_index(inputs,data)
        self.assertIsNone(result["index"]["R1-Q"]["a"][0]["previous"])
        self.assertEqual(result["coverage"]["U-Q"]["outcomes"]["upstream_failed"],1)
        self.assertEqual(result["coverage"]["R1-Q"]["valid_empty"],0)
        b.update(outcome="ok")
        self.assertEqual(retrieve.build_index(inputs,data)["coverage"]["R1-Q"]["valid_empty"],1)

    def test_links(self):
        self.assertEqual(retrieve.links([node()],[node("BOX")]),{0:0})
        self.assertEqual(retrieve.links([node()],[node("book")]),{})
        self.assertEqual(retrieve.links([node(),node()],[node()]),{})
        self.assertEqual(retrieve.links([node()],[node(),node()]),{})
        self.assertEqual(retrieve.links([node()],[node(bbox=[.5,.5,1,1])]),{})

    def test_union_and_relation(self):
        a = dict(outcome="ok",nodes=[node(),node("shelf",ident="n2")],
                 edges=[dict(subject_id="n1",object_id="n2",predicate="on")])
        b = dict(outcome="ok",nodes=[node(),node("book",ident="n2")],edges=[])
        result = retrieve.union(a,b)
        self.assertEqual([n["id"] for n in result["nodes"]],["n1","n2","D/n2"])
        self.assertIn("on shelf",retrieve.position(result["nodes"][0],result))
        self.assertNotIn("on shelf",retrieve.position(result["nodes"][2],result))

    def test_invalid_recognition(self):
        inputs = [source("a")]
        data = records(inputs)
        for broken in (data[:-1],data+data[:1],data[:-1]+[{**data[-1],"outcome":"failed"}],
                        data[:-1]+[{**data[-1],"clip_id":"wrong"}]):
            with self.assertRaises(ValueError):
                retrieve.build_index(inputs,broken)

    def test_no_caption_imputation(self):
        index = {"c":{"a":[],"b":[{"position":0}],"c":[{"position":1},{"position":0}]},
                 "cap":{"a":[{"caption":2}],"b":[],"c":[{"caption":2}]}}
        ranked = retrieve.score_row(index,"c","position","cap",[.25,.5,1],["a","b","c"],False)
        self.assertEqual(ranked,[(-.75,"c",0),(-.25,"b",0)])
        tied = retrieve.score_row(index,"c","position",None,[0.,0.],["c","b","a"],False)
        self.assertEqual(tied,[(0.,"b",0),(0.,"c",0)])
        self.assertFalse(retrieve.score_row(index,"c","position",None,[0.,0.],["a","b","c"],True))

    def test_registered_frame_and_top_box_only(self):
        frames = {k:frame(k) for k in "abc"}
        index = {"R1-Q":{"a":[node(bbox=[.5,.5,1,1]),node(ident="n2")]}}
        answer = {"key":"a","kind":"text","bbox":node()["bbox"]}
        r = dict(method="e5_ja/R1-Q/label",query_id="one",form="text",order=["b","a","c"],node=[0,0,0])
        miss = scoring.measure(r,frames,answer,index)
        self.assertEqual(miss["units"]["frame"]["rank"],2)
        self.assertEqual(miss["units"]["clip"]["rank"],1)
        self.assertTrue(scoring.box_hit(miss,"pool"))
        self.assertFalse(scoring.box_hit(miss,"top3"))
        hit = scoring.measure(dict(r,node=[0,1,0]),frames,answer,index)
        self.assertTrue(scoring.box_hit(hit,"top3"))
        self.assertFalse(scoring.box_hit(hit,"top1"))
        self.assertEqual(scoring.paired([miss],[hit])["iou50_top3"]["cells"],{"gain":1})
        blank = scoring.measure(dict(r,order=[],node=[]),frames,answer,index)
        self.assertTrue(blank["abstain"])
        self.assertEqual(scoring.summarize([blank])["frame"]["mrr"],0)
        self.assertIsNone(scoring.measure(dict(r,method="e5_ja/R0-Q"),frames,answer,index)["box"])

    def test_methods(self):
        names = [m[0] for m in retrieve.methods()]
        self.assertEqual(len(set(names)),231)
        self.assertEqual(len(names),len(set(names)))
        for x,y in scoring.contrasts():
            self.assertIn(x,names)
            self.assertIn(y,names)

    def test_full_synthetic_denominators(self):
        answer = {"key":"a","kind":"object","bbox":node()["bbox"]}
        frames = {"a":frame("a")}
        idx = {c:{"a":[node()]} for c in plan.GRAPHS+plan.UNIONS}
        detail = []
        for method in scoring.METHOD:
            for form in plan.FORMS:
                hit = form=="text"
                record = dict(query_id="q",method=method,form=form,order=["a"] if hit else [],
                              node=[0] if hit else [])
                score = scoring.measure(record,frames,answer,idx)
                detail.extend(dict(score,query_id=str(q)) for q in range(plan.N))
        stats,paired = scoring.summarize_all(detail)
        self.assertEqual(len(stats),462)
        self.assertEqual(stats["text/e5_ja/U-Q/history+capQ"]["box"]["0.50"]["top1"],36)
        self.assertEqual(stats["paraphrase/e5_ja/R2-D/label"]["abstain"],36)
        self.assertEqual(paired["text->paraphrase/e5_ja/R4-Q/position"]["iou50_top1"]["cells"]["loss"],36)

    def test_fake_recognition_to_replay(self):
        with TemporaryDirectory(dir=plan.HERE) as tmp, redirect_stdout(StringIO()):
            folder = plan.Path(tmp)
            image = folder/"dummy"
            image.write_bytes(b"fixture")
            key = plan.digest(image)
            inputs = [dict(**source(key),path=image.relative_to(plan.ROOT).as_posix())]
            qs = [dict(query_id="q",form="text",ja="箱",en="box")]
            with patch.object(rec,"monitor",return_value=nullcontext()),patch.object(rec.v,"Server",FakeServer),\
                    patch.object(rec,"Detector",FakeDetector),patch.object(plan,"PLAN",image),\
                    patch.object(worker,"PLAN",image),patch.object(retrieve,"PLAN",image),\
                    patch.object(scoring,"verified",return_value=inputs),patch.object(scoring,"questions",return_value=qs):
                j = worker.prepare(rec,folder,inputs,{})
                self.assertEqual(len(j.tasks),21)
                with self.assertRaises(ValueError):
                    worker.validate_prerequisites(j,"verifyQ",inputs)
                worker.execute(rec,j,inputs,["D"])
                j = worker.prepare(rec,folder,inputs,{})
                summary = worker.execute(rec,j,inputs,["Q","G","verifyQ","verifyG"])
                self.assertEqual(summary["outcomes"],{"ok":21})
                worker.freeze(folder,summary,16)
                self.assertEqual(scoring.costs(folder)["detection/R2-D"]["attempts"],5)
                data = retrieve.build_index(inputs,plan.rows(folder/"predictions.jsonl"))
                self.assertEqual(data["coverage"]["R6-withD-Q"]["candidates"],1)
                out = retrieve.search_folder(folder,"fake")
                out.mkdir(parents=True)
                plan.create(out/"manifest.json",retrieve.header(folder,inputs,qs))
                plan.create(out/"index.json",data)
                plan.create(out/"environment.json",{"device":"cpu"})
                plan.create(out/"tokens.json",{})
                vectors = {}
                for k in ("documents","e5_ja","e5_en"):
                    matrix = np.ones((len(data["passages"]) if k=="documents" else 1,1),dtype=np.float32)
                    np.save(out/(k+".npy"),matrix)
                    vectors[k] = matrix
                ranking = list(retrieve.rankings(inputs,qs,data,vectors))
                plan.create(out/"rankings.jsonl",b"".join(map(plan.packed,ranking)))
                def stamp():
                    (out/"complete.json").write_bytes(plan.packed(dict(rankings=len(ranking),
                        files={k:plan.digest(out/k) for k in retrieve.OUTPUTS})))
                stamp()
                self.assertEqual(scoring.replay(folder,out)[-1],ranking)
                ranking[0]["order"] = []
                (out/"rankings.jsonl").write_bytes(b"".join(map(plan.packed,ranking)))
                stamp()
                with self.assertRaisesRegex(ValueError,"ranking replay failed"):
                    scoring.replay(folder,out)
                (folder/"predictions.jsonl").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError,"recognition changed"):
                    plan.verify_frozen(folder)


if __name__=="__main__":
    unittest.main()
