"""Offline controls with real parent bindings, artificial model replies, and no GPU or server startup."""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from types import SimpleNamespace
import requests

import trial as t
import report
from counts import by_edge,derive
from trace_graph import verify
from bin_eval import assign


def edge(s,p,o):
    return dict(subject_id=s,predicate=p,object_id=o)


def node(k,box=None):
    row = dict(id=k,label="storage bin" if k=="n1" else "can",kind="container" if k=="n1" else "item",color="",text="")
    return dict(row,bbox=box) if box is not None else row


class Stub:
    def __init__(self,m,dest,mode):
        self.m,self.mode,self.calls = m,mode,0
        self.folder = dest/"servers"/(m+"-abcdef012345")
        self.url = "http://localhost.invalid"
        self.client = SimpleNamespace(post=self.post)
        i = 0 if m=="Q" else 2
        self.model,proj = [w["path"] for w in t.r.v.WEIGHTS[i:i+2]]
        t.write(self.folder/"start.json",dict(cmd=[str(t.r.v.BINARY),"-m",self.model,"--mmproj",proj]))
        t.write(self.folder/"props.json",dict(model_path=self.model))

    def call(self,*args):
        return t.r.v.Server.call(self,*args)

    def post(self,url,**opts):
        self.calls += 1
        body = json.loads(opts["data"])
        prompt = body["messages"][0]["content"][1]["text"]
        stop = "stop"
        if prompt==t.COUNT:
            value = {"count":1}
        else:
            r1 = "Use consecutive" in prompt
            value = dict(nodes=[node("n1",[0,0,1000,1000] if r1 else None),
                                node("n2",[200,200,400,400] if r1 else None)],
                         edges=[edge("n2","inside","n1")])
            if r1 and self.mode=="empty":
                value = dict(nodes=[],edges=[])
            if r1 and self.mode=="truncated" and self.m=="G":
                stop = "length"
        response = requests.Response()
        response.status_code = 200
        response._content = t.packed(dict(model=self.model,
            choices=[dict(finish_reason=stop,message=dict(content=json.dumps(value)))]))
        return response


class GraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows,anchors,origins = t.load_dino()
        cls.rows,cls.anchors = rows,anchors
        cls.one = next(i for i in rows if len(anchors[i["id"]][1]["nodes"])>2)

    def test_all_actual_requests(self):
        records = t.schedule(self.rows,self.anchors)
        self.assertEqual(len(records),390)
        self.assertEqual(sum(x["action"]=="query" for x in records),180)
        self.assertEqual(sum(x["action"]=="reference_only" for x in records),30)
        self.assertEqual(sum(x["action"]=="derive_after_R1" for x in records),180)
        for src in self.rows:
            parent,base = self.anchors[src["id"]]
            self.assertEqual(len(parent["raw_sha256"]),5)
            self.assertEqual(parent["imported_result"],t.digest(base))
            self.assertEqual(src["sha256"],parent["source_sha256"])
        self.assertEqual(t.parents("R6-noD-Q","u"),["R1-Q/u","R1-G/u"])
        self.assertEqual(t.parents("R6-withD-G","u"),["R1-Q/u","R1-G/u","R2-D/u"])

    def test_support(self):
        nodes = [node("n1",[0.,0.,1.,1.]),node("n2",[.1,.2,.3,.4]),node("n3",[.4,.5,.6,.7])]
        got = by_edge(nodes,[edge("n2","inside","n1"),edge("n2","on","n1"),edge("n3","on","n1")])
        self.assertEqual(got["inside"],["n2"])
        self.assertEqual(got["inside_or_on"],["n2","n3"])
        cycle = by_edge(nodes,[edge("n1","inside","n2"),edge("n2","inside","n1")])
        self.assertEqual(cycle["conflicts"],{"n2":"cycle"})
        other = by_edge(nodes,[edge("n3","inside","n2"),edge("n3","inside","n1")])
        self.assertEqual(other["conflicts"],{"n3":"multiple_parents"})
        base = dict(condition="R1-Q",outcome="ok",nodes=nodes,edges=[])
        self.assertEqual(derive(base)["inside"]["count"],0)
        self.assertEqual(derive(base)["inside"]["state"],"no_valid_links")
        self.assertEqual(derive(dict(base,nodes=nodes[1:]))["inside"]["state"],"parent_unavailable")
        self.assertIsNone(derive(dict(base,outcome="truncated"))["inside"]["count"])

    def test_nonnegative_integer(self):
        for value in [-1,True,"3",1.5,None]:
            self.assertRaises(ValueError,t.number,dict(count=value))
        self.assertRaises(ValueError,t.number,dict(count=1,unused=True))
        self.assertEqual(t.number(dict(count=0)),0)
        self.assertEqual(t.number(dict(count=123)),123)

    def fixture(self,mode):
        tmp = t.HERE/".local"
        tmp.mkdir(exist_ok=True)
        f = TemporaryDirectory(dir=tmp)
        self.addCleanup(f.cleanup)
        dest = Path(f.name)/"fixture"
        cfg = dict(run=dest.name,sources=[self.one],fixture=True)
        anchor = {self.one["id"]:self.anchors[self.one["id"]]}
        t.write(dest/"manifest.json",dict(run_id=dest.name,split="development",config=cfg,config_sha256=t.digest(cfg)))
        log = t.Journal(dest,t.digest(cfg))
        log.bin_inputs = cfg["sources"]
        servers = {m:Stub(m,dest,mode) for m in "QG"}
        with redirect_stdout(io.StringIO()),patch.object(t.r,"Detector",side_effect=AssertionError("new DINO")):
            t.reserve(log,cfg,anchor)
            self.assertRaises(ValueError,t.todo,log,"verifyQ")
            for stage in t.PHASES:
                t.process(log,t.todo(log,stage),servers[stage[-1]])
                t.export(log,cfg)
            resumed = t.Journal(dest,t.digest(cfg))
            t.reserve(resumed,cfg,anchor)
            self.assertTrue(all(not t.todo(resumed,stage) for stage in t.PHASES))
        rows,_ = verify(dest,cfg,anchor)
        return dest,cfg,anchor,rows,sum(s.calls for s in servers.values())

    def test_complete_and_tamper(self):
        dest,cfg,anchor,rows,n = self.fixture("ok")
        self.assertEqual(n,12)
        self.assertEqual(len(rows),13)
        self.assertEqual(rows[0]["evidence"]["call_status"],"imported")
        docs = {self.one["id"]:dict(self.one,quantity=1,view="synthetic",scene=1,selection="fixture",
                                    objects=[dict(id="target",bbox=[.2,.2,.4,.4])])}
        scores,changes,groups,comparison = report.build(rows,docs,assign)
        self.assertEqual((len(scores),len(changes)),(33,65))
        tag = rows[0]["tag"]
        self.assertEqual(groups[tag+"/R1-Q/inside"]["supported_exact"],1)
        self.assertEqual(groups[tag+"/R1-Q/all"]["exact"],0)
        self.assertIsNone(groups[tag+"/C-G/direct"]["covered"])
        self.assertEqual(groups[tag+"/C-G/direct"]["exact"],1)
        target = next(dest.rglob("response.bin"))
        target.write_bytes(b"tampered")
        self.assertRaises(ValueError,verify,dest,cfg,anchor)

    def test_failure(self):
        _,_,_,rows,n = self.fixture("truncated")
        table = {r["condition"]:r for r in rows}
        self.assertEqual(n,7)
        self.assertEqual(table["R1-G"]["outcome"],"truncated")
        self.assertEqual(table["R4-G"]["outcome"],"upstream_failed")
        self.assertEqual(table["R3-G"]["outcome"],"ok")
        self.assertEqual(table["R6-withD-Q"]["outcome"],"upstream_failed")
        self.assertIsNone(table["R6-noD-G"]["counts"]["inside"]["count"])

    def test_empty_pool(self):
        _,_,_,rows,n = self.fixture("empty")
        table = {r["condition"]:r for r in rows}
        self.assertEqual(n,10)
        self.assertEqual(table["R6-noD-Q"]["evidence"]["call_status"],"no_candidates")
        self.assertEqual(table["R6-withD-Q"]["evidence"]["call_status"],"ok")
        self.assertEqual(table["R6-noD-Q"]["counts"]["all"]["count"],0)
        self.assertIsNone(table["R6-noD-Q"]["counts"]["inside"]["count"])

    def test_reference_binding(self):
        path = t.HERE/".local"
        path.mkdir(exist_ok=True)
        a,out = self.anchors[self.one["id"]]
        altered = {self.one["id"]:(a,dict(out,nodes=[]))}
        with TemporaryDirectory(dir=path) as f:
            log = t.Journal(f,"fixture")
            self.assertRaises(ValueError,t.reserve,log,dict(sources=[self.one]),altered)

    def test_30_images_mock_replay(self):
        # All files, including mock reports, live inside an ephemeral directory.
        tmp = t.HERE/".local"
        tmp.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=tmp) as target, redirect_stdout(io.StringIO()):
            root = Path(target)
            dest = root/"mock-run"
            cfg = dict(run=dest.name,sources=self.rows,fixture=True)
            t.write(dest/"manifest.json",dict(run_id=dest.name,split="development",config=cfg,config_sha256=t.digest(cfg)))
            log = t.Journal(dest,t.digest(cfg))
            log.bin_inputs = self.rows
            servers = {m:Stub(m,dest,"ok") for m in "QG"}
            with patch.object(t.r,"Detector",side_effect=AssertionError("new DINO")), \
                 patch.object(t.r.v.Server,"running",side_effect=AssertionError("real server")):
                t.reserve(log,cfg,self.anchors)
                for stage in t.PHASES:
                    t.process(log,t.todo(log,stage),servers[stage[-1]])
                    t.export(log,cfg)
            self.assertEqual([s.calls for s in servers.values()],[180,180])
            with patch.multiple(report,HERE=root,DEST=dest,RUN=dest.name,preflight=lambda:(cfg,self.anchors)):
                report.main(True)
                report.main(False)
                folder = root/"reports"/dest.name
                self.assertEqual([len((folder/(k+".jsonl")).read_bytes().splitlines())
                                  for k in ("observed","scores","changes")],[390,990,1950])
                summary = t.read(folder/"summary.json")
                self.assertEqual(summary["calls"]["imported"],30)
                self.assertEqual(summary["groups"]["wisdom/R2-D/all"]["covered"]["0.5"],76)
                self.assertEqual(summary["groups"]["armbench/R2-D/all"]["covered"]["0.5"],46)
                (folder/"changes.jsonl").write_bytes(b"altered")
                self.assertRaises(ValueError,report.main,False)


if __name__=="__main__":
    unittest.main()
