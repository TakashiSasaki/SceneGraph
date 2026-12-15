import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import requests

import routed as flow
from routed import s,v,digest,packed,read,write,p,Flow,Journal
import audit_routes as audit


class Mock(v.Server):
    def __init__(self,folder,m,missing=True):
        super().__init__(m,folder)
        self.url = "http://fixture.invalid"
        self.client = SimpleNamespace(post=self.post)
        self.missing = missing
        self.calls = 0
        offset = 0 if m=="Q" else 2
        self.model,mm = [x["path"] for x in v.WEIGHTS[offset:offset+2]]
        write(self.folder/"start.json",dict(cmd=[str(v.BINARY),"-m",self.model,"--mmproj",mm]))
        write(self.folder/"props.json",dict(model_path=self.model))

    def post(self,url,**kw):
        self.calls+=1
        res = requests.Response()
        res.status_code = 200
        body = json.loads(kw["data"])
        schema = body.get("response_format",{}).get("json_schema",{}).get("schema",{}).get("properties",{})
        if "regions" in schema:
            data = dict(regions=[[220,220,510,510]] if self.missing else [])
        elif "nodes" in schema:
            nodes = [dict(label="book",kind="item",color="red",text="test",bbox=[40,40,260,260]),
                     dict(label="box",kind="container",color="blue",text="",bbox=[0,0,900,900])]
            if "edges" in schema:
                data = dict(nodes=[dict(id=f"n{idx}",**n) for idx,n in enumerate(nodes,1)],
                            edges=[dict(subject_id="n1",predicate="inside",object_id="n2")])
            else:
                data = dict(nodes=nodes,more=False)
        elif "edges" in schema:
            properties = schema["edges"]["items"]["properties"]
            ids = properties["subject_id"]["enum"]
            link = dict(subject_id=ids[0],predicate="inside",object_id=ids[1])
            if "quote" in properties:
                link["quote"]="book in box"
            data = dict(edges=[link])
        else:
            data = "book in box"
        msg = data if isinstance(data,str) else json.dumps(data)
        res._content = packed(dict(model=self.model,choices=[dict(finish_reason="stop",message=dict(content=msg))]))
        return res


def fixture(where,codes,missing=True,bad=False):
    arms = [next(c for c in p.FIXED if c["condition_id"]==k) for k in codes]
    image = next(iter(p.stream_rows(p.HERE/"panel/inputs.jsonl")))
    config = dict(panel=[image],conditions=arms,arms=p.arms(arms))
    i = image["id"]
    sources = [image]
    cfg = dict(sources=sources)
    write(where/"manifest.json",dict(config=cfg,run_id=where.name,config_sha256=digest(cfg)))
    common = [dict(id="n1",label="book",kind="item",color="red",text="",bbox=[.04,.04,.26,.26]),
              dict(id="n2",label="box",kind="container",color="blue",text="",bbox=[0,0,.9,.9])]
    d = dict(id="n3",label="bottle",kind="item",color="gray",text="",bbox=[.30,.5,.6,.8])
    base = {(i,k):dict(outcome="ok",nodes=common if k!="R2-D" else [d],receipts=[],
                edges=[dict(subject_id="n1",predicate="inside",object_id="n2")] if k!="R2-D" else [])
            for k in ("R1-Q","R1-G","R2-D")}
    if bad:
        base[i,"R1-Q"].update(outcome="truncated",nodes=[],edges=[])
    servers = {m:Mock(where,m,missing) for m in "QG"}
    def run():
        j = Journal(where,digest(cfg))
        for phase in flow.STAGES:
            current = Flow(config,base,j)
            current.execute(phase,servers.get(phase[-1]))
        return current.export()
    graphs = run()
    before = sum(m.calls for m in servers.values())
    assert graphs==run() and before==sum(m.calls for m in servers.values())
    write(where/"predictions.jsonl",b"".join(packed(g)+b"\n" for g in graphs))
    arc = audit.Archive(where)
    outputs,provenance,costs = audit.replay(config,base,arc,{k:{} for k in base})
    return graphs,provenance,arc


class Transfer(unittest.TestCase):
    def test_arms(self):
        for m in "QG":
            for method in range(1,8):
                code = next(c["condition_id"] for c in p.FIXED if c["models"]==m and c["solo_method"]=="S"+str(method))
                with self.subTest(method=code),tempfile.TemporaryDirectory() as tmp,patch("sg_log.os.fsync"):
                    outputs,trace,arc = fixture(Path(tmp)/flow.RUN.name,[code])
                    self.assertEqual([r["outcome"] for r in outputs],["ok"]*2)
                    self.assertTrue(all(t["used"]==[m] for t in trace))
                    self.assertGreater(len(outputs[1]["nodes"]),len(outputs[0]["nodes"]))
                    self.assertTrue(outputs[0]["edges"])

    def test_joint_models_and_no_region(self):
        with tempfile.TemporaryDirectory() as tmp,patch("sg_log.os.fsync"):
            arms = ["B-JQ-PQ","A-OG-FG","B-JQ-PG","A-OQD-FQ","A-OGD-PG","B-JQD-PG"]
            outputs,trace,arc = fixture(Path(tmp)/flow.RUN.name,arms,False)
            self.assertEqual(len(outputs),12)
            self.assertTrue(all(r["outcome"]=="ok" and r["nodes"] for r in outputs))
            self.assertFalse(any(v["stage"]=="crop" for v in arc.tasks.values()))
            for a,b in zip(outputs[::2],outputs[1::2]):
                self.assertEqual(a["edges"],b["edges"])

    def test_bad_upstream(self):
        with tempfile.TemporaryDirectory() as tmp,patch("sg_log.os.fsync"):
            outputs,_,arc = fixture(Path(tmp)/flow.RUN.name,["C-JQ","A-OG-FG","B-JQD-PG"],True,True)
            self.assertEqual([x["outcome"] for x in outputs],["upstream_failed"]*2+["ok"]*2+["upstream_failed"]*2)

    def test_selection(self):
        stats = [dict(id=c["condition_id"],hit=1,reverse=0) for c in p.FIXED]
        source = dict(groups={"all":stats},images=40)
        result = p.choose(source)
        self.assertEqual(len(result),6)
        self.assertEqual(len(set(p.arms(result))),12)
        self.assertEqual(result[0]["condition_id"],"A-OQ-FQ")
        next(x for x in stats if x["id"]=="A-OQ-FQ")["reverse"]=1
        self.assertNotEqual(p.choose(source)[0]["condition_id"],"A-OQ-FQ")
        stats[0]["hit"]=4
        self.assertEqual(p.choose(source)[0]["condition_id"],stats[0]["id"])
        with self.assertRaises(ValueError):
            p.choose(dict(source,images=39))


if __name__=="__main__":
    unittest.main()
