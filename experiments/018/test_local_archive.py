"""Check dispatch and damaged evidence without dispatching a job or calling a model."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import local_archive as a
import local_prefix as prefix
import local_pairs as pairs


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
    def test_local_limit_and_repeated_tail(self):
        import local_failures as failures
        def response(tokens):
            prompt=544 if tokens==4096 else 7000
            raw=json.dumps({"choices":[{"finish_reason":"length","message":{"content":"abc"*200}}],
                            "usage":{"prompt_tokens":prompt,"completion_tokens":tokens}})
            call=dict(outcome="truncated",finish="length",prompt_tokens=prompt,generated_tokens=tokens,
                      response_sha256=prefix.sha(raw.encode()),repeat_period_at_limit=3 if tokens==4096 else 0)
            return call,raw
        call,raw=response(4096)
        self.assertEqual(failures.truncation(call,raw),("max_tokens",3))
        self.assertEqual(failures.truncation(dict(outcome="invalid"),""),("-",None))
        self.assertEqual(failures.truncation(*response(1192)),("other_truncation",None))
        for changed in (dict(generated_tokens=4000),dict(prompt_tokens=6999),
                        dict(repeat_period_at_limit=0),dict(response_sha256="0"*64)):
            with self.assertRaises(ValueError):failures.truncation(dict(call,**changed),raw)

    def test_node_issue_diagnostics(self):
        import local_failures as failures
        allowed=failures.kinds(613)
        self.assertIn("item",allowed)
        nodes=[{"id":"n1","label":"switch","kind":"item"},
               {"id":"n2","label":"   ","kind":"item"},
               {"id":"n1","label":"another","kind":"no-such-kind"}]
        self.assertEqual(failures.issues([],allowed),[])
        self.assertEqual(failures.issues(nodes,allowed),[(2,"blank_label"),(3,"duplicate_id"),(3,"bad_kind")])

    def test_read_only_comparison_never_repairs_changed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            name="test.bin"
            original=b"x"*(1<<20)+b"z"
            target=root/name
            target.write_bytes(original)
            a.compare_member(root,name,io.BytesIO(original))
            for damaged in [original[:-1],original+b"!",original[:-1]+b"a",b""]:
                with self.assertRaisesRegex(ValueError,"original"):
                    a.compare_member(root,name,io.BytesIO(damaged))
                self.assertEqual(target.read_bytes(),original)
            for missing in ["missing.bin","../test.bin"]:
                with self.assertRaises(ValueError):a.compare_member(root,missing,io.BytesIO(original))
            self.assertEqual(list(root.iterdir()),[target])
            for args in [dict(restore_to=target),dict(capture=True)]:
                with self.assertRaisesRegex(ValueError,"separately"):
                    a.record(610,root,compare_existing=True,**args)

    def test_cli_reads_completed_run_once(self):
        raw=a.WORK/"pc-610/box-k2-local-v1.zip"
        if not raw.is_file() or not (a.RECORDS/"pc-610/closed/receipt.json").exists():
            self.skipTest("requires the verified PC 610 archive")
        cmd=[sys.executable,"-B","-S","-X","utf8",a.__file__,"610","--offline"]
        result=subprocess.run(cmd,capture_output=True,check=True,encoding="utf8")
        self.assertEqual(result.stdout.count("verified box-k2-local-v1 "),1)
        self.assertIn(a.file_sha(raw),result.stdout)

    def test_direction_and_fallback(self):
        m,n=pairs.MODES
        row=dict(condition="R4-G",id="item",leaf_groups=2,full_frame_fallbacks=1,missing={},
                 outcomes={m:"ok",n:"ok"},evidence={m:"a",n:"b"},
                 costs={key:dict(attempts=2,attempt_seconds=1.5,unknown_durations=0) for key in (m,n)},
                 comparisons={m+"_vs_"+n:dict(counts=dict(edges_union=2))})
        graphs={"R4-G-"+mode+"/item":dict(id="item",clip_id="box",frame_id="1",t_ms=5,sha256="sha",
               source_ref=row["evidence"][mode],outcome="ok",
               edges=[dict(subject_id=s,object_id=t,predicate="inside")]) for mode,s,t in ((m,1,2),(n,2,1))}
        one=pairs.one(610,row,graphs)
        self.assertEqual((one["group_images"],one["shared_inside"],one["global_edges"]),("mixed",0,1))
        row["full_frame_fallbacks"]=2
        self.assertEqual(pairs.one(610,row,graphs)["group_images"],"all_full")
        row["full_frame_fallbacks"]=3
        with self.assertRaisesRegex(ValueError,"fallback"):pairs.one(610,row,graphs)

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
            index={p["task_id"]:p for p in map(json.loads,preds.splitlines())}
            rows=[pairs.one(0,r,index) for r in json.loads(report)["frames"]]
            self.assertEqual(len(rows),24)
            check=[r for r in pairs.summarize(rows) if r["group_images"]=="all"]
            self.assertEqual(sum(r["local_attempts"]+r["global_attempts"] for r in check),158)
            dest=path.parent/SOURCE.name
            with self.assertRaisesRegex(ValueError,"missing original"):
                a.restore(path,dest,report,compare_existing=True)
            a.restore(path,dest,report)
            a.restore(path,dest,report,compare_existing=True)
            files=[p for p in dest.rglob("*") if p.is_file()]
            self.assertEqual(len(files),rec["files"]+rec["omitted_crops"])
            for p in files:
                self.assertEqual(a.file_sha(p),a.file_sha(SOURCE/p.relative_to(dest)))
            with self.assertRaisesRegex(ValueError,"fresh run"):
                a.restore(path,dest,report)
            changed=next(p for p in files if p.suffix==".jpg")
            changed.write_bytes(b"corruption")
            with self.assertRaisesRegex(ValueError,"original differs"):
                a.restore(path,dest,report,compare_existing=True)
            self.assertEqual(changed.read_bytes(),b"corruption")
            with zipfile.ZipFile(path,"a") as z:
                self.assertFalse(any(k.endswith(".jpg") for k in z.namelist()))
                z.writestr("../extra",b"forbidden")
            with self.assertRaisesRegex(ValueError,"inventory"):a.inspect(path,plan,report)


if __name__=="__main__":
    unittest.main()
