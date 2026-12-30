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

def joined():
    jobs=[938,944,1531,1537,1363,1369,986,992,1579,1585,1411,1417,998,1004]
    with patch("prepare.freeze",lambda spec,code,owner,parents:(spec,code)):
        cfg,body=prepare("stage-tum","sg018-stage-test","example","NvidiaL4X1",["a/b/1","c/d/2"],
                         "sg018-tum-inputs-test","a"*64,jobs=jobs,work_s=34000)
    scope={"SPEC":cfg}
    exec(compile((PREV/"worker.py").read_text("utf8")+"\n"+body,"worker","exec"),scope)
    return scope

class Tests(unittest.TestCase):
    def test_registration(self):
        source=joined()
        jobs=source["staged_jobs"](ROOT)
        self.assertEqual([j["number"] for j in jobs],source["SPEC"]["jobs"])
        source["SPEC"]["jobs"].append(939)
        with self.assertRaises(ValueError):source["staged_jobs"](ROOT)

    def test_recover(self):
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
                    self.folder=folder/"servers"/str(len(launches))
                    self.folder.mkdir(parents=True)
                    (self.folder/"server.log").write_bytes(b"CUDA test offloaded 1/1 layers\n")
                    (self.folder/"ready.json").write_bytes(b'{"seconds": 0}\n')
                    launches.append(self)
                def running(self):return nullcontext(self)
                def call(self,*args):
                    if len(launches)==1:config["soft"]=0
                    return self.test.call(*args)
            @contextmanager
            def simulated():
                with recipe(),patch.object(w.s.v,"Server",Local):
                    yield
            runtime=w.runtime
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
                spec=scope["SPEC"]
                rec=dict(number=job["number"],all_complete=False,archive=arc,records=2,frames_replayed=1)
                previous=dict(run_id="early",success=True,base=spec["base"],
                              outputs=dict(media_sha256=spec["media_sha256"],staged=[rec]))
                raw=json.dumps(previous).encode()
                (mount/"result.json").write_bytes(raw)
                spec.update(resume={"early":hashlib.sha256(raw).hexdigest()},continuations=[job["number"]])
                with patch.object(w,"RUNS",wd/"experiments/016/frame_stage/runs"):
                    scope["resume_jobs"](wd,[job],mount)
                    self.assertEqual(job["previous_frames"],1)
                    config["soft"]=time.monotonic()+600
                    row,folder=lane.calculate(config,job,wd)
                    self.assertEqual(row["status"]["finished_frames"],2)
                    self.assertEqual(len(launches),2)
                    self.assertTrue((folder/"attempts.jsonl").read_bytes().startswith(prior_attempts))
                    with simulated():
                        cfg=w.open_config(folder,base)
                        verified=stage_audit.verify(folder,cfg,clip,rows)
                        self.assertTrue(verified["all_complete"])
                        self.assertEqual(verified["records"],4)
                with (mount/arc["name"]).open("ab") as f:f.write(b"!")
                with self.assertRaisesRegex(ValueError,"changed partial run"):
                    scope["resume_jobs"](wd/"tampered",[job],mount)

if __name__=="__main__":
    os.chdir(ROOT)
    os.environ["CUDA_VISIBLE_DEVICES"]=""
    unittest.main()
