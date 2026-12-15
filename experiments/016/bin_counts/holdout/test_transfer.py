"""CPU tests. The fixture bypasses model loading, monitoring and the shared lock."""
from contextlib import nullcontext,redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import io
import os
import subprocess
import sys
import unittest

import cohort as c
import transfer as t
import transfer_score as s
from test_bin import CPUStub


class TransferTest(unittest.TestCase):
    def test_clean_import_and_equal_settings(self):
        check = """
import os,sys
before = os.environ.get('CUDA_VISIBLE_DEVICES')
import transfer
cfg = transfer.planning()
assert os.environ.get('CUDA_VISIBLE_DEVICES') == before == 'mock'
assert not {'archive','bin_eval','freeze','torch','transfer_score'} & set(sys.modules)
"""
        subprocess.run([sys.executable,"-B","-X","utf8","-c",check],cwd=c.HERE,
                       env=dict(os.environ,CUDA_VISIBLE_DEVICES="mock"),check=True)
        previous,current = c.read(c.HERE/"plan.json"),t.planning()
        for key in previous:
            if key not in ("code","run"):
                self.assertEqual(previous[key],current[key])
        self.assertEqual({Path(k).name for k,v in current["code"].items() if previous["code"][k]!=v},
                         {"cohort.py","transfer.py"})
        # Scoring has imported CPU-only archive. Even a later start in this process must refuse a GPU run.
        with patch.object(t.probe,"lock",side_effect=AssertionError("unexpected GPU lock")):
            self.assertRaises(ValueError,t.launch,current)

    def test_order(self):
        train = list(range(100))
        members = c.Counter(c.member(i,v,m) for i in train for v in c.wisdom.VIEWS for m in (True,False))
        excluded = train[8:20]
        ranked = c.rank(train,excluded,members)
        self.assertEqual(ranked,c.rank(train[::-1],excluded[::-1],members))
        self.assertEqual(len({x["scene"] for x in ranked if x["selected"]}),20)
        self.assertFalse(set(excluded)&{x["scene"] for x in ranked})
        members.pop(c.member(0,"low-res",True))
        self.assertRaises(ValueError,c.rank,train,excluded,members)

    def test_plan(self):
        observed = t.planning()
        self.assertEqual(observed["queries_total"],200)
        row = observed["sources"][0]
        for fake in (dict(row,quantity=1),dict(row,id="a"),dict(row,t_ms=1),dict(row,sha256="x")):
            self.assertRaises(ValueError,t.validate,fake)
        self.assertEqual(c.sha(c.COHORT),s.COHORT_HASH)
        self.assertEqual(c.sha(c.MAP),s.MAP_HASH)
        self.assertEqual(c.digest(observed),s.PLAN_HASH)

    def test_no_lookup_resume(self):
        active = [False]
        def guard(event,args):
            if active[0] and event=="open" and isinstance(args[0],(str,Path)):
                path = Path(args[0]).absolute()
                if path in (c.COHORT,c.MAP,c.wisdom.ARCHIVE) or c.MEDIA/"reference" in path.parents:
                    raise AssertionError("reference read")
        sys.addaudithook(guard)
        active[0] = True
        try:
            actual = t.planning()
            cfg = dict(actual,sources=actual["sources"][:2],queries_total=10,fixture=True)
            with TemporaryDirectory(dir=c.HERE/".local") as tmp:
                dest = Path(tmp)/t.NAME
                CPUStub.calls = 0
                with patch.object(t,"DEST",dest),patch.object(t,"planning",return_value=cfg),\
                     patch.object(t.probe,"lock",return_value=nullcontext()),\
                     patch.object(t.probe.r,"Detector",CPUStub),patch.object(t.probe.r,"monitor",lambda *_:nullcontext()),\
                     patch.object(t.probe.r,"check_model_files",return_value={}),\
                     patch.object(t,"ASSETS",c.digest({})),redirect_stdout(io.StringIO()),\
                     patch.dict(sys.modules,{}),patch.dict(os.environ,CUDA_VISIBLE_DEVICES="mock"):
                    sys.modules.pop("archive",None)
                    t.launch(cfg)
                    t.launch(cfg)
                self.assertEqual(CPUStub.calls,10)
                raw,_ = s.be.before(dest,cfg)
                self.assertEqual([r["count"] for r in raw],[0,1,0]*2)
                self.assertRaises(ValueError,s.apply_rules,raw[:-1],cfg)
                self.assertRaises(ValueError,s.apply_rules,[dict(raw[0],outcome="failed")]+raw[1:],cfg)
                with patch.object(t,"DEST",dest),patch.object(t,"planning",return_value=cfg),\
                     patch.object(t,"ASSETS",c.digest({})),patch.object(s,"PLAN_HASH",c.digest(cfg)),\
                     patch.object(s,"DECISIONS",Path(tmp)/"decisions"),\
                     patch.object(s,"references",side_effect=AssertionError("opened before lock")):
                    self.assertRaises(ValueError,s.main,"score",True)
                    _,_,choices,_ = s.lock_decisions(True)
                    self.assertEqual(choices,s.lock_decisions(False)[2])
                    self.assertEqual(len(choices),54)
                    (s.DECISIONS/"decisions.jsonl").write_bytes(b"altered")
                    self.assertRaises(ValueError,s.main,"score",True)
                objects = [dict(id="i",bbox=[0.,0.,.5,.5])]
                docs = {r["id"]:dict(r,scene=1,view=v,selection="id_hash",objects=objects,quantity=1,mask="mock")
                        for r,v in zip(cfg["sources"],c.wisdom.VIEWS)}
                result = s.assemble(raw,choices,docs)
                self.assertEqual(len(result["layouts.tsv"].splitlines()),28)
                self.assertNotIn(b"ARMBench",result["compare.html"])
                self.assertEqual(result["compare.html"].count(b"<img"),4)
                docs[cfg["sources"][0]["id"]]["view"] = c.wisdom.VIEWS[1]
                self.assertRaises(ValueError,s.assemble,raw,choices,docs)
        finally:
            active[0] = False


if __name__=="__main__":
    unittest.main()
