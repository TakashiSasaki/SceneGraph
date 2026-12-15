"""CPU-only BUD3 tests. Every detector and server is mocked, no GPU lock."""
from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from catalog import catalog
import detector
import run_budget as b
import sg_log as log
from test_combinations import source
from test_detector import stub_prediction
import vision


class MockServer:
    events = []
    active = None
    truncated = False

    def __init__(self,m,root):
        self.m = m

    @contextlib.contextmanager
    def running(self):
        if MockServer.active is not None:
            raise AssertionError("overlapping servers")
        MockServer.active = self.m
        self.events.append(("start",self.m))
        try:
            yield self
        finally:
            self.events.append(("stop",self.m))
            MockServer.active = None

    def call(self,folder,spec,raw,stage):
        if (self.m!=spec["model"] or spec["settings"]["cache_prompt"]
                or (log.digest(raw) if raw else None)!=spec["image_sha256"]):
            raise AssertionError("wrong input or settings")
        self.events.append((stage,self.m))
        if stage=="description":
            if self.truncated:
                return {"_outcome":"truncated"}
            return {"text":"a person holding a cup"}
        if stage in ("objects","joint"):
            return dict(nodes=[dict(id="n1",label="person",bbox=[.25,.25,.75,.75]),
                               dict(id="n2",label="cup",bbox=[.25,.25,.75,.75])],
                        data={"edges":[dict(subject_id="n1",predicate="holding",object_id="n2")]})
        a,d = ("A","B") if stage=="P" else ("n1","n2")
        edge = dict(subject_id=a,predicate="holding",object_id=d,quote="holding")
        edges = [edge,dict(edge,predicate="on")] if stage=="F" else [edge]
        return dict(data={"edges":edges})


class MockDetector:
    environment = {"mock":True}
    def __init__(self):
        if MockServer.active:
            raise AssertionError("DINO must have exclusive GPU")
        MockServer.events.append(("start","D"))

    def predict(self,raw,query,path):
        MockServer.events.append(("query","D"))
        result = stub_prediction(raw,query)
        if query not in ("a person.","a cup."):
            result["rows"] = []
        return result


def simulated_process(target,*args):
    target(*args)
    if target is b.dino_process:
        MockServer.events.append(("stop","D"))
    return os.getpid()


def marker(path):
    """Use the real spawn/join helper without running any model code."""
    log.write(path,{"pid":os.getpid()})


class Timing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sources = [dict(source(),id=f"cpu{i}") for i in range(8)]
        MockServer.events.clear()
        MockServer.truncated = False
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        for obj,key,value in ((b,"RUNS",self.root),(vision,"Server",MockServer),
                              (detector,"Detector",MockDetector),(b.run_core,"select",lambda phase:self.sources),
                              (b.run_core,"check_model_files",lambda:{}),
                              (b.run_core,"monitor",lambda *args:contextlib.nullcontext())):
            stack.enter_context(patch.object(obj,key,value))
        stack.enter_context(patch("sg_log.os.fsync"))
        self.original = self.root/"source"
        config = dict(phase="dev8",conditions=list(catalog()),sources=self.sources,weights={},
                      code={"vision.py":log.sha(log.HERE/"vision.py")},versions={})
        log.write(self.original/"manifest.json",dict(run_id="source",config=config,
                  config_sha256=log.digest(config),experiment="015"))
        log.write(self.original/"tasks.jsonl",b"intentionally invalid source journal")

    def test_spawn_returns_after_exit(self):
        path = self.root/"spawn.json"
        pid = b._spawn(marker,path)
        self.assertEqual(pid,log.read(path)["pid"])
        self.assertNotEqual(pid,os.getpid())

    def test_all_routes_and_verification(self):
        with patch.object(b,"_spawn",simulated_process):
            for code,c in b.CONDITIONS.items():
                with self.subTest(condition=code):
                    MockServer.events.clear()
                    result = b.run_stages(self.root/code,"test",self.sources[:1],c)
                    self.assertTrue(result["valid_for_comparison"],result["failures"])
                    self.assertEqual(result["complete_graphs"],1)
                    self.assertEqual(result["candidates"],2)
                    self.assertEqual(result["totals"]["states"].get("reused",0),0)
                    events = MockServer.events
                    expected = [(event,m) for m in b.route(c) for event in ("start","stop")]
                    self.assertEqual([e for e in events if e[0] in ("start","stop")],expected)
                    self.assertEqual(events.count(("query","D")),10 if "D" in c["nodes"] else 0)
                    if c["method"]=="verify":
                        self.assertEqual(events.count(("P",c["relation_model"])),1)
                        self.assertEqual(events.count(("F",c["relation_model"])),1)
                        self.assertEqual(result["edges"],1)
                    elif c["method"]=="joint":
                        self.assertEqual(len(events),3)
                    elif c["method"]=="text":
                        self.assertEqual(events.count(("description",c["relation_model"])),1)
                        self.assertEqual(events.count(("text",c["relation_model"])),1)

    def test_campaign_read_only_and_fresh(self):
        files = {f:f.read_bytes() for f in self.original.iterdir()}
        config = b.prepare("source","dev8",["A-OQ-PQ","A-D-PQ"])
        folder = self.root/"timed"
        with patch.object(b,"_spawn",simulated_process),contextlib.redirect_stdout(io.StringIO()):
            result = b.campaign(folder,config)
            with self.assertRaises(FileExistsError):
                b.campaign(folder,config)
        self.assertEqual(files,{f:f.read_bytes() for f in self.original.iterdir()})
        self.assertEqual(result["valid_measurements"],2)
        self.assertEqual(MockServer.events.count(("objects","Q")),8)
        self.assertEqual(MockServer.events.count(("P","Q")),16)
        self.assertEqual(MockServer.events.count(("query","D")),80)
        for item in log.read(folder/"timings.json"):
            self.assertFalse(item["uses_cache"])
            self.assertGreater(item["seconds"],0)
            self.assertTrue(all(item[k] for k in ("includes_save","includes_startup","includes_shutdown")))
            tasks = list(log.stream_rows(folder/item["directory"]/"tasks.jsonl"))
            self.assertFalse(any(t.get("cacheable") or t["state"]=="reused" for t in tasks))
        self.assertEqual(log.read(folder/"comparison.json")["G"]["status"],"missing_isolated_S3")

    def test_failure_is_retained_but_not_timed_as_success(self):
        MockServer.truncated = True
        with patch.object(b,"_spawn",simulated_process):
            result = b.run_stages(self.root/"bad","a",self.sources[:1],b.CONDITIONS["C-TG"])
        self.assertFalse(result["valid_for_comparison"])
        self.assertEqual(result["failures"]["G/description/cpu0"],"truncated")
        self.assertEqual(result["failures"]["graph/C-TG/cpu0"],"upstream_failed")
        self.assertNotIn(("text","G"),MockServer.events)
        self.assertIsNone(MockServer.active)

    def test_preflight_and_selection(self):
        self.assertEqual(len(b.prepare("source","dev8",[])["conditions"]),6)
        self.assertEqual(len(b.prepare("source","dev8",["core"])["conditions"]),36)
        self.assertEqual(len(b.prepare("source","dev8",["solo"])["conditions"]),14)
        for bad in (["A-D-PQ"],["foo"],["A-OQ-PQ","A-OQ-PQ"]):
            with self.assertRaises(ValueError):
                b.prepare("source","dev8",bad)
        with self.assertRaises(ValueError):
            b.run_folder("../outside")
        with self.assertRaises(ValueError):
            b.prepare("source","test",[])
        changed = log.read(self.original/"manifest.json")
        changed["config"]["weights"] = {"unexpected":"changed"}
        log.write(self.original/"manifest.json",changed)
        with self.assertRaisesRegex(ValueError,"manifest mismatch"):
            b.prepare("source","dev8",[])

    def test_freeze_without_reselection_on_test(self):
        config = b.prepare("source","dev8",["A-OQ-PQ","A-D-PQ","A-OQD-PQ"])
        rows = [dict(condition_id=c["condition_id"],model="Q",seconds=secs,isolated=True,
                     includes_save=True,includes_startup=True,uses_cache=False,
                     ids=[r["id"] for r in self.sources]) for c,secs in zip(config["conditions"],(100,80,121))]
        folder = self.root/"dev"
        log.write(folder/"manifest.json",dict(experiment="015-BUD3",run_id="dev",config=config,
                                              config_sha256=log.digest(config)))
        data = {"all_times.json":rows,"timings.json":rows,"comparison.json":b.compare(config,rows)}
        for name,content in data.items():
            log.write(folder/name,content)
        log.write(folder/"summary.json",dict(finished=True,config_sha256=log.digest(config),
                  sha256={key:log.sha(folder/key) for key in data}))
        methods,selection = b.development_selection(folder,{},config["code"])
        self.assertEqual(methods,["A-OQ-PQ","A-D-PQ"])
        planned = dict(phase="test",conditions=config["conditions"][:2],selection=selection)
        result = b.compare(planned,[rows[0],dict(rows[1],seconds=182)])
        self.assertAlmostEqual(result["Q"]["ratio"]["A-D-PQ"],1.82)
        log.write(folder/"timings.json",rows[:1])
        with self.assertRaisesRegex(ValueError,"changed development"):
            b.development_selection(folder,{},config["code"])


if __name__=="__main__":
    unittest.main()
