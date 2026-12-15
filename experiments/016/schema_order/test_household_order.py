"""Offline tests exercise the real JSON serializer with an in-memory HTTP response."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import requests

import order_transport as t
import order_probe as probe
import run_household as app


NODE = dict(id="n1",label="box",kind="item",color="blue",text='escaped "{x}"',bbox=[10,40,500,730])
SELF = dict(subject_id="n1",predicate="on",object_id="n1")


def example_body(key, truncated=False):
    # Deliberately disregard the requested order. Partial output ends inside a third edge.
    data = {key:[SELF,SELF],"nodes":[NODE]}
    text = json.dumps(data,ensure_ascii=False,separators=(",",":"))
    if truncated:
        text = text.split('],"nodes"')[0]+',{"subject_id":"n'
    return dict(choices=[dict(message=dict(content=text),finish_reason="length" if truncated else "stop")],
                usage=dict(completion_tokens=4096 if truncated else 87))


class Stub:
    call = t.rec.v.Server.call

    def __init__(self,model,folder,truncated=False):
        self.m,self.folder,self.url = model,folder,"http://example.invalid"
        self.client = SimpleNamespace(post=self.post)
        self.truncated = truncated
        self.calls = 0

    def post(self,url,**kw):
        self.calls += 1
        req = requests.Request("POST",url,data=kw["data"],headers=kw["headers"]).prepare()
        key = "relations" if "relations" in t.layout(req.body)["root"] else "edges"
        res = requests.Response()
        res.status_code = 200
        res.request = req
        res._content = t.packed(example_body(key,self.truncated))
        return res


def make_parent(folder,config):
    cfg = {"sources":config["sources"]}
    t.write(folder/"manifest.json",dict(config=cfg,run_id=folder.name,config_sha256=t.digest(cfg)))
    j = t.rec.Journal(folder,t.digest(cfg))
    rows = []
    for m in "QG":
        for i,frame in enumerate(config["sources"]):
            raw = (t.ROOT/frame["path"]).read_bytes()
            cond = "R1-"+m
            tid = cond+"/"+frame["id"]
            spec = t.rec.graph_request(m,raw)
            server = Stub(m,folder,i==0 and m=="Q")
            j.plan(tid,cond,"record",frame["id"],inputs=[frame["sha256"]])
            j.execute(tid,spec,lambda out:t.rec.visual(server,out,spec,raw,"graph"))
            state = j.tasks[tid]
            result = j.result(tid) or {}
            rows.append(dict(**j.base,**frame,condition=cond,task_id=tid,outcome=state["outcome"],
                             source_ref=j.artifacts[state["response_artifact_id"]]["path"],
                             nodes=result.get("nodes",[]),edges=result.get("edges",[])))
    t.write(folder/"predictions.jsonl",t.lines(rows))
    return t.Archive(folder)


class Order(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg,cls.planned = t.materialize()

    def test_exact_scope_and_hashes(self):
        self.assertEqual([f["id"] for f in self.cfg["sources"]],
                         ["y049_00000300","y050_00000240","y059_00000233"])
        self.assertEqual(len(self.planned),18)
        self.assertEqual(self.cfg["requests_sha256"],t.digest(t.lines(self.planned)))
        self.assertEqual(len({p["parent"] for p in self.planned}),6)
        for m in "QG":
            raw = b"fixed image"
            specs = [t.request(m,raw,arm) for arm in ("baseline",*t.ARMS)]
            base,root,both,rename = [r["transport"] for r in specs]
            self.assertEqual(len({r["transport"]["wire_sha256"] for r in specs}),4)
            self.assertEqual([p["canonical_sha256"] for p in (root,both)],[base["wire_sha256"]]*2)
            self.assertEqual(rename["canonical_sha256"],rename["wire_sha256"])
            self.assertNotEqual(rename["canonical_sha256"],base["wire_sha256"])
            self.assertEqual(root["layout"]["fields"],base["layout"]["fields"])
            self.assertEqual(both["layout"]["fields"],both["layout"]["required_fields"])
            for x in (root,both):
                self.assertEqual(x["layout"]["root"],["nodes","edges"])
                self.assertEqual(x["layout"]["required"],base["layout"]["required"])
                self.assertEqual(x["layout"]["required_fields"],base["layout"]["required_fields"])
            self.assertEqual(rename["layout"]["root"],["nodes","relations"])
            self.assertEqual(rename["layout"]["required"],["nodes","relations"])
            other = specs[-1]
            schema = other["schema"]
            schema["properties"]["edges"] = schema["properties"].pop("relations")
            schema["required"] = ["nodes","edges"]
            self.assertEqual({k:v for k,v in other.items() if k!="transport"},t.rec.graph_request(m,raw))

    def test_truncated_prefix_and_field_mismatch(self):
        layout = t.request("Q",b"x","root_and_fields")["transport"]["layout"]
        text = example_body("edges",True)["choices"][0]["message"]["content"]
        stats = probe.probe(text,"Q",layout)
        self.assertEqual((stats["self_count"],stats["peak_edge"],stats["repeated_edges"]),(2,2,1))
        self.assertEqual(stats["valid_raw_nodes"],0)
        self.assertIs(stats["first_matches"],False)
        self.assertIsNone(stats["root_matches"])
        # No matching substrings inside a quoted string.
        self.assertEqual(probe.prefix('{"x":"\\"nodes\\":[]","other":[9]}')[0],["x","other"])
        obj = json.dumps({"nodes":[NODE,NODE],"edges":[SELF]},sort_keys=True)
        stats = probe.probe(obj,"G",layout)
        self.assertFalse(stats["fields"]["nodes"][0]["expected"])
        self.assertEqual((stats["valid_raw_nodes"],stats["duplicate_ids"],stats["repeated_boxes"]),(2,1,1))
        self.assertIsNone(probe.probe("", "G",layout)["first_matches"])

    def test_preserve_raw_key_and_coordinates(self):
        with tempfile.TemporaryDirectory(dir=t.HERE) as temp:
            folder = Path(temp)
            server = Stub("G",folder)
            req = t.request("G",b"fake","relations")
            result = t.send(server,folder,req,b"fake")
            self.assertEqual(result["nodes"][0]["bbox"],[.04,.01,.73,.50])
            self.assertEqual(result["edges"],[])
            self.assertEqual(result["issues"],[SELF,SELF])
            self.assertIn("relations",result["data"])
            self.assertNotIn("edges",result["data"])
            self.assertEqual(t.sha(folder/"wire.bin"),req["transport"]["wire_sha256"])
            self.assertEqual(server.client.post,server.post)
            with self.assertRaises(ValueError):
                t.normalized("G",{"nodes":[],"edges":[]},"relations")
            req["transport"]["wire_sha256"]="broken"
            with self.assertRaises(ValueError):
                t.send(server,folder,req,b"fake")
            self.assertEqual(server.calls,1)

    def test_complete_replay_resume_and_tamper(self):
        with tempfile.TemporaryDirectory(dir=t.HERE) as temp, \
             patch.object(t.rec.v,"Server",side_effect=AssertionError("no model")), \
             patch.object(t.rec,"monitor",side_effect=AssertionError("no GPU monitoring")), \
             patch.object(requests.Session,"send",side_effect=AssertionError("no HTTP")), \
             patch("sg_log.os.fsync",return_value=None), redirect_stdout(StringIO()):
            folder = Path(temp)/t.RUN
            src = make_parent(Path(temp)/t.PARENT,self.cfg)
            tickets = [t.baseline_ticket(src,m,r) for m in "QG" for r in self.cfg["sources"]]
            self.assertEqual(tickets[0]["outcome"],"truncated")
            j = app.setup(folder,self.cfg,self.planned,True)
            self.assertEqual(len(j.tasks),18)
            self.assertFalse(j.tries)
            server = Stub("Q",folder)
            app.run_model(j,self.cfg,self.planned,server)
            self.assertEqual(server.calls,9)
            with self.assertRaisesRegex(ValueError,"18 completed"):
                probe.audit(self.cfg,self.planned,src,tickets,t.Archive(folder))
            j = app.setup(folder,self.cfg,self.planned,False)
            app.run_model(j,self.cfg,self.planned,server)
            self.assertEqual(server.calls,9)
            app.run_model(j,self.cfg,self.planned,Stub("G",folder))
            results,files = probe.audit(self.cfg,self.planned,src,tickets,t.Archive(folder))
            self.assertEqual(len(results),24)
            self.assertEqual([r["outcome"] for r in results].count("truncated"),1)
            self.assertTrue(all(r["probe"]["first_matches"] is False for r in results[6:]))
            app.freeze(Path(temp),files,True)
            app.freeze(Path(temp),files,False)
            scored = probe.score(results,t.read(Path(temp)/"audit.json"))
            self.assertEqual(len(scored["cases.tsv"].splitlines()),25)
            self.assertEqual(len(json.loads(scored["summary.json"])["totals"]),8)
            self.assertEqual(len(json.loads(scored["summary.json"])["paired"]),18)
            f = (folder/results[-1]["source_ref"]).with_name("wire.bin")
            f.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"bad artifact"):
                probe.audit(self.cfg,self.planned,src,tickets,t.Archive(folder))


if __name__=="__main__":
    unittest.main()
