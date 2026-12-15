"""CPU-only tests. The real 015 HTTP client receives a local in-memory fixture."""
import os
from contextlib import contextmanager,nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import tempfile
import unittest

before=dict(os.environ)
import run_stage as c
after=dict(os.environ)
from run_stage import s,stage_v2
import stage_audit
import matrix


def never(*args,**kwargs):
    raise AssertionError("model access forbidden")


class Simulated:
    def __init__(self,model,variant="normal",interrupt=None):
        self.count=0
        self.requests=[]
        self.model=model
        self.variant=variant
        self.interrupt=interrupt
        self.fake=object.__new__(stage_v2.InventoryServer)
        self.fake.url="no-socket"
        self.fake.m=model
        self.fake.folder=Path("mock-server")
        self.fake.client=SimpleNamespace(post=self.post)

    def call(self,folder,spec,raw,stage):
        self.stage=stage
        self.count+=1
        self.requests.append(spec)
        if self.count==self.interrupt:
            raise KeyboardInterrupt("test interruption")
        return self.fake.call(folder,spec,raw,stage)

    def post(self,url,data,headers,timeout):
        packet=json.loads(data)
        if packet["cache_prompt"] is not False or len(packet["messages"])!=1:
            raise AssertionError("context mixed across calls")
        box=[150,80,540,520] if self.model=="Q" else [80,150,520,540]
        item=dict(label="tea strainer",kind="item",text="",color="silver")
        finish="stop"
        if self.stage=="zones":
            reply=dict(nodes=[dict(item,label="tray",kind="container",bbox=box)],more=False)
            if self.variant=="empty":
                reply["nodes"]=[]
        elif self.stage=="objects":
            reply=dict(nodes=[dict(item,bbox=box)],more=False)
            if self.variant=="incomplete":
                reply["nodes"][0]["bbox"]=[500,400,10,20]
            if self.variant=="empty":
                reply["nodes"]=[]
        elif self.stage in ("relationships","review"):
            reply=dict(nodes=[dict(item,id="n1")],edges=[])
        else:
            raise AssertionError(self.stage)
        obj=dict(choices=[dict(finish_reason=finish,message=dict(content=json.dumps(reply)))])
        return SimpleNamespace(status_code=200,ok=True,content=s.packed(obj),json=lambda:obj)


@contextmanager
def setup(model="Q",part="k2",amount=2,dataset="tum",cid="freiburg1_desk"):
    temp=c.HERE/".local"
    temp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temp) as td,c.recipe(),patch.object(s.base,"monitor",never),\
            patch.object(s.base,"check_model_files",never),patch.object(s.base,"Detector",never),\
            patch.object(stage_v2.InventoryServer,"running",never):
        clip,parts=c.capture(dataset,cid)
        rows=parts[part][:amount]
        mock=c.design(dataset,clip,part,model,rows,True)
        where=Path(td)/"mock"
        where.mkdir()
        cfg=c.register(where,mock,c.runtime(True))
        assert c.open_config(where,mock)==cfg
        yield where,cfg,clip,rows


def portion(folder,cfg,clip,rows,server,n=None):
    j=s.Journal(folder,s.digest(cfg))
    try:
        work=c.work_items(j,cfg,rows,n)
        c.advance(j,cfg,clip,work,server)
    finally:
        summary=c.export(j,cfg)
    return summary


class PacketTests(unittest.TestCase):
    def test_import_restores_cuda(self):
        for name in ("CUDA_VISIBLE_DEVICES","OMP_NUM_THREADS","MKL_NUM_THREADS","OMP_THREAD_LIMIT"):
            self.assertEqual(before.get(name),after.get(name))

    def test_invalid_names(self):
        for bad in ("../bad","NUL","C:/root","a\\b","t"*61,".."):
            with self.assertRaises(ValueError):
                c.location(bad)

    def test_all_selections_and_names(self):
        data=matrix.build()
        for name,raw in data.items():
            self.assertEqual(raw,(matrix.OUT/name).read_bytes())
        for name in ("equal","rest"):
            _,parts=c.capture("tum","freiburg1_desk")
            self.assertFalse(any("K2" in r["selected"] for r in parts[name]))
        self.assertFalse(any("K1_equal" in r["selected"] for r in parts["rest"]))

    def test_models_interrupted_and_resumed(self):
        for model in ("Q","G"):
            with self.subTest(model=model),setup(model) as (folder,cfg,clip,rows):
                self.assertIs(s.v.Server,stage_v2.InventoryServer)
                server=Simulated(model,interrupt=5)
                with self.assertRaises(KeyboardInterrupt):
                    portion(folder,cfg,clip,rows,server)
                self.assertEqual(c.status(folder,cfg)["finished_frames"],0)
                result=portion(folder,cfg,clip,rows,server,1)
                self.assertEqual(result["pending_records"],2)
                self.assertEqual(stage_audit.verify(folder,cfg,clip,rows,True)["records"],2)
                with self.assertRaisesRegex(ValueError,"missing or surplus"):
                    stage_audit.verify(folder,cfg,clip,rows)
                result=portion(folder,cfg,clip,rows,server)
                self.assertEqual(result["outcomes"],{"ok":4})
                calls=server.count
                self.assertEqual(portion(folder,cfg,clip,rows,server)["pending_records"],0)
                self.assertEqual(server.count,calls)
                self.assertTrue(stage_audit.verify(folder,cfg,clip,rows)["all_complete"])
                self.assertFalse(list(folder.rglob("crop.jpg")) or list(folder.rglob("*.png")))
                self.assertTrue(list(folder.rglob("crop.json")))
                self.assertEqual([r["stage"] for r in server.requests].count("zones"),2)
                self.assertTrue(all("tea strainer" not in r["prompt"] for r in server.requests
                                    if r["stage"] in ("zones","objects")))
                self.assertEqual(len(list(s.stream_rows(folder/"requests.jsonl"))),4)

    def test_shuffle_independent_submission_then_time_export(self):
        with setup("G","shuffle",4) as (folder,cfg,clip,rows):
            server=Simulated("G")
            self.assertNotEqual([r["number"] for r in rows],sorted(r["number"] for r in rows))
            portion(folder,cfg,clip,rows,server)
            first=[r["id"] for r in s.stream_rows(folder/"intake.jsonl")]
            self.assertEqual(first,[r["id"] for r in cfg["sources"]])
            pred=list(s.stream_rows(folder/"predictions.jsonl"))
            self.assertEqual([p["t_ms"] for p in pred],sorted(p["t_ms"] for p in pred))
            self.assertFalse(any(t["state"]=="reused" or t.get("cacheable") for t in s.stream_rows(folder/"tasks.jsonl")))
            self.assertEqual(stage_audit.verify(folder,cfg,clip,rows)["records"],8)
            self.assertEqual(len([r for r in server.requests if r["stage"]=="zones"]),4)

    def test_real_stream_packet_and_zero_nodes(self):
        with setup("Q","equal",1) as (folder,cfg,clip,rows):
            self.assertIsNone(cfg["sources"][0]["path"])
            result=portion(folder,cfg,clip,rows,Simulated("Q","empty"))
            self.assertEqual(result["outcomes"],{"ok":2})
            self.assertTrue(all(r["nodes"]==[] for r in s.stream_rows(folder/"predictions.jsonl")))
            self.assertTrue(stage_audit.verify(folder,cfg,clip,rows)["all_complete"])

    def test_incomplete_is_not_empty_success(self):
        with setup("G","rest",1) as (folder,cfg,clip,rows):
            result=portion(folder,cfg,clip,rows,Simulated("G","incomplete"))
            self.assertEqual(result["outcomes"],{"incomplete":2})
            self.assertEqual(stage_audit.verify(folder,cfg,clip,rows)["outcomes"],{"incomplete":2})

    def test_crop_tamper_and_changed_identity(self):
        with setup("G","k2",1,"ego","ego_7115c084e3af") as (folder,cfg,clip,rows):
            portion(folder,cfg,clip,rows,Simulated("G"))
            self.assertEqual(stage_audit.verify(folder,cfg,clip,rows)["frames_replayed"],1)
            path=next(folder.rglob("crop.json"))
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                stage_audit.verify(folder,cfg,clip,rows)
            with self.assertRaises(ValueError):
                c.open_config(folder,c.design("ego",clip,"k2","Q",rows,True))
            with self.assertRaises(ValueError):
                c.execute(folder,cfg,clip,rows)

    def test_duplicate_registration_and_cache(self):
        with setup(amount=1) as (folder,cfg,clip,rows):
            with self.assertRaises(ValueError):
                c.register(folder,cfg,{})
            with self.assertRaises(ValueError):
                c.uncached({"task":dict(state="reused")})
            with self.assertRaises(ValueError):
                c.uncached({"task":dict(state="finished",cacheable=True)})

    def test_run_frontend_without_hardware_or_network(self):
        # Exercise automatic registration, the no-work fast path, and both model/run identity checks.
        temp=c.HERE/".local"
        temp.mkdir(exist_ok=True)
        launched=[]
        lock=s.lock
        def isolated_lock(path):
            return nullcontext() if path.name=="scenegraph.gpu.lock" else lock(path)
        class TestServer(stage_v2.InventoryServer):
            def __init__(self,model,folder):
                launched.append(model)
                self.test=Simulated(model)
            def running(self):
                return nullcontext(self)
            def call(self,*args):
                return self.test.call(*args)
        with tempfile.TemporaryDirectory(dir=temp) as td,c.recipe(),patch.object(s,"lock",isolated_lock),\
             patch.object(s.base,"monitor",lambda *a:nullcontext()),patch.object(s.v,"Server",TestServer),\
             patch.object(s.base,"check_model_files",never),patch.object(s.base,"Detector",never):
            folder=Path(td)/"disposable"
            clip,parts=c.capture("tum","freiburg1_desk")
            rows=parts["k2"][:2]
            cfg=c.design("tum",clip,"k2","Q",rows)
            with patch.object(c,"runtime",return_value=c.runtime(True)):
                self.assertEqual(c.execute(folder,cfg,clip,rows,1)["pending_records"],2)
                self.assertEqual(c.execute(folder,cfg,clip,rows)["pending_records"],0)
                bad=c.design("tum",clip,"k2","G",rows)
                with self.assertRaisesRegex(ValueError,"changed clip"):
                    c.execute(folder,bad,clip,rows)
            with patch.object(c,"runtime",never):
                self.assertEqual(c.execute(folder,cfg,clip,rows)["pending_records"],0)
            self.assertEqual(launched,["Q","Q"])
            saved=c.open_config(folder,cfg)
            self.assertTrue(stage_audit.verify(folder,saved,clip,rows)["all_complete"])


if __name__=="__main__":
    unittest.main()
