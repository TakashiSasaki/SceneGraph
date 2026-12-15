"""Unit tests and integrity tests on the fixed, development-only reports."""
import csv
import gzip
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from choose_limits import MODELS,POLICIES,SEALED,limit,select,read,sha,digest
from score_limits import OUT,explain,paired


def box(x,score):
    return dict(bbox=[x,.2,x+.1,.3],score=score)


class ChoiceTest(unittest.TestCase):
    def test_strongest_order_and_ties(self):
        rows = [box(.5,.6),box(.2,.6),box(.2,.6),box(.7,.9)]
        candidate = limit(rows,"original",2)
        self.assertEqual(candidate["rank"],[3,1,2,0])
        self.assertEqual(candidate["kept"],[1,3])
        self.assertEqual(limit(rows,"full",5)["kept"],[0,1,3])

    def test_no_fabrication_after_suppression(self):
        rows = [box(.2,.5),box(.2,.7)]
        data = limit(rows,"full",3)
        self.assertEqual(data["kept"],[1])
        self.assertEqual(data["deficit"],2)
        self.assertEqual(limit([],"original",100)["kept"],[])
        self.assertEqual(limit(rows,"original",0)["kept"],[])
        self.assertIsNone(limit(rows,"full",None)["kept"])

    def test_blind_inputs_and_bad_counts(self):
        for count in (-1,True,2.5,"3"):
            with self.assertRaises(ValueError):
                limit([],"full",count)
        for field in ("id","label","quantity","ground_truth"):
            with self.assertRaises(ValueError):
                limit([dict(box(.2,.9),**{field:"leak"})],"original",1)

    def test_count_from_another_image_rejected(self):
        common = dict(id="i",tag="test",frame_id="i:0",sha256="one",outcome="ok",nodes=[],edges=[])
        raw = dict(common,condition="R2-D",task_id="R2-D/i")
        direct = dict(common,condition="C-Q",task_id="C-Q/i",sha256="two",direct_count=1)
        prior = {("i","original"):dict(task="R2-D/i",before=digest([]),after=digest([]),trace=dict(selected=[]))}
        with self.assertRaisesRegex(ValueError,"unrelated"):
            list(select([raw,direct],prior))


class ScoreTest(unittest.TestCase):
    def test_matching_ceiling_and_failure_types(self):
        self.assertEqual(explain(4,3,2,4),dict(reason="count_too_small",ceiling=3,cap_loss=1,rank_loss=1))
        self.assertEqual(explain(3,4,3,4)["reason"],"missing_position")
        self.assertEqual(explain(4,4,3,4)["reason"],"ranking_lost_position")
        self.assertEqual(explain(4,5,4,4)["reason"],"count_too_large")
        self.assertEqual(explain(4,4,4,4)["reason"],"joint")
        with self.assertRaises(ValueError):
            explain(2,5,4,5)

    def test_missing_responses_excluded_for_pairs(self):
        row = dict(common=True,error_change=-1,exact_change=1,matched_change=-1,
                   joint_change=0,extra_change=-2)
        changes = paired([row,dict(common=False)])
        self.assertEqual((changes["n"],changes["common"]),(2,1))
        self.assertEqual((changes["matched_worse"],changes["exact_better"],changes["joint_same"]),(1,1,1))

    def test_predictions_match_all_scored_subsets(self):
        seal = read(SEALED/"receipt.json")
        receipt = read(OUT/"receipt.json")
        self.assertEqual(sha(SEALED/"decisions.jsonl"),seal["decisions"])
        self.assertEqual(receipt["decisions"],seal["decisions"])
        for name,checksum in receipt["files"].items():
            self.assertEqual(sha(OUT/name),checksum)
        def key(r):
            return r["id"],r["policy"],r["model"]
        with (SEALED/"decisions.jsonl").open("rb") as src:
            chosen = {key(r):r for r in map(json.loads,src)}
        with gzip.open(OUT/"evidence.jsonl.gz") as src:
            results = {key(r):r for r in map(json.loads,src)}
        self.assertEqual(chosen.keys(),results.keys())
        self.assertEqual(len(results),30*len(MODELS)*len(POLICIES))
        for key,row in results.items():
            trace = chosen[key]["trace"]
            self.assertEqual(row["selected"],chosen[key]["selected_ids"])
            self.assertEqual(row["count"],len(row["selected"]))
            self.assertLessEqual(set(trace["kept"]),set(trace["parent"]))
            if row["model"]!="base":
                self.assertEqual(row["count"],min(row["requested"],len(trace["parent"])))
                self.assertEqual(row["requested"],row["count"]+row["deficit"])
            parent = results[row["id"],row["policy"],"base"]
            self.assertEqual(parent["matched"]-row["matched"],
                             row["diagnosis"]["cap_loss"]+row["diagnosis"]["rank_loss"])
            pairs = row["scores"]["0.5"]["pairs"]
            self.assertEqual(row["matched"],len({x["object_id"] for x in pairs}))
            self.assertEqual(row["matched"],len({x["candidate"] for x in pairs}))
            self.assertTrue(all(x["iou"]>=.5-1e-12 and x["candidate"] in row["selected"] for x in pairs))
            self.assertEqual(row["supported_exact"],row["count"]==row["matched"]==row["expected"])

    def test_paired_counts_preserve_images(self):
        with (OUT/"paired.tsv").open(encoding="utf8") as src:
            for row in csv.DictReader(src,delimiter="\t"):
                for field in ("error","exact","matched","joint","extra"):
                    size = sum(int(row[field+"_"+suffix]) for suffix in ("better","worse","same"))
                    self.assertEqual(size,int(row["common"]))


if __name__=="__main__":
    unittest.main()
