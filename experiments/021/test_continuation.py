"""Offline checks on the real queue, prior digests, source generator and verified continuations."""
import ast
import base64
import csv
import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zipfile
import zlib
from unittest.mock import patch

import collect_colab as c
import make
import timing
import zip_delta
import live_attempts as live
import continuations
from capture import RECORDS, ROOT, read
import stage_archive
import stage_index
import verify


class Continuations(unittest.TestCase):
    def test_delta_checkpoint_replay_rejects_bad_base_or_edited_receipt(self):
        import checkpoint as cp
        from capture import packed, put, sha
        def make_bytes(n):
            data=io.BytesIO()
            with zipfile.ZipFile(data,"w") as z:
                z.writestr("shared",b"x"*4096)
                z.writestr("stage",str(n))
            return data.getvalue()
        old,new=make_bytes(2),make_bytes(3)
        delta=zip_delta.encode(old,new)
        def describe(data):
            return dict(name="test.zip",bytes=len(data),sha256=sha(data))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            run=root/"live"
            old_file=root/"work/prev/remote/test.zip"
            put(old_file,old)
            put(root/"records/prev/archive-0944.json",packed(dict(archive=describe(old))))
            put(run/"transfer/transfer-1.z",delta)
            args=(run,1,describe(new),"prev",944)
            with patch.object(cp,"RECORDS",root/"records"),patch.object(cp,"WORK",root/"work"):
                with self.assertRaises(ValueError):cp.snapshot(*args,"f"*64)
                rebuilt,note=cp.snapshot(*args,sha(delta))
                self.assertEqual(rebuilt.getvalue(),new)
                pin=run/"checkpoint-0001/delta.json"
                put(pin,packed(note))
                self.assertEqual(cp.snapshot(*args,None)[0].getvalue(),new)
                self.assertFalse((pin.parent/"test.zip").exists())
                pin.write_bytes(packed(dict(note,previous="other")))
                with self.assertRaises(ValueError):cp.snapshot(*args,None)
                pin.write_bytes(packed(note))
                old_file.write_bytes(new)
                with self.assertRaises(ValueError):cp.snapshot(*args,None)

    def test_cache_repair_keeps_old_bytes_and_detects_equal_size_damage(self):
        import cache_inputs as cache
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=root/"supplied"
            b=root/"cached"
            a.write_bytes(b"verified")
            for old in (b"ver",b"damaged!"):
                if b.exists():b.unlink()
                b.write_bytes(old)
                self.assertEqual(cache.stage_file(a,b),"linked")
                self.assertEqual(b.read_bytes(),b"verified")
                self.assertEqual(cache.stage_file(a,b),"reused")
                self.assertIn(old,[p.read_bytes() for p in root.glob(".incomplete-*")])
            self.assertEqual(a.read_bytes(),b"verified")

    def test_cache_io_interruption_does_not_publish_partial_files(self):
        import cache_inputs as cache
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=root/"supplied"
            b=root/"cache/target"
            a.write_bytes(b"verified")
            stat=Path.stat
            def cross_device(path,*args,**kw):
                res=stat(path,*args,**kw)
                if path!=a:return res
                fields=list(res)
                fields[2]=res.st_dev+1
                return os.stat_result(fields)
            def interrupt(src,dst):
                dst.write_bytes(b"bad")
                raise OSError("copy interrupted")
            with patch.object(Path,"stat",cross_device):
                with patch.object(cache.shutil,"copyfile",interrupt), self.assertRaises(OSError):
                    cache.stage_file(a,b)
                self.assertFalse(b.exists())
                self.assertEqual(cache.stage_file(a,b),"copied")
                self.assertEqual(b.read_bytes(),b"verified")
                self.assertEqual(cache.stage_file(a,b),"reused")

    def test_interrupted_frame_retains_only_complete_model_calls(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()/"sample"
            out=root.parent/"sg021-live-test"
            out.mkdir()
            config={"model":"G"}
            man=dict(run_id=root.name,config=config,config_sha256=live.digest(live.pack(config)))
            old=b'{"event":"end"}\n'
            base=root.with_suffix(".zip")
            with zipfile.ZipFile(base,"w") as z:
                z.writestr("manifest.json",live.pack(man))
                z.writestr("attempts.jsonl",old)
            h=live.digest(base.read_bytes())
            folder=root/"raw"/"aa"/("a"*32)
            folder.mkdir(parents=True)
            (root/"manifest.json").write_bytes(live.pack(man))
            req={"model":"G","image_sha256":"a"*64}
            fp=live.digest(live.pack([man["config_sha256"],req]))
            raw=b"example"
            result=dict(response_sha256=live.digest(raw),usage={"completion_tokens":4096},text="a"*1000)
            answer=dict(result=result,request_sha256=fp,duration_s=2,outcome="truncated")
            row=dict(event="end",attempt_id=folder.name,run_id=root.name,log_ref=folder.relative_to(root).as_posix(),
                     request_sha256=fp,duration_s=2,outcome="truncated")
            line=live.pack(row)+b"\n"
            (root/"attempts.jsonl").write_bytes(old+line+b'{"event":"start"}\n{"eve')
            (folder/"input.json").write_bytes(live.pack(req))
            (folder/"output.json").write_bytes(live.pack(answer))
            (folder/"response.bin").write_bytes(raw)
            name,size,sha=live.capture(root,base,h,out.name,out)
            self.assertEqual(live.capture(root,base,h,out.name,out),(name,size,sha))
            args=(out/name,sha,base,h,out.name)
            result=live.check(*args)
            self.assertEqual(result["calls"],1)
            self.assertEqual(result["counts"],dict(truncated=1,at_cap=1,periodic_at_cap=1))
            self.assertFalse(result["verified_against_final"])
            for change in (False,True):
                final=out/("changed.zip" if change else "sealed.zip")
                with zipfile.ZipFile(final,"w") as z:
                    z.writestr("attempts.jsonl",old+line)
                    for f in folder.iterdir():
                        z.writestr(f.relative_to(root).as_posix(),
                                   b"bad" if change and f.name=="response.bin" else f.read_bytes())
                params=(*args,final,live.digest(final.read_bytes()))
                if change:
                    with self.assertRaisesRegex(ValueError,"disagrees"):live.check(*params)
                else:self.assertTrue(live.check(*params)["verified_against_final"])
            with self.assertRaisesRegex(ValueError,"transfer digest"):
                live.check(out/name,"0"*64,base,h,out.name)
            (root/"attempts.jsonl").write_bytes(old+line+line)
            with self.assertRaisesRegex(ValueError,"duplicate end"):live.capture(root,base,h,out.name,out)

    def test_graph_pairs(self):
        def graph(i,m,outcome):
            arm=f"R1-Q-staged-{m}"
            return dict(id=i,task_id=arm+"/"+i,condition=arm,outcome=outcome)
        rows=[]
        for i,x in enumerate(("ok","incomplete")):
            for j,y in enumerate(("ok","incomplete")):
                ident=str(i*2+j)
                rows+=[graph(ident,"global",x),graph(ident,"local",y)]
        rows.append(graph("4","global","ok"))
        self.assertEqual(continuations.pairs(rows,"Q"),dict(zip("0123",continuations.STATES)))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            continuations.pairs(rows+[rows[0]],"Q")
        with self.assertRaisesRegex(ValueError,"partial"):
            continuations.pairs(rows+[graph("5","local","ok")],"Q")
        data={(r["run"],r["number"]):r for r in continuations.table()}
        last=data["sg021-tum-q-20270101-e1",1363]
        self.assertEqual([last[k] for k in continuations.STATES],[36,0,1,19])
        self.assertEqual([last["added"],last["new_both_ok"],last["new_local_only"]],[12,8,1])
        self.assertEqual(data["sg018-stage-tum-20261231-a4",944]["calls_in_partial"],6)

    def test_append_only_log_preserves_original_zip_bytes(self):
        def journal(body):
            data=io.BytesIO()
            with zipfile.ZipFile(data,"w") as z:
                z.writestr("attempts.jsonl",body)
                z.writestr("tail",b"last")
            return data.getvalue()
        body=b"".join((make.sha(str(i).encode())+"\n").encode() for i in range(4096))
        older=journal(body)
        variants=(body+b"appended\n",body[:-120],body[:-8]+b"changed!",b"new first"+body)
        for i,x in enumerate(variants):
            latest=journal(x)
            patch_bytes=zip_delta.encode(older,latest)
            if i<3:self.assertLess(len(patch_bytes),len(body)//30)
            self.assertEqual(zip_delta.decode(older,patch_bytes,len(latest),make.sha(latest)),latest)

    def test_transport_does_not_change_a_zip(self):
        def raw(stamp,count):
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,"w") as z:
                for i in range(count):
                    entry=zipfile.ZipInfo(f"units/{i}.json",(2026,12,20,11,stamp,0))
                    data=" ".join(make.sha(str(n+i).encode()) for n in range(50))
                    z.writestr(entry,data.encode(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=4)
                z.writestr("n",str(count).encode())
            return stream.getvalue()
        a,b=raw(5,10),raw(45,11)
        patch_bytes=zip_delta.encode(a,b)
        self.assertLess(len(patch_bytes),len(b)//2)
        self.assertEqual(zip_delta.decode(a,patch_bytes,len(b),make.sha(b)),b)
        for base,payload,size,digest in [(a,patch_bytes[:-1],len(b),make.sha(b)),
                                       (a,patch_bytes,len(b)-1,make.sha(b)),
                                       (a,patch_bytes,len(b),"0"*64),
                                       (b"",patch_bytes,len(b),make.sha(b)),
                                       (a,patch_bytes+b"X",len(b),make.sha(b))]:
            with self.assertRaises((ValueError,zlib.error)):
                zip_delta.decode(base,payload,size,digest)
        with tempfile.TemporaryDirectory() as d:
            old,new,delta,dest=[Path(d)/name for name in ["old","new","delta","output"]]
            old.write_bytes(a)
            new.write_bytes(b)
            r=zip_delta.create(old,make.sha(a),new,make.sha(b),delta)
            args=old,make.sha(a),delta,r["sha256"],dest,len(b),make.sha(b)
            zip_delta.recover(*args)
            self.assertEqual(dest.read_bytes(),b)
            dest.write_bytes(a)
            with self.assertRaises(ValueError):zip_delta.recover(*args)
            self.assertEqual(dest.read_bytes(),a)

    def test_missing_runtime_retains_only_previous_graphs(self):
        folder=make.HERE/"failures/sg021-tum-q-20261231-c2"
        failure=read(folder/"failure.json")
        plan=failure["request"]
        self.assertFalse((RECORDS/folder.name).exists())
        source=gzip.decompress((folder/"source.py.gz").read_bytes())
        log=(folder/"worker.partial.log").read_bytes()
        self.assertEqual(make.sha(log),failure["partial_log_sha256"])
        self.assertEqual(make.sha(source),failure["source_sha256"])
        self.assertEqual((source,plan),make.build(folder.name,1363,"T4",26700,240,
                                                plan["previous"],plan["reuse"]))
        self.assertEqual(failure["observed_pairs"],len([x for x in log.splitlines() if x.startswith(b"staged ")]))
        self.assertFalse(any(x.startswith(b"RESULT ") for x in log.splitlines()))
        self.assertEqual(failure["new_sealed_pairs"],0)
        self.assertIsNone(failure["exit_code"])
        self.assertEqual(failure["artifact_states"],["runtime_unavailable"]*4)
        self.assertEqual(failure["resume_from"],plan["previous"])
        self.assertLess(c.instant(failure["last_log_read_utc"]),c.instant(failure["unavailable_check_utc"]))
        self.assertLess(c.instant(failure["unavailable_check_utc"]),c.instant(failure["expire_time_reported_at_last_read"]))

    def test_transfer_manifest_links_to_the_original_log(self):
        rid="sg021-tum-q-20261231-b1"
        path=RECORDS/rid
        result=(path/"result.json").read_bytes()
        log=gzip.decompress((path/"worker.log.gz").read_bytes())
        pins,arc=zip_delta.job_info(rid,1363,log,result)
        self.assertEqual(arc,read(path/"archive-1363.json")["archive"])
        for name,h in pins.items():self.assertEqual(make.sha((path/name).read_bytes()),h)
        for bad in [(rid,944,log,result),("sg021-other-worker",1363,log,result),
                    (rid,1363,log+log,result),(rid,1363,log,result+b" ")]:
            with self.assertRaises(ValueError):
                zip_delta.job_info(*bad)

    def test_checkpoint_spacing(self):
        for every in [1,2,10]:
            raw,plan=make.build("sg021-test-checkpoints",1363,"T4",2380,240,
                                prior="sg021-tum-q-20261231-b1",checkpoint_every=every)
            self.assertEqual(plan.get("checkpoint_every",10),every)
            self.assertEqual(raw.count(f"if (index+1)%{every}==0:".encode()),1)
        for every in [0,-1,11,True,1.5]:
            with self.assertRaisesRegex(ValueError,"checkpoint interval"):
                make.build("sg021-test-checkpoints",1363,"T4",2380,240,checkpoint_every=every)

    def test_refused_launch_not_counted(self):
        for prefix,number,work in [("sg021-tum-q-20270101-d",1363,2220),
                                   ("sg021-tum-g-20270102-u",944,2190)]:
            with self.subTest(prefix=prefix):
                self.refused_run(prefix,number,work)

    def refused_run(self,prefix,number,work):
        rid=prefix+"3"
        f=read(make.HERE/"failures"/rid/"failure.json")
        self.assertFalse((RECORDS/rid).exists())
        self.assertIsNone(f["pid"])
        self.assertIsNone(f["exit_code"])
        self.assertFalse(f["inference_started"])
        self.assertEqual(f["status"],"needs_verification")
        self.assertEqual(f["files_observed"],[rid+".py"])
        self.assertEqual(f["host_registry_status"],"runtime_deleted")
        self.assertTrue(f["released_after_prior_recovery"])
        if number==944:
            self.assertTrue(all(f[k] for k in ("log_absent","reservation_absent","worker_directory_absent")))
            self.assertTrue(f["preflight"]["listed"])
            self.assertEqual(f["preflight"]["assignments"],1)
            self.assertEqual(f["post_release"],{"assignments":0,"ccu_per_hour":0})
        raw,q=make.build(rid,number,"T4",work,240,prefix+"2",prefix+"1",1)
        self.assertEqual(q,f["request"])
        self.assertEqual(make.sha(raw),f["uploaded_sha256"])
        record=read(RECORDS/q["previous"]/"vm-exit.json")
        self.assertEqual(json.loads(record["exit_text"])["returncode"],f["previous_exit"])
        self.assertEqual(record["host_status"],"runtime_unavailable")

    def test_matched_incidents_and_graph_coverage(self):
        import matched_limits as m
        cases=m.read_rows(m.ISSUES.read_bytes())
        data=m.verify(m.ISSUES.read_bytes())
        self.assertEqual((len(cases),len(data)),(475,128))
        for n,frames,ok,blocked,cap,periodic,global_edges,local_edges in (
                (938,38,24,0,0,0,9,9),(944,38,5,31,269,234,5,5),
                (1070,26,20,0,0,0,11,8),(1076,26,4,22,126,118,4,4)):
            subset=[x for x in data if x["number"]==n]
            self.assertEqual(len(subset),frames)
            self.assertEqual(sum(r["failure_stage"]=="none" for r in subset),ok)
            self.assertEqual(sum(bool(r["object_token_limit"]) for r in subset),blocked)
            self.assertEqual(sum(r["object_token_limit"] for r in subset),cap)
            self.assertEqual(sum(r["periodic_object_limit"] for r in subset),periodic)
            self.assertEqual(sum(bool(r["global_edges"]) for r in subset),global_edges)
            self.assertEqual(sum(bool(r["local_edges"]) for r in subset),local_edges)
        with self.assertRaisesRegex(ValueError,"duplicate incident"):m.summarize(cases+cases[:1])
        with self.assertRaisesRegex(ValueError,"mismatched selected attempt"):
            m.summarize([dict(cases[0],tokens="9001"),*cases[1:]])

    def test_first_request_excludes_cumulative_prefix_and_preserves_missing_timings(self):
        with (make.EXP/"018/stage-times.tsv").open(encoding="utf8") as f:
            rows={r["run"]:r for r in csv.DictReader(f,delimiter="\t")}
        base="sg021-tum-g-20270101-"
        d1=timing.first_request(rows[base+"d1"])
        self.assertEqual((d1["reuse"],d1["reason"],d1["request_s"]),("new_vm","failed",240.142))
        self.assertEqual((d1["prompt_s"],d1["generated_tokens"],d1["generation_s"]),("","",""))
        self.assertEqual(d1["retry_outcome"],"truncated")
        self.assertEqual(d1["retry_attempt"],"9154ad22606c41888401a60d1143ecf9")
        d2=timing.first_request(rows[base+"d2"])
        self.assertEqual((d2["reuse"],d2["prompt_s"],d2["retry_attempt"]),("same_job",1.324,"-"))
        self.assertEqual(timing.first_request(rows[base+"a1"])["reuse"],"other_job")
        self.assertEqual(timing.first_request(rows[base+"c1"])["reason"],"max_tokens")
        with self.assertRaisesRegex(ValueError,"interval requests"):
            timing.first_request(dict(rows[base+"c1"],new_calls="2"))

    def test_matched_request_arms(self):
        import view_inputs as views
        content=views.DETAIL.read_bytes()
        checks=views.check(content)
        self.assertEqual([sum(x[key] for x in checks) for key in
                          ("pairs","same_input","same_input_text_equal","different_crop","different_prompt",
                           "global_only","local_only","same_input_both_invalid")],[814,217,217,561,36,8,6,2])
        rows=views.read_rows(content)
        r=next(r for r in rows if r["global_rect"]==r["local_rect"] and r["global_prompt"]==r["local_prompt"])
        r["local_prompt"]="a"*64 if r["local_prompt"]!="a"*64 else "b"*64
        with self.assertRaisesRegex(ValueError,"request identity"):views.summarize(rows)
        with self.assertRaisesRegex(ValueError,"unmatched frame"):views.summarize(rows[1:])

    def test_host_seconds_and_vm_timestamp_stay_distinct(self):
        rid="sg021-tum-g-20270101-f2"
        r=read(RECORDS/rid/"submission.json")
        start=c.instant(read(RECORDS/rid/"result.json")["started_utc"])
        self.assertTrue(c.launch_order(r,start))
        self.assertAlmostEqual((start-c.instant(r["launched_utc"])).total_seconds(),-0.213884)
        self.assertFalse(c.launch_order(dict(r,launched_utc="2027-01-01 04:16:53 UTC"),start))
        self.assertFalse(c.launch_order(dict(r,launched_utc="2027-01-01T04:16:52.000000+00:00"),start))
        self.assertFalse(c.launch_order(dict(r,allocated_utc=r["launched_utc"]),start))

    def test_gpu_time_and_capacity(self):
        table={r["run"]:r for r in timing.table()}
        first=table["sg021-tum-q-20261231-b1"]
        self.assertEqual((first["calls"],first["new_frame_pairs"],first["used"]),(170,11,1))
        self.assertEqual(first["device_s"],first["worker_s"])
        self.assertEqual(first["request_share_pct"],80.73)
        multi=table[make.TUM]
        self.assertEqual((multi["allocated"],multi["used"],multi["calls"]),(2,2,53))
        self.assertAlmostEqual(multi["device_s"],2*multi["worker_s"],delta=0.002)
        self.assertGreater(multi["request_s"],multi["worker_s"])
        self.assertLess(multi["request_s"],multi["device_s"])
        with (make.EXP/"018/stage-times.tsv").open(encoding="utf8") as f:
            rows=[r for r in csv.DictReader(f,delimiter="\t") if r["run"]==make.TUM]
        with self.assertRaisesRegex(ValueError,"job count"):
            timing.measure(make.TUM,rows[:1])
        with self.assertRaisesRegex(ValueError,"stage timing"):
            timing.measure(make.TUM,[dict(rows[0],new_request_s="1000000"),rows[1]])

    def test_server_readiness_failure(self):
        rid="sg021-tum-g-20270102-v1"
        folder=make.HERE/"failures"/rid
        r=read(folder/"failure.json")
        src,q=make.build(rid,944,"T4",2570,240,"sg021-tum-g-20270102-u2",None,1,True)
        self.assertEqual((r["request"],r["job_id"],r["runtime_id"]),(q,rid,rid))
        self.assertEqual(gzip.decompress((folder/"source.py.gz").read_bytes()),src)
        self.assertEqual(make.sha(src),r["upload_sha256"])
        self.assertFalse((RECORDS/rid).exists())
        prior=read(RECORDS/q["previous"]/"submission.json")
        self.assertEqual(prior["archive_sha256"],r["prior_archive_sha256"])
        raw=(folder/"result.json").read_bytes()
        result=json.loads(raw)
        log=(folder/"worker.log").read_bytes()
        helper=(folder/"cache.log").read_bytes()
        self.assertEqual((make.sha(raw),len(raw)),(r["result_sha256"],r["result_bytes"]))
        self.assertEqual((make.sha(log),make.sha(helper)),(r["log_sha256"],r["cache_log_sha256"]))
        self.assertEqual((result["run_id"],result["success"],result["device"]),(rid,False,["Tesla T4"]))
        self.assertEqual((result["outputs"]["staged"],result["outputs"]["exit"]),([],{"0":1}))
        self.assertEqual((r["exit_code"],r["cache_exit_code"],r["new_confirmed_attempts"]),(2,1,0))
        self.assertTrue(r["released_after_recovery"])
        self.assertIn(b"TimeoutError: server not ready",log)
        self.assertNotIn(b"READY 944 ",log)
        self.assertNotIn(b"staged freiburg",log)
        self.assertIn(b"unexpected source or cache entry",helper)
        self.assertEqual(log.splitlines()[-1].decode(),f"RESULT {rid} {make.sha(raw)} success False bytes {len(raw)}")

    def test_history_of_prelaunch_failure(self):
        folder=make.HERE/"failures/sg021-tum-q-20261231-c1"
        r=read(folder/"failure.json")
        self.assertFalse((RECORDS/folder.name).exists())
        raw=(folder/"result.json").read_bytes()
        result=json.loads(raw)
        source=gzip.decompress((folder/"source.py.gz").read_bytes())
        self.assertEqual(make.sha(source),r["upload_sha256"])
        self.assertEqual(make.sha(raw),r["result_sha256"])
        self.assertEqual(make.sha((folder/"worker.log").read_bytes()),r["log_sha256"])
        self.assertEqual(result["run_id"],folder.name)
        self.assertEqual(r["exit_code"],2)
        self.assertIs(result["success"],False)
        self.assertNotIn("staged",result["outputs"])
        self.assertIn("rglob",result["error"])
        self.assertNotIn(b'    return base\n',source.split(b'def restore_cached(')[1])

    def test_cached_inputs_return_a_runnable_mount(self):
        # No actual Colab VM, downloads, or model reads. Exercise the real adapter in a private tree.
        with tempfile.TemporaryDirectory() as tmp:
            content=Path(tmp).resolve()/"content"
            cache=content/"sg021-assets"
            root=Path(tmp)/"work/project"
            root.mkdir(parents=True)
            previous="sg021-test-tum-previous"
            def write(path, data):
                path.parent.mkdir(exist_ok=True,parents=True)
                path.write_bytes(data)
                return make.sha(data)
            def local_path(name):
                if str(name).startswith("/content"):return content/str(name)[8:].lstrip("/")
                return Path(name)
            archive=dict(name="test.zip",bytes=3,sha256=write(content/previous/"test.zip",b"arc"))
            parent=dict(success=True,run_id=previous,outputs=dict(staged=[dict(number=1363,archive=archive,records=46)]))
            raw=json.dumps(parent).encode()
            assets={"runtime/pin":dict(sha256=write(cache/"input/runtime/pin",b"assets"))}
            wheel={"av.whl":write(cache/"wheels/av.whl",b"wheel")}
            media={"files":{"libz.so.1":"0"*64,"video.avi":write(cache/"input/video.avi",b"media")}}
            codec={"library_sha256":write(cache/"input/libz.so.1",b"codec")}
            _,_,env=self.scope(1363,"T4")
            env.update(Path=local_path,assets=lambda root:assets)
            env["SPEC"].update(prior_b64=base64.b64encode(raw).decode(),resume={previous:make.sha(raw)},
                assets_sha256=env["save"](root/"assets",assets),media_index=media,
                media_sha256=env["save"](root/"media",media),
                reuse={"from":previous,"dataset":"tum","wheels":wheel,"zlib_ng":codec})
            def fail(*a):self.fail("unexpected download")
            exec((make.HERE/"reuse.py").read_text(encoding="utf8"),env)
            report={"outputs":{}}
            with patch.dict(sys.modules,{"restore":SimpleNamespace(fetch=fail)}):
                mount=env["restore_cached"](root,root,report)
                self.assertEqual(mount,root.parent/"input")
                self.assertEqual(next(mount.rglob("verified-tum.json")),mount/"verified-tum.json")
                self.assertEqual((mount/"video.avi").read_bytes(),b"media")
                self.assertEqual((mount/"test.zip").read_bytes(),b"arc")
                self.assertEqual((root.parent/"wheels/av.whl").read_bytes(),b"wheel")
                self.assertTrue(report["outputs"]["different_build"])
                world=Path(tmp)/"changed/project"
                world.mkdir(parents=True)
                write(cache/"wheels/av.whl",b"wrong")
                with self.assertRaisesRegex(ValueError,"changed cached file"):
                    env["restore_cached"](world,world,{"outputs":{}})
    def scope(self,number,device):
        raw,q=make.build("sg021-test-"+str(number),number,device,2460,240)
        scope={"__name__":"dry_run"}
        exec(compile(raw,"colab.py","exec"),scope)
        return raw,q,scope

    def test_t4_fallbacks_on_a_new_machine(self):
        args=("sg021-test-t4-fallback",944,"T4",2380,240)
        raw,q=make.build(*args,gpu_fallbacks=True)
        self.assertEqual(q["fallback_specs"],["L4","A100"])
        scope={"__name__":"dry_run"}
        exec(compile(raw,"colab.py","exec"),scope)
        for label,family in [("Tesla T4","T4"),("NVIDIA L4","L4"),
                             ("NVIDIA A100-SXM4-40GB","A100"),("NVIDIA A100-PCIE-80GB","A100")]:
            self.assertTrue(scope["allowed_cards"]([label]))
            self.assertEqual(scope["gpu_family"](label),family)
        self.assertFalse(scope["allowed_cards"](["NVIDIA A10"]))
        self.assertIn(b'out["fallback"]=SPEC["machine_shape"]!=gpu_family(names[0])',raw)
        _,previous=make.build(*args)
        self.assertNotIn("fallback_specs",previous)
        self.assertEqual(q["lane_sha256"],previous["lane_sha256"])
        for card in ("L4","A100"):
            with self.assertRaisesRegex(ValueError,"new T4"):
                make.build(*args[:2],card,*args[3:],gpu_fallbacks=True)
        with self.assertRaisesRegex(ValueError,"new T4"):
            make.build(*args,reuse="sg021-tum-q-20270101-e1",gpu_fallbacks=True)

    def test_actual_job_identities(self):
        queue=verify.queue()
        for n,card in zip((1363,944,1076),make.CARDS,strict=True):
            with self.subTest(n=n,card=card):
                raw,q,m=self.scope(n,card)
                self.assertEqual(len(raw),q["bytes"])
                spec=m["SPEC"]
                self.assertEqual(spec["machine_shape"],card)
                self.assertEqual(q["prior_frames"],{1363:12,944:23,1076:26}[n])
                job,=m["staged_jobs"](ROOT)
                self.assertEqual(job,stage_index.selected(queue,spec["dataset"],n))
                data=base64.b64decode(spec["prior_b64"],validate=True)
                self.assertEqual(data,(RECORDS/q["previous"]/"result.json").read_bytes())
                old=json.loads(data)
                self.assertEqual(old["outputs"]["media_sha256"],spec["media_sha256"])
                self.assertEqual(m["digest"](data),spec["resume"][q["previous"]])
                self.assertEqual(m["digest"](m["LANE"].encode()),q["lane_sha256"])
                self.assertEqual(q["timeout_seconds"],3000)
                with tempfile.TemporaryDirectory() as d:
                    self.assertEqual(m["save"](Path(d)/"index.json",spec["media_index"]),spec["media_sha256"])

    def test_predecessor_scope(self):
        args=("sg021-test-944",944,"T4",2460,240)
        self.assertEqual(make.build(*args),make.build(*args,prior=make.TUM))
        for prior in ["../other", "sg018-unknown-worker", "sg021-test-944",
                      "sg018-stage-tum-20261231-a2",make.EGO]:
            with self.subTest(prior=prior),self.assertRaises(ValueError):
                make.build(*args,prior=prior)

    def test_partial_kaggle_image(self):
        prev="sg018-stage-tum-20261231-a4"
        original=read(RECORDS/prev/"stage-0944.json")
        self.assertEqual(original["continued_calls"],6)
        raw,request=make.build("sg021-test-new-944",944,"T4",26700,240,prior=prev,
                               reuse="sg021-tum-q-20261231-b1")
        self.assertEqual(request["prior_frames"],23)
        spec=ast.literal_eval(ast.parse(raw).body[0].value)
        data=base64.b64decode(spec["prior_b64"],validate=True)
        self.assertEqual(spec["resume"],{prev:make.sha(data)})
        self.assertEqual(json.loads(data)["outputs"]["staged"][0]["archive"],original["archive"])
        with self.assertRaisesRegex(ValueError,"direct continuation"):
            make.build("sg021-test-new-1363",1363,"T4",26700,240,prior=prev)

    def test_bad_request(self):
        for args in [("../outside",1363,"T4",1000),("sg021-invalid",938,"T4",1000),
                     ("sg021-invalid",1363,"H100",1000),("sg021-invalid",1363,"L4",50),
                     ("sg021-invalid",944,"T4",116000),("sg021-invalid",944,"T4",600,180,"../a")]:
            with self.subTest(args=args),self.assertRaises(ValueError):
                make.build(*args)

    def test_reject_inexact_resume(self):
        _,_,m=self.scope(1363,"T4")
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            dst=p/"mnt"
            dst.mkdir()
            data=base64.b64decode(m["SPEC"]["prior_b64"])
            (dst/"result.json").write_bytes(data)
            src,=[r for r in json.loads(data)["outputs"]["staged"] if r["number"]==1363]
            (dst/src["archive"]["name"]).write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError,"changed partial run"):
                m["resume_jobs"](p,m["staged_jobs"](ROOT),dst)
            self.assertFalse((p/"experiments").exists())

    def test_readback_and_tamper(self):
        for p,spec,result in c.submissions():
            q=read(p/"submission.json")
            source=gzip.decompress((p/"source.py.gz").read_bytes())
            log=gzip.decompress((p/"worker.log.gz").read_bytes())
            data=(p/"result.json").read_bytes()
            name=f'stage-{spec["jobs"][0]:04d}.json'
            files={k:(p/k).read_bytes() for k in ["pins.json",name]}
            self.assertEqual(ast.literal_eval(ast.parse(source).body[0].value),spec)
            for changed in [dict(q,job_id="sg021-foreign"),dict(q,exit_code=1),dict(q,exclusive=False),
                            dict(q,archive_sha256="0"*64),dict(q,command="wrong")]:
                with self.subTest(run=p.name),self.assertRaises(ValueError):
                    c.validate(p.name,source,changed,log,data,files)
            for src,trace,record in [(source[:-1],log,data),(source,log[:-1],data),(source,log,data+b" ")]:
                with self.assertRaises(ValueError):
                    c.validate(p.name,src,q,trace,record,files)


if __name__=="__main__":
    unittest.main()
