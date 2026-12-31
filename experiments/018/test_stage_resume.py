"""Exercise the 018 boundary, archive, restore, resume, and tamper checks. GPU and network forbidden."""
from contextlib import contextmanager,nullcontext
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from prepare import HERE,ROOT,PREV,WORK,prepare
import stage_archive
import stage_index

def joined():
    jobs=[938,944,1531,1537,1363,1369,986,992,1579,1585,1411,1417,998,1004]
    with patch("prepare.freeze",lambda spec,code,owner,parents:(spec,code)):
        cfg,body=prepare("stage-tum","sg018-stage-test","example","NvidiaL4X1",["a/b/1","c/d/2"],
                         "sg018-tum-inputs-test","a"*64,jobs=jobs,work_s=34000)
    scope={"SPEC":cfg}
    exec(compile((PREV/"worker.py").read_text("utf8")+"\n"+body,"worker","exec"),scope)
    return scope

class Tests(unittest.TestCase):
    def test_short_resume_only_for_saved_work(self):
        prev="sg018-stage-tum-20261231-a2"
        info=json.loads((Path(__file__).parent/"records"/prev/"result.json").read_bytes())
        def trial(jobs):
            with patch("prepare.freeze",lambda spec,*a:spec):
                return prepare("stage-tum","sg018-stage-test","example","NvidiaL4X1",
                               ["a/b/1","c/d/2","e/f/1"],"sg018-tum-inputs-20261230-a1",
                               info["outputs"]["media_sha256"],jobs=jobs,continuation=[prev],
                               short_resume=True)
        cfg=trial([1363,944])
        self.assertEqual([cfg[k] for k in ("work_s","reserve_s","timeout_seconds")],[480,120,1200])
        self.assertEqual(set(cfg["continuations"]),{1363,944})
        for jobs in ([1363,1531],[944,1369],[944,944],[938]):
            with self.assertRaises(ValueError):trial(jobs)

    def test_registration(self):
        source=joined()
        jobs=source["staged_jobs"](ROOT)
        self.assertEqual([j["number"] for j in jobs],source["SPEC"]["jobs"])
        source["SPEC"]["jobs"].append(939)
        with self.assertRaises(ValueError):source["staged_jobs"](ROOT)

    def test_recover(self):
        self.exercise(False)

    def test_recover_inside_frame(self):
        self.exercise(True)

    def test_repeat_inside_frame(self):
        self.exercise(True,twice=True)

    def exercise(self,inside_frame,twice=False):
        import stage_lane as lane
        import stage_audit
        from test_stage_packets import Simulated,never
        w=lane.w
        scope=joined()
        jobs=scope["staged_jobs"](ROOT)
        for entry in jobs:
            ds,cid,part,model=entry["args"]
            clip,parts=w.capture(ds,cid)
            base=w.design(ds,clip,part,model,parts[part])
            self.assertEqual((base["source_order_sha256"],len(base["sources"]),w.run_name(*entry["args"])),
                             (entry["order"],entry["frames"],entry["name"]))
        WORK.mkdir(exist_ok=True,parents=True)
        for job in jobs[:2]:
            ds,cid,part,model=job["args"]
            clip,parts=w.capture(ds,cid)
            rows=parts[part][:2]
            base=w.design(ds,clip,part,model,rows)
            job=dict(job,order=base["source_order_sha256"],frames=len(rows))
            recipe=w.recipe
            lock=w.s.lock
            launches=[]
            config=dict(index="0",device="test",soft=time.monotonic()+600,hard=time.monotonic()+900)
            def isolated_lock(path):
                return nullcontext() if path.name=="scenegraph.gpu.lock" else lock(path)
            class Local(w.stage_v2.InventoryServer):
                def __init__(self,m,folder):
                    self.test=Simulated(m)
                    self.folder=folder/"servers"/f"{m}-{len(launches):012x}"
                    self.test.fake.folder=self.folder
                    self.folder.mkdir(parents=True)
                    (self.folder/"server.log").write_bytes(b"CUDA test offloaded 1/1 layers\n")
                    (self.folder/"ready.json").write_bytes(b'{"seconds": 0}\n')
                    (self.folder/"props.json").write_bytes(
                        b'{"total_slots":1,"default_generation_settings":{"n_ctx":8192}}\n')
                    (folder/"gpu.jsonl").touch()
                    launches.append(self)
                def running(self):return nullcontext(self)
                def call(self,*args):
                    if len(launches)==1:
                        if not inside_frame:config["soft"]=0
                        elif len((self.folder.parents[1]/"intake.jsonl").read_bytes().splitlines())==2:
                            config["hard"]=0
                    elif twice and len(launches)==2:
                        config["hard"]=0
                    return self.test.call(*args)
            @contextmanager
            def simulated():
                with recipe(),patch.object(w.s.v,"Server",Local):
                    yield
            runtime=w.runtime
            def inspect(path,row,audit,arc,previous=None):
                full=dict(row,audit=audit,archive=arc)
                summary,graphs,times=stage_archive.inspect(path/arc["name"],full,{})
                self.assertEqual(summary["servers"],len(launches))
                n=job["number"]
                stage_archive.put(path/f"archive-{n:04d}.json",stage_archive.packed(summary))
                stage_archive.put(path/f"graphs-{n:04d}.jsonl.gz",graphs,True)
                stage_archive.put(path/f"calls-{n:04d}.tsv.gz",times,True)
                context=stage_archive.context_evidence(path/arc["name"],times)
                stage_archive.put(path/f"context-{n:04d}.json",stage_archive.packed(context))
                return stage_index.recorded(path,n,full,[(previous,None)] if previous else [])
            with tempfile.TemporaryDirectory(dir=WORK) as temp,patch.object(w.s,"lock",isolated_lock),\
                 patch.object(w.s.base,"monitor",lambda *a:nullcontext()),patch.object(w,"recipe",simulated),\
                 patch.object(w.s.base,"check_model_files",never),patch.object(w.s.base,"Detector",never),\
                 patch.object(w,"capture",return_value=(clip,{part:rows})),\
                 patch.object(w,"runtime",lambda mock:runtime(True)),patch.object(sys,"argv",["test"]):
                wd=Path(temp).resolve()
                mount=wd/"input"
                mount.mkdir()
                with patch.object(w,"RUNS",wd/"first"):
                    row,folder=lane.calculate(config,job,mount)
                    self.assertEqual(row["status"]["finished_frames"],1)
                    with simulated():
                        cfg=w.open_config(folder,base)
                        verify=stage_audit.verify(folder,cfg,clip,rows,True)
                    self.assertEqual(verify["records"],2)
                    prior_attempts=(folder/"attempts.jsonl").read_bytes()
                    arc=lane.archive(folder,mount)
                    self.assertEqual(bool(row.get("time_reserve")),inside_frame)
                    initial=inspect(mount,row,verify,arc)
                    self.assertTrue(initial)
                spec=scope["SPEC"]
                rec=dict(number=job["number"],all_complete=False,archive=arc,records=2,frames_replayed=1)
                previous=dict(run_id="early",success=True,base=spec["base"],
                              outputs=dict(media_sha256=spec["media_sha256"],staged=[rec]))
                raw=json.dumps(previous).encode()
                (mount/"result.json").write_bytes(raw)
                spec.update(resume={"early":hashlib.sha256(raw).hexdigest()},continuations=[job["number"]])
                newest=mount
                if twice:
                    middle=wd/"middle"
                    newest=wd/"second"
                    newest.mkdir()
                    with patch.object(w,"RUNS",middle/"experiments/016/frame_stage/runs"):
                        scope["resume_jobs"](middle,[job],mount)
                        config.update(soft=time.monotonic()+600,hard=time.monotonic()+900)
                        row,folder=lane.calculate(config,job,newest)
                        self.assertEqual(row["status"]["finished_frames"],1)
                        self.assertEqual(row["continued_calls"],1)
                        with simulated():
                            cfg=w.open_config(folder,base)
                            audit=stage_audit.verify(folder,cfg,clip,rows,True)
                        self.assertEqual(audit["records"],2)
                        next_arc=lane.archive(folder,newest)
                        extra=inspect(newest,row,audit,next_arc,mount)
                        self.assertEqual(len(extra),1)
                        with self.assertRaisesRegex(ValueError,"within-frame"):
                            inspect(newest,dict(row,continued_calls=2),audit,next_arc,mount)
                        initial.extend(extra)
                        prior_attempts=(folder/"attempts.jsonl").read_bytes()
                        rec["archive"]=next_arc
                        previous["run_id"]="middle"
                        raw=json.dumps(previous).encode()
                        (newest/"result.json").write_bytes(raw)
                        spec.update(resume={"middle":hashlib.sha256(raw).hexdigest()})
                        job.pop("continued_from")
                        job.pop("previous_frames")
                with patch.object(w,"RUNS",wd/"experiments/016/frame_stage/runs"):
                    scope["resume_jobs"](wd,[job],newest)
                    self.assertEqual(job["previous_frames"],1)
                    config["soft"]=time.monotonic()+600
                    config["hard"]=time.monotonic()+900
                    row,folder=lane.calculate(config,job,wd)
                    self.assertEqual(row["status"]["finished_frames"],2)
                    self.assertEqual(len(launches),3 if twice else 2)
                    self.assertTrue((folder/"attempts.jsonl").read_bytes().startswith(prior_attempts))
                    with simulated():
                        cfg=w.open_config(folder,base)
                        verified=stage_audit.verify(folder,cfg,clip,rows)
                        self.assertTrue(verified["all_complete"])
                        self.assertEqual(verified["records"],4)
                    later=inspect(wd,row,verified,lane.archive(folder,wd),newest)
                    self.assertTrue(later)
                    self.assertTrue({x["attempt"] for x in later}.isdisjoint(x["attempt"] for x in initial))
                with (newest/arc["name"]).open("ab") as f:f.write(b"!")
                with self.assertRaisesRegex(ValueError,"changed partial run"):
                    scope["resume_jobs"](wd/"tampered",[job],newest)

if __name__=="__main__":
    os.chdir(ROOT)
    os.environ["CUDA_VISIBLE_DEVICES"]=""
    unittest.main()
