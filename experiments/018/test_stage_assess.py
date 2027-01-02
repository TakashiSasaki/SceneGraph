"""CPU smoke test of the isolated search path. Fixture answers never enter public results."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import stage_assess as a
from verify import queue

class Check(unittest.TestCase):
    def test_checked_disk_margin(self):
        self.assertEqual(a.DEFAULT_RESERVE_MIB,5120)
        payload=[1000,2000,0]
        expected=sum(payload)+3*4096+256*2**20
        with patch("stage_archive.shutil.disk_usage") as usage:
            usage.return_value.free=expected
            a.check_space(a.ROOT,iter(payload),256)
            usage.return_value.free=expected-1
            with self.assertRaisesRegex(ValueError,"disk reserve"):
                a.check_space(a.ROOT,payload,256)
            for invalid in [-1,False,0.5]:
                with self.assertRaisesRegex(ValueError,"disk reserve"):
                    a.check_space(a.ROOT,payload,invalid)
                with self.assertRaisesRegex(ValueError,"invalid size"):
                    a.check_space(a.ROOT,[invalid],0)

    def test_all_commands(self):
        q=queue()
        nums=[n for n in q if n>=926 and q[n]["command"].startswith("016/frame_stage/run_stage.py run ")]
        groups=[list(a.plan(q,n)) for n in nums]
        self.assertEqual(len(groups),112)
        self.assertEqual(len({x for g in groups for x,_,_ in g}),448)

    def test_replay(self):
        env=dict(os.environ)
        import stage_lane as lane
        from test_stage_packets import Simulated,never,portion
        w=lane.w
        q=queue()
        n=938
        job=a.selected(q,"tum",n)
        ds,cid,part,model=job["args"]
        clip,groups=w.capture(ds,cid)
        rows=groups[part]
        base=w.design(ds,clip,part,model,rows,True)
        a.WORK.mkdir(exist_ok=True,parents=True)
        with tempfile.TemporaryDirectory(dir=a.WORK) as tmp,w.recipe(),\
             patch.object(w.s.base,"monitor",never),patch.object(w.s.base,"Detector",never),\
             patch.object(w.s.base,"check_model_files",never),\
             patch.object(w.stage_v2.InventoryServer,"running",never):
            wd=Path(tmp).resolve()
            a.checkout(wd,env)
            folder=wd/"mock"/job["name"]
            folder.mkdir(parents=True)
            # The original assessor requires an explicit identity even for mock predictions.
            assets=w.runtime(True)
            assets["weights"]={"simulated":w.sha(w.HERE/"test_stage_packets.py")}
            cfg=w.register(folder,base,assets)
            with redirect_stdout(io.StringIO()):
                result=portion(folder,cfg,clip,rows,Simulated(model,variant="empty"))
            self.assertEqual(result["exported_records"],2*len(rows))
            arc=lane.archive(folder,wd)
            with patch("stage_archive.shutil.disk_usage") as usage:
                usage.return_value.free=256*2**20
                with self.assertRaisesRegex(ValueError,"disk reserve"):
                    a.materialize(wd,wd/arc["name"],reserve_mib=256)
                self.assertFalse((wd/a.EXP/"frame_stage/runs"/job["name"]).exists())
            a.materialize(wd,wd/arc["name"],reserve_mib=256)
            reports=a.calculate(q,n,wd)
            self.assertEqual([r["number"] for r in reports],[940,941,942,943])

if __name__=="__main__":
    os.chdir(a.ROOT)
    os.environ["CUDA_VISIBLE_DEVICES"]=""
    unittest.main()
