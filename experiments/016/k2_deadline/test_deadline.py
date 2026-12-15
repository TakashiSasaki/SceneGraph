"""CPU tests. Never start a detector, encoder or GPU queue."""
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from selection import HERE, BOX, inputs, read, frames, schedules, digest, EXP
from register import PLAN, rank
from retrieval import by_frame, prepare
from report import alternatives, report, compare_sets
import supplement


class TimeTest(unittest.TestCase):
    def test_suffix_and_flags_do_not_affect_prefix(self):
        clips,source,jobs,_ = inputs()
        ref = deepcopy(source[BOX])
        qs = jobs[BOX][-1]["queries"]
        at = jobs[BOX][1]["at"]
        for r in ref:
            if r["t_ms"]<=at:
                r["selected"] = []
            else:
                r["difference"] = 1e12
                r["sharpness"] = 1e12
        changed = schedules(ref,clips[BOX],qs)
        next(changed)
        sample = next(changed)
        self.assertEqual(sample["causal"],jobs[BOX][1]["causal"])
        self.assertEqual(sample["control"],{})

    def test_no_skipped_prefix_or_missing_image(self):
        clips,source,jobs,_ = inputs()
        with self.assertRaisesRegex(ValueError,"continuous prefix"):
            next(schedules(source[BOX][:1]+source[BOX][2:],clips[BOX],jobs[BOX][-1]["queries"]))
        with self.assertRaisesRegex(ValueError,"missing or late"):
            prepare(jobs[BOX][0],"causal",{})

    def test_exact_cutoff_is_inclusive(self):
        _,source,jobs,_ = inputs()
        self.assertTrue(any(job["details"]["last"]==job["at"] for records in jobs.values() for job in records[:-1]))
        for clip,records in jobs.items():
            for job in records:
                expected = [r["frame_id"] for r in source[clip] if r["t_ms"]<=job["at"]]
                self.assertEqual(list(job["causal"])[-1],expected[-1])
                self.assertTrue(set(job["causal"])<=set(expected))
                self.assertTrue(set(job["control"])<=set(expected))
            self.assertEqual(records[-1]["causal"],records[-1]["control"])

    def test_different_timestamp_or_duplicate_source(self):
        index = inputs()[-1]
        f = next(iter(index.values()))
        ident = f["frame_id"].replace(":","_")
        source = dict(f,id=ident,time_s=f["t_ms"]/1000)
        parent = SimpleNamespace(sources={ident:source})
        with self.assertRaises(ValueError):
            by_frame([parent,parent],index)
        source["t_ms"] += 1
        with self.assertRaises(ValueError):
            by_frame([parent],index)


class PolicyTest(unittest.TestCase):
    def setUp(self):
        self.pool = [dict(t_ms=t) for t in (10,20,30)]
        self.row = dict(orders={"e5":[0,1,2]},lexical=[1,2],e5=[.9,.9,.8],at_ms=30)

    def test_ties_and_guards_independent(self):
        a = alternatives(self.row,self.pool,"e5")
        self.assertEqual(a["original"],[0,1,2])
        self.assertEqual(a["hold"],a["original"])
        self.assertEqual(a["tie"],[1,0,2])
        self.assertEqual(a["name"],[1,2])
        self.assertEqual(a["recent"],[2,1])
        self.assertEqual(self.row["orders"]["e5"],[0,1,2])

    def test_empty_names_do_not_become_answers(self):
        a = alternatives(dict(self.row,lexical=[]),self.pool,"e5")
        for policy in ("hold","name","recent"):
            self.assertEqual(a[policy],[])
        self.assertEqual(len(a["original"]),3)
        self.assertFalse(any(alternatives(dict(self.row,lexical=[],orders={"e5":[]}),[],"e5").values()))

    def test_late_and_invalid_ranks_rejected(self):
        with self.assertRaises(ValueError):
            alternatives(dict(self.row,at_ms=29),self.pool,"e5")
        with self.assertRaises(ValueError):
            alternatives(dict(self.row,orders={"e5":[1,1]}),self.pool,"e5")
        with self.assertRaises(ValueError):
            compare_sets([],[])


class ReplayTest(unittest.TestCase):
    def test_provenance_and_delta(self):
        registered = read(PLAN/"registry.json")
        rows = rank.rows_from(PLAN/"inputs.jsonl.gz")
        self.assertEqual(digest(rows),registered["inputs"])
        self.assertEqual(len(rows),len({r["frame_id"] for r in rows}))
        missing = {r["frame_id"] for r in rows if r["source"] is None}
        self.assertEqual(len(missing),registered["missing_images"])
        self.assertTrue(all(not r["outcomes"] for r in rows if r["frame_id"] in missing))
        for ds in supplement.COUNTS:
            planned = supplement.records(ds,"plan")
            self.assertEqual({r["frame_id"] for r in planned},
                             {r["frame_id"] for r in rows if r["mode"]=="additional" and
                              r["dataset"]==ds and r["frame_id"] in missing})
            self.assertEqual(planned,list(frames.lines(PLAN/(supplement.name(ds)+".jsonl"))))

    def test_mock_launch_routes_only_d(self):
        rows = supplement.records("tum","plan")
        with self.assertRaises(ValueError):
            supplement.launch("tum",rows)
        def fake_run(args):
            self.assertEqual(args.stages,["D"])
            self.assertEqual(supplement.base.CONDITIONS,["R2-D","R2-geo"])
            self.assertEqual(supplement.base.sources(args.dataset,args.selection),rows)
            self.assertEqual(supplement.base.HERE/"runs",HERE/".local"/"runs")
            self.assertEqual(supplement.base.HERE.parent,EXP.parent)
        with patch.object(supplement,"GPU_CLI",True), patch.object(supplement.base,"run",side_effect=fake_run) as call:
            supplement.launch("tum",rows)
            call.assert_called_once()

    def test_saved_queries_have_evidence_no_later_than_deadline(self):
        tables,rows = report()
        self.assertEqual(len(rows),5600)
        for key,blob in tables.items():
            self.assertEqual(blob,(HERE/"tables"/(key+".tsv")).read_bytes())
        for r in rows:
            if r["level"]=="I2":
                self.assertEqual(r["native"],"unsupported")
            if r["event"]:
                self.assertLessEqual(r["t_ms"],r["at_ms"])
            if r["rule"] in ("hold","name","recent"):
                self.assertEqual(bool(r["name_count"]),bool(r["event"]))
            if r["rule"]=="recent" and r["event"]:
                self.assertTrue(r["latest_name_first"])
            if r["route"]:
                self.assertTrue(all(p["t_ms"]<=r["t_ms"] for p in r["route"]["links"]))


if __name__=="__main__":
    unittest.main()
