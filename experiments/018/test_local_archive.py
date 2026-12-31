"""Check dispatch and damaged evidence without dispatching a job or calling a model."""
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import local_archive as a
import local_prefix as prefix


def events(n,q):
    commands=[q[k]["command"].split() for k in (n,n+1)]
    seq=[]
    for i,cmd in enumerate(commands):
        key=q[n+i]["dispatch_sha256"]
        for j,kind in enumerate(("start","done")):
            seq.append(dict(event=kind,key=key,pid=5,job=cmd,exit=0,log=f"{i:03d}-{key[:10]}.log",
                            utc=f"2026-12-31T20:00:0{2*i+j}+00:00"))
    return seq+[dict(event="drained",pid=5,key=a.sha(a.pack(commands)),n=2,utc="2026-12-31T20:00:04+00:00")]


class TestLocalArchive(unittest.TestCase):
    def test_dispatch(self):
        q=a.script_jobs()
        for n in a.PLANS:
            seq=events(n,q)
            def read_steps(items):
                return a.ledger(q,n,b"".join(map(a.packed,items)))
            self.assertEqual([s["number"] for s in read_steps(seq)],[n,n+1])
            with self.assertRaises(ValueError):read_steps(seq[:-1])
            with self.assertRaises(ValueError):read_steps([*seq[:3],dict(seq[3],exit=2),seq[4]])
            with self.assertRaises(ValueError):read_steps([*seq[:2],dict(seq[2],key="0"*64),*seq[3:]])

    def test_frozen(self):
        for n in a.PLANS:
            raw=a.frozen(n)
            man=json.loads(raw["manifest.json"])
            self.assertEqual(man["run_id"],a.PREPARED[n-1])
            self.assertEqual(man["config_sha256"],a.sha(a.pack(man["config"])))
            self.assertEqual(a.sha(raw["requests.jsonl"]),man["config"]["requests_sha256"])

    def test_edges(self):
        cfg=dict(top=["R4-Q"],conditions=["R4-Q-"+m for m in a.MODES],sources=[{"id":"f"}],
                 source_run="parent",source_pin={})
        rec=dict(records=2,calls=0,run="run")
        row=dict(condition="R4-Q",id="f",outcomes={},evidence={},costs={},comparisons={})
        preds=b""
        for m in a.MODES:
            c="R4-Q-"+m
            preds+=a.packed(dict(id="f",condition=c,task_id=c+"/f",outcome="ok",source_ref=m,
                                 edges=[dict(subject_id="a",predicate="on",object_id="b")]))
            row["outcomes"][m]="ok"
            row["evidence"][m]=m
            row["costs"][m]=dict(attempts=0,calls=0,attempt_seconds=0)
        counts=dict(edges_both=1,edges_union=1)
        row["comparisons"]["global-group_vs_local"]=dict(counts=counts)
        report=dict(run="run",parent="parent",source_pin={},child_pin={"predictions.jsonl":a.sha(preds)},frames=[row])
        def verify():
            a.verify_public(cfg,rec,report,b"attempt\ttask\n",preds)
        verify()
        counts["edges_both"]=0
        with self.assertRaisesRegex(ValueError,"directed edges"):verify()
        row["outcomes"]["local"]="incomplete"
        with self.assertRaisesRegex(ValueError,"graph link"):verify()


DATA=a.ROOT/"experiments/016"
SOURCE=DATA/"runs/tum-local-v1"
REPORT=DATA/"measurements/tum-local-v1.json"


@unittest.skipUnless((SOURCE/"predictions.jsonl").exists() and REPORT.exists(),
                     "optional offline replay needs the original TUM pilot and its parent")
class TestArchivedPilot(unittest.TestCase):
    def test_rebuild_and_reject_corruption(self):
        report=REPORT.read_bytes()
        cfg=a.read(SOURCE/"manifest.json")["config"]
        plan={k:(SOURCE/k).read_bytes() for k in a.FIXED}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()/"tum-local-v1.zip"
            a.make(SOURCE,path)
            rec,calls,preds=a.inspect(path,plan,report)
            self.assertEqual((rec["records"],rec["calls"],rec["omitted_crops"]),(48,158,68))
            man=plan["manifest.json"]
            completed=prefix.ended(SOURCE,json.loads(man))
            self.assertEqual(len(completed),158)
            chunks=[]
            with zipfile.ZipFile(path) as archive:
                for start,end in ((1,41),(42,158)):
                    body=prefix.seal(SOURCE,man,completed[start-1:end],start)
                    prefix.save(path.parent/f"part-{start}.jsonl.gz",body)
                    chunks.extend(prefix.verify(body,man,start,archive))
                    self.assertNotIn(b'crop.jpg',body)
                    with self.assertRaisesRegex(ValueError,"wrong interval"):
                        prefix.verify(body,man,start+1)
                    with self.assertRaisesRegex(ValueError,"wrong interval"):
                        prefix.verify(body+b"\n",man,start)
            prefix.compare(chunks,calls)
            with self.assertRaisesRegex(ValueError,"final timing"):
                prefix.compare(chunks[1:],calls)
            a.verify_public(cfg,rec,json.loads(report),calls,preds)
            dest=path.parent/SOURCE.name
            a.restore(path,dest,report)
            files=[p for p in dest.rglob("*") if p.is_file()]
            self.assertEqual(len(files),rec["files"]+rec["omitted_crops"])
            for p in files:
                self.assertEqual(a.file_sha(p),a.file_sha(SOURCE/p.relative_to(dest)))
            with self.assertRaisesRegex(ValueError,"fresh run"):
                a.restore(path,dest,report)
            with zipfile.ZipFile(path,"a") as z:
                self.assertFalse(any(k.endswith(".jpg") for k in z.namelist()))
                z.writestr("../extra",b"forbidden")
            with self.assertRaisesRegex(ValueError,"inventory"):a.inspect(path,plan,report)


if __name__=="__main__":
    unittest.main()
