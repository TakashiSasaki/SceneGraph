"""Check CPU plan, source constraints and the 80-question comparison without model inference."""
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import prepare
import rank_check as rc
import pc_archive as pc
from preflight_ego import worker

class Check(unittest.TestCase):
    def test_plan(self):
        scope=worker()
        q=pc.script_jobs()
        self.assertEqual(scope["JOBS"],[q[n]["command"] for n in range(478,482)])
        for n in range(478,482):
            self.assertEqual(pc.file_sha(prepare.ROOT/q[n]["script"]),q[n]["script_sha256"])
        compile(scope["REPLAY_EGO"],"replay","exec")
        self.assertIn("ego",scope["REPLAY_EGO"])
        self.assertIn("/experiments/016/frame_inputs/",scope["PATTERNS"])

    def test_refuse_invalid_sources(self):
        args=dict(stage="rank-ego",run_id="sg018-rank-ego-test",owner="test",shape="None",
                  parent=["sample/inputs/1"],media_run="sg018-ego-inputs-test",media_sha256="0"*64)
        for bad in (dict(shape="NvidiaTeslaT4"),dict(parent=[]),dict(media_run="sg018-tum-inputs-test"),
                    dict(media_sha256="0"*63)):
            with self.assertRaisesRegex(ValueError,"verified EgoViz"):prepare.prepare(**dict(args,**bad))
        with TemporaryDirectory() as d,patch.object(prepare,"HERE",Path(d)):
            folder=Path(d)/"records/pc-477/closed"
            folder.mkdir(parents=True)
            with self.assertRaises(FileNotFoundError):prepare.prepare(**args)
            (folder/"receipt.json").write_bytes(rc.packed(dict(exit=0,run="ego-k2-v1",frames=914)))
            with self.assertRaisesRegex(ValueError,"incomplete"):prepare.prepare(**args)

    def test_tables(self):
        scope=rc.inspector()
        q=scope["questions"]()
        self.assertEqual(sorted(Counter(r["segment"] for r in q.values()).values()),[10]*8)
        self.assertTrue(all("ego-all" in p for p in scope["ROOTS"].values()))
        index=[dict(condition=c,query_id=k,sample=s,level="I"+str(i),mode="native" if i==4 else "find",
                    item=None,depth=0,state="unknown",native_state="unknown",issues=[])
               for s in scope["SAMPLES"] for c in sorted(scope["INDEX"]) for k in q
               for i in ([0] if c.startswith("R0") else [1,2,3,4])]
        tops={m:dict(event=None,tied=0,has_parent=False) for m in scope["METHODS"]}
        ranks=[dict(condition=str(c),query_id=k,level=l,top=tops,regions=0,literal_matches=0)
               for c in range(16) for k in q for l in ("I2","I4")]
        summary=scope["summarize"](index,ranks)
        files=rc.products(scope,index,ranks,summary)
        self.assertEqual(len(files["indexes.tsv"].splitlines()),201)
        self.assertEqual(len(files["methods.tsv"].splitlines()),129)
        with self.assertRaisesRegex(ValueError,"duplicate or missing"):
            rc.products(scope,index,ranks[:-1]+ranks[:1],summary)
        with self.assertRaisesRegex(ValueError,"duplicate or missing"):
            rc.products(scope,index[:-1],ranks,summary)
        with self.assertRaisesRegex(ValueError,"wrong summary"):
            rc.products(scope,index,ranks,dict(summary,ranking={}))

    def test_receipt(self):
        q=pc.script_jobs()
        clock="2026-12-30T10:00:00+00:00"
        with TemporaryDirectory() as d,patch.object(rc,"FULL",Path(d)):
            rid="sg018-rank-ego-test"
            path=Path(d)/rid
            path.mkdir()
            closed=dict(config=pc.CFG,detector_zip="a"*64,files=100,prior_files=21045,
                        prior_index_sha256="1"*64,prediction_sha256="2"*64,archive={"sha256":"3"*64})
            blob=rc.packed(closed)
            (rc.FULL/"receipt.json").write_bytes(blob)
            spec=dict(run_id=rid,dataset="ego",stage="rank-ego",machine_shape="None",
                      receipt_sha256=rc.sha(blob),closed=closed,media_sha256="4"*64)
            submission=dict(spec=spec,saved=dict(enable_gpu=False),input_count=1)
            (path/"submission.json").write_bytes(rc.packed(submission))
            restored={k:closed[k] for k in ("config","detector_zip","files","prior_files","prediction_sha256")}
            out=dict(restoration=dict(restored,delta_sha256="3"*64),frames=915,decode_log="REPLAY 915",
                     media_sha256="4"*64,encoder_files=15,index=dict(images=915,partitions=448,rows=16000),
                     rank=dict(rows=2560,attempts=5,tasks=5),files={k+".zip":{} for k in ["index","rank","evidence"]},
                     phases=[dict(number=n,command=q[n]["command"],started=clock,finished=clock,exit=0,seconds=0.05)
                             for n in range(478,482)])
            def check():
                raw=rc.packed(dict(run_id=rid,success=True,device="cpu",outputs=out))
                (path/"result.json").write_bytes(raw)
                (path/"outcome.json").write_bytes(rc.packed(dict(scheduler="COMPLETE",sha256=rc.sha(raw))))
                return rc.check_run(path,q)
            self.assertEqual(check(),out)
            out["phases"][3]["exit"]=1
            with self.assertRaisesRegex(ValueError,"bad job receipt"):check()
            out["phases"][3]["exit"]=0
            out["restoration"]["delta_sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"wrong source"):check()

if __name__=="__main__":unittest.main()
