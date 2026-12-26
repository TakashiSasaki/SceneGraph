"""Invariants for the registered K2 detector, retrieval contrasts and isolated repeat process."""
from contextlib import nullcontext, redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import k2_records as kd
import k2_pairs as kp
import k2_lookup as lookup
import k2_media as media
import k2_view as view
import repeat_k2 as repeat
from restore import destination, ROOT
from evidence_layout import RGB_CLIPS,K2_STAGE


class FrozenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scope="tum"
        cls.pred=list(kd.rows(kd.DEST/cls.scope/"predictions.jsonl.gz"))
        cls.meta,cls.frames,cls.decisions,cls.evidence=kp.load(cls.scope)

    def test_grid(self):
        self.assertEqual(len(kd.audit(self.scope,kd.DEST/self.scope)),5925)
        self.assertEqual(len(kd.check_items(self.scope,self.pred)),4740)
        self.assertEqual(len(self.decisions),3840)
        self.assertEqual(len(list(kp.audit_pairs(self.scope,self.meta,self.decisions))),5760)
        self.assertEqual(len(kd.ALL),4)
        self.assertEqual(kd.STANDARD,("R2-D","R2-geo"))

    def test_old_single_is_a_control(self):
        from k2_aligned import tables
        checkset=tables("tum")
        with redirect_stdout(io.StringIO()):
            kd.write_or_verify(kd.DEST/"tum",checkset,False)
        _,_,all_rows,_=kp.load("tum",include_pilot=True)
        self.assertEqual(len(all_rows),3840+480)
        self.assertNotIn(("R2-low","one","I4","freiburg1_desk-q01"),all_rows)
        keys=[k for k in self.meta]
        newly=sum(1 for (q,) in keys if all_rows["R2-D","K2","I4",q]["returned"] and
                  not all_rows["R2-D","one","I4",q]["returned"])
        self.assertEqual(newly,28)

    def test_timing_is_nested(self):
        import k2_timing as timing
        root=kd.DEST/self.scope
        clock=kd.read(root/"telemetry.json")
        seal=kd.read(root/"boundary.json")
        ledger=kd.audit(self.scope,root)
        output=timing.summarize(self.scope,clock,seal,ledger)
        self.assertLess(output["load_s"],output["first_call_s"])
        self.assertAlmostEqual(output["before_s"]+output["after_s"]+output["stage_s"],output["job_s"])
        self.assertEqual(output["gpu_zero"],18)
        with self.assertRaises(ValueError):
            timing.summarize(self.scope,dict(clock,load_seconds=output["stage_s"]),seal,ledger)
        with self.assertRaises(ValueError):
            timing.summarize(self.scope,clock,seal,ledger[1:])

    def test_no_duplicate_or_missing(self):
        with self.assertRaises(ValueError):
            kd.check_items(self.scope,self.pred[:-1])
        with self.assertRaises(ValueError):
            kd.check_items(self.scope,self.pred+[self.pred[0]])

    def test_registered_terminal_counts(self):
        def aggregate(ds):
            main=kp.read(kd.DEST/ds,"sampling.tsv")
            pairs=kp.read(kd.DEST/ds,"sampling-pairs.tsv")
            pilot=kp.read(kd.DEST/ds,"history-summary.tsv")
            old,=[r for r in pilot if r["condition"]=="R2-D"and r["level"]=="I4"and r["prior"]==ds]
            terms={r["sample"]:r for r in main if r["level"]=="I4"and r["condition"]=="R2-D"}
            near,=[r for r in pairs if r["factor"]=="sampling"and r["left_sample"]=="K1"and
                   r["level"]=="I4"and r["left"]=="R2-D"]
            return [int(v)for v in (old["before"],terms["K0"]["returned"],terms["K1"]["returned"],
                       terms["K2"]["returned"],near["later"],terms["K1"]["frames"],terms["K2"]["frames"])]
        self.assertEqual([a+b for a,b in zip(aggregate("tum"),aggregate("ego"))],[31,86,98,99,18,1638,2100])

    def test_overlapping_photos_and_old_outputs(self):
        rows=[a for ds in ("tum","ego") for a in kp.read(kd.DEST/ds,"repeated.tsv")]
        self.assertEqual((len(rows),len({t["frame"]for t in rows})),(164,73))
        self.assertTrue(all(t["nodes_equal"]==t["edges_equal"]=="1" and t["before"]!=t["after"] for t in rows))

    def test_identity_and_geometry(self):
        old=self.pred[0]
        for invalid in (dict(old,t_ms=old["t_ms"]+1),dict(old,sha256="0"*64),dict(old,outcome="error"),
                        dict(old,edges=[{"predicate":"inside"}]),dict(old,frame_id="elsewhere")):
            with self.assertRaises(ValueError):
                kd.check_items(self.scope,[invalid,*self.pred[1:]])
        for bad in (dict(label="unlisted"),dict(score=.2),dict(bbox=[0,1,1,1]),dict(raw_index=[-1,0])):
            new=deepcopy(old)
            new["nodes"][0].update(bad)
            with self.assertRaises(ValueError):
                kd.check_items(self.scope,[new,*self.pred[1:]])

    def test_threshold_and_cap(self):
        idx=next(i for i,p in enumerate(self.pred)if p["condition"]=="R2-cap12" and len(p["nodes"])==12)
        changed=self.pred.copy()
        changed[idx]=dict(changed[idx],nodes=changed[idx]["nodes"][:-1])
        with self.assertRaisesRegex(ValueError,"cap"):
            kd.check_items(self.scope,changed)

    def test_registered_plans(self):
        self.assertEqual(len(list(lookup.switches())),24)
        for ds,(size,extra) in media.COUNTS.items():
            a,b=media.inputs(ds)
            self.assertEqual((len(a),len(b)),(size,extra))
            self.assertEqual((a,b),(kd.inputs(ds),kd.inputs(ds+"-gap")))
            self.assertFalse({x["id"]for x in a}&{x["id"]for x in b})
            self.assertEqual(kd.names(ds+"-gap"),kd.STANDARD)
            self.assertEqual(kd.names(ds),kd.ALL)

    def test_no_spurious_change_on_empty_side(self):
        q="freiburg1_desk-q10"
        a,b=[self.decisions["R2-D",k,"I4",q]for k in ("K0","K2")]
        side=kp.one_pair(a,b)
        self.assertEqual((side["outcome"],side["changed_top"],side["delta_ms"]),("right_only",0,"-"))
        self.assertEqual(kp.one_pair(b,a)["outcome"],"left_only")
        self.assertEqual(kp.one_pair(a,a)["outcome"],"neither")
        for field in ("text","question","clip","query_ms","intent","level"):
            with self.assertRaises(ValueError):
                kp.one_pair(a,dict(b,**{field:"unpaired"}))

    def test_match_at_same_time_by_event_and_coordinates(self):
        q="freiburg1_desk-q01"
        a,b=[self.decisions["R2-D",k,"I4",q]for k in ("K0","K2")]
        v=kp.one_pair(a,b)
        self.assertTrue(v["changed_top"] and v["later"])
        self.assertEqual(v["delta_ms"],400)
        other=kp.one_pair(b,dict(b,box="[0,0,1,1]"))
        self.assertEqual((other["changed_top"],other["later"],other["earlier"]),(1,0,0))
        self.assertFalse(kp.one_pair(a,a)["changed_top"])

    def test_images_and_escape(self):
        self.assertEqual(len(RGB_CLIPS),14)
        for key in RGB_CLIPS:
            self.assertEqual(destination(ROOT,key),ROOT/key)
            with self.assertRaises(ValueError):
                destination(ROOT,key+".mp4")
        folder=K2_STAGE+"tum-k2-v1/"
        for item in ("summary.json","recipe/recognition.py","raw/ab/ab"+"1"*30+"/raw.npz"):
            self.assertEqual(destination(ROOT,folder+item),ROOT/(folder+item))
        for extra in ("../summary.json","test.py","raw/aa/ab"+"1"*30+"/raw.npz","raw/11/a.json"):
            with self.assertRaises(ValueError):
                destination(ROOT,folder+extra)
        bad=dict(next(iter(self.frames.values())),path=".local/data/tum016/K2/../image.png")
        with self.assertRaises(ValueError):
            view.checked_path("tum",bad)
        self.assertIn(br"\u003c/script>",view.render({"t":"</script>"}))

    def test_read_does_not_replace(self):
        with tempfile.TemporaryDirectory()as tmp:
            path=Path(tmp)/"image.png"
            data=b"sample"
            meta={"frame_id":"test","sha256":kd.sha(data),"bytes":len(data)}
            media.check_frame(path,data,meta,False)
            self.assertFalse(path.exists())
            media.check_frame(path,data,meta,True)
            self.assertEqual(path.read_bytes(),data)
            path.write_bytes(b"preexisting")
            with self.assertRaises(ValueError):
                media.check_frame(path,data,meta,True)
            self.assertEqual(path.read_bytes(),b"preexisting")


class RepeatTest(unittest.TestCase):
    def test_fixed_names(self):
        for label in ("release-01","a","q2"):
            self.assertTrue(repeat.trial("tum",label).is_relative_to(repeat.RUNS))
        for label in ("../other","a/b","X","1","x"*25,""):
            with self.assertRaises(ValueError):
                repeat.trial("tum",label)
        with self.assertRaises(ValueError):
            repeat.trial("not-registered","trial")

    def test_d_only_under_one_load(self):
        # A small, disposable fixture exercises the actual recognition journal and postprocessor.
        # No CUDA, real image data, CPU model inference, or production lock is touched.
        buf=b"test fixture"
        count=[]
        class FixtureDetector:
            environment={"fixture":True}
            def __init__(self):
                count.append("load")
            def predict(self,blob,q,path):
                self_check=blob==buf and q in kd.r.VOCAB
                if not self_check:
                    raise ValueError("bad fixture payload")
                count.append("query")
                path.write_bytes(b"fixture array")
                return {"width":10,"height":10,"rows":[],"query":q}
        def fixture(k):
            return [dict(id="sample",clip_id=k,frame_id=k+":00000000",time_s=0,t_ms=0,
                         path="sample.png",sha256=kd.sha(buf))]
        with tempfile.TemporaryDirectory()as tmp:
            tmp=Path(tmp).resolve()
            (tmp/"sample.png").write_bytes(buf)
            with patch.multiple(repeat,ROOT=tmp,RUNS=tmp/"runs",GPU=tmp/".local/scenegraph.gpu.lock",
                                verify=fixture,pins=lambda:{"fixture":True}),patch.multiple(
                                kd.r,ROOT=tmp,Detector=FixtureDetector,monitor=lambda j,s:nullcontext()),redirect_stdout(io.StringIO()):
                repeat.run("abc",["tum","ego-gap"])
                self.assertEqual(count,["load"]+["query"]*10)
                for k,size in (("tum",4),("ego-gap",2)):
                    root=repeat.trial(k,"abc")
                    pred=list(kd.rows(root/"predictions.jsonl"))
                    self.assertEqual(len(pred),size)
                    self.assertTrue(all(x["outcome"]=="ok" and x["condition"]in kd.names(k)for x in pred))
                    self.assertEqual(kd.read(root/"summary.json")["logical_tasks"],5+size)
                repeat.run("abc",["tum","ego-gap"])
                self.assertEqual(len(count),11)


if __name__=="__main__":
    unittest.main()
