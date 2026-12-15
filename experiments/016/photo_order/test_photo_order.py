"""Local controls only. No original run reads, GPU, HTTP, or parent-folder writes."""
from contextlib import redirect_stdout
from collections import Counter
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import requests

import trial as t
import replay_order as replay
import score_order as grade


class Stub:
    call = t.rec.v.Server.call

    def __init__(self,m,folder):
        self.m = m
        self.folder = folder/"servers"/(m+"-012345abcdef")
        self.client = SimpleNamespace(post=self.post)
        self.url = "http://fixture.invalid"
        self.calls = 0
        pos = 0 if m=="Q" else 2
        self.weights,proj = [f["path"] for f in t.rec.v.WEIGHTS[pos:pos+2]]
        t.write(self.folder/"start.json",dict(cmd=[str(t.rec.v.BINARY),"-m",self.weights,"--mmproj",proj]))
        t.write(self.folder/"props.json",dict(model_path=self.weights))

    def post(self,url,**kw):
        self.calls += 1
        req = requests.Request("POST",url,data=kw["data"],headers=kw["headers"]).prepare()
        node = dict(id="n1",kind="item",label="box",color="",text="example",bbox=[100,200,300,400])
        e = dict(subject_id="n1",object_id="n1",predicate="on")
        layout = t.wire.layout(req.body)
        truncated = self.calls==2
        nodes = [] if self.calls==1 else [node]
        if self.calls==3:
            nodes[0]["label"] = ""
        content = json.dumps({k:{"nodes":nodes,"edges":[e,e]}[k] for k in layout["root"]})
        if truncated:
            content = content[:-5]
        res = requests.Response()
        res.request = req
        res.status_code = 200
        res._content = t.packed(dict(model=self.weights,usage=dict(completion_tokens=4096 if truncated else 110),
            choices=[dict(message=dict(content=content),finish_reason="length" if truncated else "stop")]))
        return res


def mock_parent(folder,group):
    settings = t.source_plan(group)
    cfg = dict(dataset=group+"s",sources=settings["photos"],conditions=settings["conditions"],assets={},
               queries=settings["queries"],selection="fixed_"+t.digest(settings)[:20],
               code={f.name:t.sha(f) for f in [t.EXP/"recognition.py",*(
                     t.EXP.parent/"015"/k for k in ("vision.py","sg_log.py","run_core.py"))]})
    fp = t.digest(cfg)
    t.write(folder/"manifest.json",dict(config=cfg,config_sha256=fp,run_id=folder.name,split="development"))
    j = t.rec.Journal(folder,fp)
    t.rec.plan(j,cfg["sources"])
    for tid,row in list(j.tasks.items()):
        if not tid.startswith("R1-"):
            j.skip(tid,"unneeded in fixture")
    for m in "QG":
        server = Stub(m,folder)
        for f in cfg["sources"]:
            raw = (t.ROOT/f["path"]).read_bytes()
            req = t.rec.graph_request(m,raw)
            j.execute(f"R1-{m}/"+f["id"],req,lambda out:t.rec.visual(server,out,req,raw,"graph"))
    t.rec.export(j,cfg["sources"])


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(t,"Archive",side_effect=AssertionError("parent access")):
            cls.cfg,cls.plans = t.prepare()

    def test_coverage(self):
        self.assertEqual(Counter(q["group"] for q in self.plans),dict(book=32,rack=24))
        self.assertEqual(Counter(q["request"]["model"] for q in self.plans),dict(Q=28,G=28))
        for i in range(0,56,2):
            a,b = self.plans[i:i+2]
            self.assertEqual(a["parent"],b["parent"])
            x,y = [q["request"]["transport"] for q in (a,b)]
            self.assertEqual(x["canonical_sha256"],y["canonical_sha256"])
            self.assertEqual({x["arm"],y["arm"]},set(t.ARMS))
            self.assertEqual(len({x["wire_sha256"],y["wire_sha256"],x["canonical_sha256"]}),3)

    def test_recursive_order_only(self):
        keys = ("response_format","json_schema","schema")
        def changes(before,after,path=()):
            out = set()
            if type(before) is dict:
                if list(before)!=list(after):
                    out.add(path)
                for name in before:
                    out |= changes(before[name],after[name],path+(name,))
            elif type(before) is list:
                for left,right in zip(before,after,strict=True):
                    out |= changes(left,right,path)
            return out
        frames = {f["id"]:f for f in self.cfg["sources"]}
        for q in self.plans:
            req = q["request"]
            raw = (t.ROOT/frames[q["id"]]["path"]).read_bytes()
            before = t.wire.original.canonical_payload(t.rec.graph_request(req["model"],raw),raw)
            arm = req["transport"]["arm"]
            after = t.wire.serialized(before,arm)
            self.assertEqual(t.digest(after),req["transport"]["wire_sha256"])
            self.assertEqual(json.loads(before),json.loads(after))
            allowed = {keys+("properties",)}
            if arm=="root_and_fields":
                allowed |= {keys+("properties",k,"items","properties") for k in ("nodes","edges")}
            self.assertEqual(changes(json.loads(before),json.loads(after)),allowed)

    def test_timeout_is_terminal(self):
        with patch.object(t.wire,"send",side_effect=TimeoutError("test")) as send:
            self.assertRaises(RuntimeError,t.once,None,None,None,None)
            self.assertEqual(send.call_count,1)

    def test_search_support(self):
        def node(ident,label,bbox,text=""):
            return dict(id=ident,label=label,bbox=bbox,text=text)
        example = dict(nodes=[node("n1","book",[.20,.25,.70,.80],"Vol. 2"),
                              node("n2","2",[.25,.25,.50,.50],"12")],model="Q",outcome="ok")
        rows = {"abc":grade.graph_record(example)}
        result = grade.books.rank("R1-Q-root","2",rows,[])
        self.assertEqual([n["id"] for n in result["photos"][0]["regions"]],["n1"])
        self.assertEqual([n["node"] for n in result["label_only"]],["n2"])
        nodes = [node("a","box",[.1,.1,.2,.3]),node("b","small load carrier",[.6,.1,.7,.2]),
                 node("c","pallet",[.2,.3,.4,.4]),node("d","wooden pallet",[.1,.6,.3,.8])]
        self.assertEqual(grade.match.answer(nodes,"standard","ok")["count"],0)
        self.assertEqual(grade.match.answer(nodes,"expanded","ok")["left"],["a"])
        self.assertEqual(grade.match.answer(nodes,"expanded","ok")["pallet"],"d")
        self.assertIsNone(grade.match.answer([],"expanded","invalid")["count"])

    def test_incomplete_parent(self):
        tmp = t.HERE/".local"
        tmp.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=tmp) as td, patch.object(replay,"Archive",side_effect=AssertionError("read before complete")):
            folder = Path(td)
            t.write(folder/"book-common-v1"/"summary.json",dict(run_id="book-common-v1",first_open="R1-G/open"))
            with self.assertRaisesRegex(ValueError,"wait for all"):
                replay.collect(self.cfg,self.plans,folder/t.RUN,folder)

    def test_full_replay(self):
        tmp = t.HERE/".local"
        tmp.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=tmp) as td, redirect_stdout(StringIO()), \
             patch.object(t.rec.v,"Server",side_effect=AssertionError("no real model")), \
             patch.object(t.rec,"monitor",side_effect=AssertionError("no real GPU monitoring")), \
             patch.object(requests.Session,"send",side_effect=AssertionError("no network")), \
             patch("sg_log.os.fsync",return_value=None):
            root = Path(td)
            for group,p in self.cfg["parents"].items():
                mock_parent(root/p["run"],group)
            folder = root/t.RUN
            journal = t.setup(folder,self.cfg,self.plans)
            t.write(folder/"assets.json",{})
            for m in "QG":
                server = Stub(m,folder)
                t.invoke(journal,self.cfg,self.plans,server)
                self.assertEqual(server.calls,28)
                journal = t.setup(folder,self.cfg,self.plans)
                t.invoke(journal,self.cfg,self.plans,server)
                self.assertEqual(server.calls,28)
            rows,proof = replay.collect(self.cfg,self.plans,folder,root)
            self.assertEqual(len(rows),84)
            self.assertEqual(proof["evidence"],dict(captured=56,reconstructed=28))
            self.assertEqual(proof["outcomes"],dict(ok=72,truncated=6,invalid=6))
            self.assertEqual(rows[1]["nodes"],[])
            self.assertEqual(rows[1]["probe"]["complete_edges"],2)
            files,ranks,answers,plan = grade.rank(rows,proof)
            self.assertEqual(len(ranks),144)
            self.assertEqual(len(answers),36)
            reports = root/"reports"
            t.driver.freeze(reports,files,True)
            metrics = grade.score(plan,ranks,answers,files)
            t.driver.freeze(reports,metrics,True)
            t.driver.freeze(reports,grade.score(plan,ranks,answers,files),False)
            summary = json.loads(metrics["summary.json"])
            self.assertEqual(len(summary["book"]["methods"]),6)
            self.assertEqual(len(summary["rack"]["groups"]),6)
            self.assertEqual(len(summary["rack_changes"]),6)
            self.assertEqual(len(summary["book"]["changes"]),6)
            for group in summary["rack"]["groups"].values():
                self.assertEqual(group["questions"]["expanded"]["questions"],12)
            (reports/"rack.tsv").write_bytes(b"changed")
            self.assertRaises(ValueError,t.driver.freeze,reports,metrics,False)
            raw = (folder/rows[-1]["source_ref"]).with_name("wire.bin")
            raw.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"bad artifact"):
                replay.collect(self.cfg,self.plans,folder,root)


if __name__=="__main__":
    unittest.main()
