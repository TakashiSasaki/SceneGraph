"""CPU-only unit tests; no calls to any inference service."""
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import os

from outcomes import (HERE, EXP, ALL_STATES, FLAGS, classify, details, compare, group, inputs)
from verify_inputs import Boundary, allowed, save


class OutcomeTests(unittest.TestCase):
    def test_read_boundary(self):
        for path in ("render3d_queries/script_answers.jsonl","render3d_queries/pixel_evidence.jsonl",
                     "render3d_queries/inventory.jsonl",".local/render3d-v2/r01_00000000.json",
                     ".local/render3d-v2/r01_00000000.receipt.json",
                     ".local/render3d-v2/r01_00000000.mask.png",
                     "render_tracks/reports/lexical-v1/search.json.gz",
                     "runs/render-v1/raw/../labels.json","measurements/set-order-v1.json"):
            self.assertIsNone(allowed(path))
        self.assertEqual(allowed("render3d_queries/queries.jsonl"),"questions")
        self.assertEqual(allowed(".local/render3d-v2/r01_00000000.png"),"rgb")
        guard = Boundary()
        guard.active = True
        with self.assertRaises(PermissionError):
            guard("open",(str(EXP/"render3d_queries/script_answers.jsonl"),"r",os.O_RDONLY))
        with self.assertRaises(PermissionError):
            guard("open",(str(EXP/"render3d_queries/paraphrases.jsonl"),"w",os.O_WRONLY))

    def test_head_categories(self):
        def label(oid,actual,closest="focus",predicted="book"):
            return classify("candidate",oid,closest,{"focus"},predicted,actual,"book")
        self.assertEqual(label("focus","book"),"correct")
        self.assertEqual(label("focus","book",predicted="cup"),"target_misnamed")
        self.assertEqual(label("other","cup"),"other_kind")
        self.assertEqual(label("other","book"),"other_same_kind")
        self.assertEqual(label(None,None),"lost_assignment")
        self.assertEqual(label(None,None,None),"no_overlap")
        self.assertEqual(classify("unknown",None,None,set(),None,None,None),"unknown")
        with self.assertRaises(ValueError):
            classify("unsupported","focus","focus",set(),None,None,None)

    def test_id_pairs(self):
        def row(i,ok):
            return dict({k:False for k in FLAGS},id=i,group="identity",bucket="correct" if ok else "unknown",
                        item_1=ok)
        a = [row(i,i==0) for i in range(120)]
        b = [row(i,i==1) for i in reversed(range(120))]
        result,flow = compare(a,b)
        self.assertEqual(result["item_1"],dict(gained=[1],lost=[0],delta=0))
        self.assertEqual(sum(x["n"] for x in flow),120)
        with self.assertRaises(ValueError):
            compare(a,b[1:])

    def test_modified_report(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            out = Path(tmp)/"example"
            save(out,b"v1",True)
            with self.assertRaises(FileExistsError):
                save(out,b"v1",True)
            with self.assertRaises(ValueError):
                save(out,b"tamper",False)
        with patch("outcomes.read",return_value={"lock":"wrong"}),patch("outcomes.sha",return_value="current"):
            with self.assertRaises(ValueError):
                inputs()

    def test_abstention(self):
        record = dict(id="r01-q09",clip="r01",condition="R2-D",form="queries",level=4,
                      task="gap",state="unknown",proposed=0,failed=0)
        row = dict(at_ms=30000,parsed={"category":"book"},ranked=[],state="unknown")
        result = details(row,record,{}, {})
        self.assertTrue(result["is_unknown"])
        self.assertFalse(result["abstention_scored"])
        self.assertNotIn("item_1",result)
        self.assertEqual(group("closed"),"uncertain")
        self.assertEqual(group("absence_check"),"uncertain")

    def test_latest_visible(self):
        base = dict(id="r01-q07",clip="r01",condition="R2-D",form="queries",level=4,
                    task="last",state="candidate",proposed=1,failed=0)
        head = dict(frame="early",node="n1",time=0,bbox=[0,0,1,1],score=.99,issue=None,
                    path=[dict(category="cup",label="cup")])
        row = dict(at_ms=700,parsed={"category":"cup"},ranked=[head],state="candidate")
        ref = dict(early=dict(time=0,boxes={"obj":[0,0,10,10]},size=[10,10],inv={"obj":{"category":"cup"}}))
        truth = dict(paths=[dict(item="obj",category="cup")])
        score = dict(base,item_1=True,item_3=True,when_1=False,when_3=False,parent_1=False,parent_3=False,
                     exact_1=False,exact_3=False,anywhere=True,last_pixel_time=700,candidates=[dict(oid="obj")])
        result = details(row,score,truth,ref)
        self.assertTrue(result["late_miss"])
        self.assertFalse(result["last_correct"])
        with self.assertRaises(ValueError):
            details(dict(row,at_ms=600),score,truth,ref)

    def test_set_order(self):
        r = dict(id="r01-q05",clip="r01",condition="R2-D",form="queries",level=4,
                 task="direct",state="candidate",proposed=2,failed=0)
        score = dict(r,truth_count=1,set_top1=False,set_any=True,
                     per_frame=[dict(frame=f,count=int(v),exact=v,scope=v,correct_count=v)
                                for f,v in (("early",False),("later",True))])
        head = dict(frame="later",node="n1",time=700,bbox=[0,0,1,1],score=.8,issue=None,
                    path=[dict(category="box",label="box")])
        row = dict(r,at_ms=700,parsed={"category":"box"},counts={"early":0,"later":1},
                   ranked=[head,dict(frame="early")])
        d = details(row,score,{},dict(later=dict(time=700)))
        self.assertTrue(d["ranked_exact"])
        self.assertTrue(d["count_ok"])
        self.assertEqual(d["proposed_n"],1)
        self.assertFalse(d["legacy_exact"])

    def test_saved_roster(self):
        base = HERE/"reports/dev-v1"
        if not base.exists():
            self.skipTest("local result absent")
        with (base/"totals.csv").open(encoding="utf-8-sig") as f:
            table = list(csv.DictReader(f))
        self.assertEqual(len(table),80)
        for row in table:
            self.assertEqual(sum(int(row["head_"+k]) for k in ALL_STATES),120)
            self.assertEqual(int(row["uncertain_n"]),48)
        cases = [json.loads(b) for b in gzip.decompress((base/"questions.jsonl.gz").read_bytes()).splitlines()]
        keys = {(r["condition"],r["form"],r["level"],r["id"]) for r in cases}
        self.assertEqual(len(keys),len(cases))
        self.assertEqual(len(keys),19200)
        self.assertTrue(all(r.get("observed_ms",0)<=r["at_ms"] for r in cases))


if __name__=="__main__":
    unittest.main()
