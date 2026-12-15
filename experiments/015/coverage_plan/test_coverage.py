"""CPU-only fixtures. Any disposable run lives under this plan directory."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import audit
import ledger
from sg_log import Journal,digest,write


class Plan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows,cls.scopes=audit.validate_plan()
        cls.rows={r["key"]:r for r in rows}

    def test_catalog_and_scopes(self):
        self.assertEqual({r["catalog_id"] for r in self.rows.values()}-{""},
                         {c["condition_id"] for c in ledger.catalog()})
        self.assertEqual(len(ledger.SOLO),14)
        for key,count in (("smoke",1),("dev8",8),("dev40",40),("test",60)):
            core=[r for r in self.rows.values() if r["phase"]==key and r["family"]=="core"]
            self.assertEqual(len(core),36)
            self.assertEqual(sum(int(r["expected_images"]) for r in core),36*count)
        self.assertTrue(set(self.scopes["dev8"])<=set(self.scopes["dev40"]))
        self.assertTrue(set(self.scopes["dev40"]).isdisjoint(self.scopes["test"]))

    def test_comparators_and_independent_scopes(self):
        for k,r in self.rows.items():
            for ref in filter(None,r["controls"].split("|")):
                ctrl=self.rows[r["phase"]+"/"+ref]
                self.assertLessEqual(set(self.scopes[r["population"]]),set(self.scopes[ctrl["population"]]),k)
        for family,number in (("V00",3),("V01",3),("V02",3),("V03",3),("BUD1",16),("BUD2",6)):
            selected=[r for r in self.rows.values() if r["phase"]=="test" and r["family"]==family]
            self.assertEqual(len(selected),number)
            self.assertEqual({int(r["expected_images"]) for r in selected},{20 if family=="V03" else 60})
        self.assertEqual(self.rows["dev40/T02-Q-QGD"]["population"],"dev8")
        self.assertEqual(self.rows["test/T02-Q-QGD"]["kind"],"candidate")
        self.assertEqual(self.rows["test/T02-Q-QGD"]["population"],"sample20")
        self.assertEqual(len([k for k in self.rows if k.startswith("dev40/X12-")]),32)

    def test_views_are_not_additional_forwards(self):
        for k in ("dev40/T01-Q-P","dev40/H02-Q-P@G"):
            self.assertEqual(self.rows[k]["task"],self.rows["dev40/A-OQD-PG"]["task"])
            self.assertEqual(self.rows[k]["kind"],"view")
        for k in ("D03-D-030","D04-D-050","D06-D-top12","D07-D-full"):
            self.assertEqual(self.rows["dev8/"+k]["task"],"D00/{id}")
        self.assertEqual(self.rows["dev40/D02-D-text25"]["field"],"D01-forward")
        self.assertEqual(self.rows["dev40/X07-Q-reverse-options:binary8"]["field"],"binary8")
        self.assertEqual(self.rows["dev40/T03-Q-noD:P-agree"]["field"],"pairs.intersection")
        self.assertEqual(self.rows["dev40/H11-Q-S1-recheck:own"]["field"],"own_recheck")
        self.assertEqual(self.rows["dev40/BUD1-Q-OM:F"]["field"],"full")
        self.assertEqual(sum(int(r["expected_images"]) for r in self.rows.values()
                             if r["phase"]=="blank" and r["kind"]=="task"),45)

    def test_negative_roster(self):
        totals=Counter()
        for r in self.rows.values():
            if r["kind"]=="judgment":
                status=audit.negative(r,self.scopes[r["population"]])
                self.assertEqual(status["recorded"],status["signed"]+status["review_pending"])
                totals[r["phase"]]+=status["recorded"]
        self.assertEqual(totals,{"dev40":130,"test":283})

    def test_no_path_escape(self):
        with self.assertRaises(ValueError):
            audit.run_dir("dev8","../../tmp")
        with self.assertRaises(ValueError):
            audit.export("../runs",{},[],[])


class CheckRun(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=ledger.HERE)
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.journal=self.new(self.root)

    @staticmethod
    def new(root,cfg=None):
        cfg=cfg or {"phase":"fake","sources":[]}
        write(root/"manifest.json",dict(run_id=root.name,config=cfg,config_sha256=digest(cfg)))
        return Journal(root,digest(cfg))

    @staticmethod
    def raw(folder):
        bits=b"mock-vlm"
        write(folder/"response.bin",bits)
        return dict(response_sha256=digest(bits),nodes=[])

    def source(self,m="Q"):
        t=m+"/joint/x"
        self.journal.plan(t,m+"-joint","joint","x")
        self.journal.execute(t,dict(model=m),self.raw)
        return t

    def test_torn_tail_unmodified_and_cache_once(self):
        self.source()
        self.journal.plan("other","other","joint","x")
        self.journal.execute("other",dict(model="Q"),lambda folder:self.fail("cache expected"))
        p=self.root/"tasks.jsonl"
        with p.open("ab") as f:
            f.write(b'{"open":')
        snapshot=p.read_bytes()
        tr=audit.Trial(self.root)
        self.assertEqual(tr.report["states"],dict(finished=1,reused=1))
        self.assertEqual(tr.report["files"]["response.bin"],1)
        self.assertEqual(p.read_bytes(),snapshot)

    def test_lost_raw_response(self):
        self.source()
        next(self.root.glob("raw/*/*/response.bin")).write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError,"Changed source"):
            audit.Trial(self.root)

    def test_missing_archive(self):
        self.journal.plan("D00/x/0","D00","dino_query","x")
        self.journal.execute("D00/x/0",dict(image_sha256="mock"),
                             lambda p:dict(raw_sha256="none",image_sha256="mock"))
        with self.assertRaisesRegex(ValueError,"DINO raw missing"):
            audit.Trial(self.root)

    def test_no_cached_variance(self):
        key="solo/Q/x/X12/S1-fixed1/0"
        self.journal.plan(key,"X12-Q-S1-fixed1","joint","x")
        self.journal.execute(key,dict(model="Q"),self.raw)
        with self.assertRaisesRegex(ValueError,"Cached repeated"):
            audit.Trial(self.root)

    def test_foreign_candidate_transitive(self):
        parent=self.source("G")
        self.journal.plan("proxy","local","selection","x",parents=[parent])
        self.journal.execute("proxy",{},lambda path:dict(nodes=[]))
        self.journal.plan("graph/C-JQ/x","C-JQ","graph","x")
        req=dict(dependencies=[dict(task_id="proxy",
                  response_artifact_id=self.journal.tasks["proxy"]["response_artifact_id"])])
        self.journal.execute("graph/C-JQ/x",req,lambda path:dict(nodes=[],edges=[]))
        with self.assertRaisesRegex(ValueError,"Other model"):
            audit.Trial(self.root)

    def test_status_and_failed_attempt_history(self):
        parent=self.source()
        self.journal.plan("future/x","future","test","x")
        for code,output in [("clean",dict(edges=[])),("missing",dict(failed=["upstream"])),
                            ("broken",dict(_outcome="truncated")),("tile",dict(tiles=dict(status="invalid")))]:
            key=code+"/x"
            self.journal.plan(key,code,"graph","x",parents=[parent])
            self.journal.execute(key,{"code":code},lambda p:output)
        self.journal.plan("unavailable/x","unavailable","graph","x")
        self.journal.skip("unavailable/x","parent failed")
        self.journal.plan("retry","test","test","x")
        tries=[]
        def recover(folder):
            if not tries:
                tries.append(1)
                raise TimeoutError("mock")
            return {}
        self.journal.execute("retry",{"code":"retry"},recover)
        tr=audit.Trial(self.root)
        self.assertEqual(tr.report["retries"],1)
        for code,status in [("future","planned"),("other","not_planned"),("clean","empty"),
                            ("missing","partial"),("broken","failure"),("tile","partial"),
                            ("unavailable","upstream_failed")]:
            row=dict(task=code+"/{id}",family=code,field="tiles" if code=="tile" else "")
            self.assertEqual(tr.state(row,"x"),status)

    def test_directional_query_missing(self):
        tr=audit.Trial(self.root)
        tr.tasks["V03/x"]=dict(state="finished",outcome="ok",unit_id="x",parent_task_ids=[])
        tr.values["V03/x"]=dict(pairs=[["n1","n2"]])
        with self.assertRaisesRegex(ValueError,"pair count mismatch"):
            tr.state(dict(task="V03/{id}",family="V03",field="noun"),"x")

    def test_timing_selection_excludes_failed_and_other_budget(self):
        from sg_log import sha
        base=self.root/"timer"
        src=list(ledger.stream_rows(ledger.EXP/"dataset/dev8.jsonl"))
        src=[dict(r,path=(ledger.EXP/"dataset"/r["path"]).resolve().relative_to(ledger.ROOT).as_posix())
             for r in src]
        ids=[r["id"] for r in src]
        conds=[dict(condition_id=code) for code in ledger.PRIMARY]
        cfg=dict(phase="dev8",conditions=conds,sources=src)
        self.new(base,cfg)
        all_rows=[]
        for c,time in zip(conds,[10,12,12.1,10,11,13],strict=True):
            k=c["condition_id"]
            folder=base/"conditions"/(digest(base.name)[:12]+"-"+k)
            self.new(folder,dict(campaign=base.name,campaign_sha256=digest(cfg),condition=c,sources=src))
            row=dict(condition_id=k,model=k[-1],seconds=time,ids=ids,isolated=True,run_id=folder.name,
                     includes_startup=True,includes_shutdown=True,includes_save=True,uses_cache=False,
                     valid_for_comparison=time!=11)
            write(folder/"measurement.json",row)
            all_rows.append(row)
        outputs={"all_times.json":all_rows,"timings.json":[r for r in all_rows if r["valid_for_comparison"]],
                 "comparison.json":{"Q":dict(seconds={"A-OQ-PQ":10,"A-D-PQ":12,"A-OQD-PQ":12.1},
                                             within_20pct=["A-D-PQ"]),
                                    "G":dict(seconds={"A-OG-PG":10,"A-OGD-PG":13},within_20pct=[])}}
        for name,value in outputs.items():
            write(base/name,value)
        write(base/"summary.json",dict(finished=True,config_sha256=digest(cfg),
                                       sha256={n:sha(base/n) for n in outputs}))
        self.assertEqual(audit.audit_timing(base,"time8",ids,None)[2],["A-OQ-PQ","A-D-PQ"])
        write(base/"comparison.json",{})
        with self.assertRaisesRegex(ValueError,"Changed timing"):
            audit.audit_timing(base,"time8",ids,None)


class LegacyRun(unittest.TestCase):
    def test_replay_without_model(self):
        import legacy as d
        import numpy as np
        from sg_log import sha,read,Journal
        cfg=d.plan()
        prior=read(d.LEGACY)["runs"]
        class Mirror:
            def predict(self,raw,query,path):
                # Emulate old proposals only to exercise serialization and replay.
                previous=prior[d.PROMPTS.index(query)]["native"]
                rows=[dict(index=i,score=p,xyxy=b,decoded={"0.25":s})
                      for i,(p,b,s) in enumerate(zip(previous["scores"],previous["boxes"],
                                                   previous["text_labels"],strict=True))]
                scores=np.array(previous["scores"])
                logits=np.log(scores/(1-scores))[:,None]
                corners=np.array(previous["boxes"])/[1024,683,1024,683]
                boxes=np.hstack(((corners[:,:2]+corners[:,2:])/2,corners[:,2:]-corners[:,:2]))
                np.savez_compressed(path,query=query,logits=logits,pred_boxes=boxes,
                                    image_sha256=d.IMAGE_HASH,image_size_wh=[1024,683],
                                    input_ids=[1],offset_mapping=[[0,0]])
                return dict(raw_sha256=sha(path),image_sha256=digest(raw),query=query,width=1024,
                            height=683,input_ids=[1],offset_mapping=[[0,0]],rows=rows,min_box_threshold=.20)
        with tempfile.TemporaryDirectory(dir=ledger.HERE) as temp:
            root=Path(temp)
            j=CheckRun.new(root,cfg)
            d.schedule(j,cfg)
            self.assertEqual([x["state"] for x in j.tasks.values()],["planned"]*4)
            d.infer(j,cfg,Mirror())
            view=d.evaluate(root)
            self.assertEqual(view["attempts"],4)
            self.assertEqual(view["first"],view["selected"])
            self.assertTrue(all(row["matches_reference"] for row in view["first"]))
            self.assertIn("horse",view["first"][3]["dog_best"]["label"])
            self.assertGreater(view["first"][3]["dog_best"]["dog_iou"],.97)
            d.infer(Journal(root,digest(cfg)),cfg,None)
            self.assertEqual(d.evaluate(root),view)
            import contextlib
            from unittest.mock import patch
            mock=Mirror()
            mock.environment={"device":"test"}
            target=root/"isolated"
            with patch.object(d.detector,"Detector",return_value=mock),patch(
                    "run_core.monitor",return_value=contextlib.nullcontext()):
                report=d.run(target,cfg,False)
                self.assertEqual(read(target/"report.json"),report)
                self.assertEqual(d.evaluate(target),report)
                with self.assertRaises(FileExistsError):
                    d.run(target,cfg,False)
                with self.assertRaisesRegex(ValueError,"Resume only"):
                    d.run(target,cfg,True)


if __name__=="__main__":
    unittest.main()
