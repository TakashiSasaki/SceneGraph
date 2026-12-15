from pathlib import Path
import tempfile
import unittest
import graphs as g
from sg_log import HERE,ROOT,Journal,digest,stream_rows
from vision import CLASSES
from run_core import plan_sources


class Graphs(unittest.TestCase):
    def test_real_inputs(self):
        r=next(stream_rows(HERE/"runs/smoke-v1/sources.jsonl")) if (HERE/"runs/smoke-v1/sources.jsonl").exists() else None
        if not r:
            self.skipTest("no local smoke inputs")
        raw=(ROOT/r["path"]).read_bytes()
        nodes=[dict(id="n1",uid="OQ/n1",label="person",bbox=[.1,.2,.45,.55]),
               dict(id="n2",uid="OQ/n2",label="dog",bbox=[.3,.1,.8,.6])]
        self.assertEqual(g.make_request("G","i",raw,nodes,"P"),g.make_request("G","i",raw,nodes[::-1],"P"))
        extra=[dict(nodes[0],uid="D/n1"),dict(nodes[0],uid="D/n2",label="dog")]
        merged,trace=g.merge(nodes,extra)
        self.assertEqual(len(merged),3)
        self.assertEqual([k["kept"] for k in trace],[False,True])

    def test_decode(self):
        meta=dict(display=dict(A="OQ/n1",B="OQ/n2"),description="A dog is on the chair.")
        edge=dict(subject_id="A",predicate="on",object_id="B",quote="is on")
        result=g.decode(dict(data=dict(edges=[edge,edge,dict(edge,object_id="C"),dict(edge,object_id="A"),
            dict(edge,object_id="A",subject_id="B",quote="fabricated"),{}])),meta)
        self.assertEqual(result["edges"][0]["span"],[6,11])
        self.assertEqual([x["reason"] for x in result["issues"]],
                         ["duplicate","unknown","self","unsupported_quote","malformed"])

    def test_full_flow(self):
        r=next(stream_rows(HERE.parent/"003/images.jsonl"))
        r.update(path=(HERE.parent/"003"/r["path"]).relative_to(ROOT).as_posix())
        ident=r["id"]
        with tempfile.TemporaryDirectory() as tmp:
            j=Journal(tmp,"test")
            plan_sources(j,[r])
            nodes=[dict(id="n1",label=CLASSES[0],bbox=[.1,.1,.5,.5]),
                   dict(id="n2",label=CLASSES[1],bbox=[.4,.2,.9,.8])]
            d="D00/"+ident
            j.plan(d,"D00","D",ident)
            for t in list(j.tasks):
                if t.startswith("graph/"):
                    continue
                data={"nodes":nodes,"data":{"edges":[]},"text":"testing"}
                if t=="G/description/"+ident:
                    data={"_outcome":"truncated"}
                j.execute(t,dict(key=t),lambda f:data)
            for m in "QG":
                jobs,_=g.expand(j,r,m)
                for tid,(spec,group,method,desc) in jobs.items():
                    meta=j.tasks[tid]["meta"]
                    ids=list(meta["display"])
                    data={"data":{"edges":[dict(subject_id=ids[0],predicate="on",object_id=ids[1],quote="testing")]}}
                    if method=="P" and m=="Q" and spec["source_scope"]==["OQ"]:
                        data={"_outcome":"invalid"}
                    j.execute(tid,spec,lambda f:data)
            g.assemble(j,[r])
            seq=j.seq
            g.assemble(j,[r])
            self.assertEqual(j.seq,seq)
            self.assertEqual(j.result("graph/C-VQ/"+ident)["verification"][0]["decision"],"missing")
            self.assertEqual(len(j.result("graph/C-VG/"+ident)["edges"]),1)
            self.assertEqual(j.tasks["graph/C-TG/"+ident]["state"],"upstream_failed")
            self.assertEqual(j.snapshot()["first_open"],None)


if __name__=="__main__":
    unittest.main()
