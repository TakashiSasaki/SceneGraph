from itertools import combinations
import unittest

import run
from run import HERE,log,lookup,source,citations


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f,cls.p=source.replay.load()
        cls.events,cls.snapshots,cls.refs=source.load_fixtures(cls.f,cls.p)
        cls.targets=citations.checkpoints(cls.events,cls.snapshots)
        cls.answers=list(log.stream_rows(HERE/"reports/answers.jsonl"))

    def test_pair_chance_by_enumeration(self):
        pool=set(range(5))
        for k in range(6):
            draws=list(combinations(pool,k))
            both=sum(0 in s and bool(set(s)&{2,3}) for s in draws)/len(draws)
            exact=sum({0,2,3}<=set(s) for s in draws)/len(draws)
            self.assertAlmostEqual(citations.pair_chance(pool,k,0,{2,3}),both)
            self.assertAlmostEqual(citations.chance(pool,draws[0],{0,2,3}),exact)
        self.assertEqual(citations.pair_chance(pool,3,9,{0}),0)
        self.assertEqual(citations.chance(pool,{0},set([8])),0)

    def test_empty_and_duplicate_citations(self):
        row=self.answers[0]
        base={k:v for k,v in row.items() if k not in ("focus","last","last_id","events","required","candidate",
                                                        "last_ns","chain_size","missing_inputs","last_available",
                                                        "chain_available")}
        def compare(cites):
            return citations.compare(self.f,dict(base,cited=cites),self.targets[base["q"]],self.refs[base["q"]])
        result=compare([])
        self.assertFalse(result["recent_last"] or result["recent_chain"] or result["last_is_latest_citation"])
        with self.assertRaises(ValueError):
            compare([row["presented"][0]]*2)
        with self.assertRaises(ValueError):
            compare(["not_in_panel"])

    def test_invalid_stays_invalid(self):
        failed=[r for r in self.answers if r["outcome"]!="ok"]
        self.assertEqual(len(failed),3)
        self.assertTrue(all(not x["cited"] and x["category"] is None and "last_cited" not in x for x in failed))

    def test_cross_recording_guard(self):
        row=self.answers[0]
        with self.assertRaises(ValueError):
            citations.compare(self.f,row,self.targets["u05-q02"],self.refs[row["q"]])

    def test_all_interval_boundaries(self):
        self.assertEqual(lookup.boundaries(self.events),{"events":52,"intervals":40,"points":12,"removals":3})

    def test_cover_is_not_current_contents(self):
        z=lookup.lookup(self.events,"u02","x",17_930_000_000)
        self.assertEqual(z["last_direct"]["ns"],0)
        self.assertEqual(z["last_parent_event"]["action"],"obscured")
        self.assertEqual(z["possible_parent_based_update"]["action"],"shelf_visible")
        self.assertTrue(z["control_parent_time_too_new"])
        self.assertIsNone(z["sealed"])
        self.assertIsNone(z["current_contents"])

    def test_detached_and_remaining(self):
        a,b=[lookup.lookup(self.events,"u05",role,24_100_000_000) for role in ("x","y")]
        self.assertEqual(a["last_relation_record"],"detached")
        self.assertEqual(a["last_direct"]["action"],"held")
        self.assertIsNone(a["possible_parent_based_update"])
        self.assertEqual(b["possible_parent_based_update"]["action"],"return_candidate")
        self.assertEqual(b["last_parent_seen"]["action"],"reach")
        self.assertNotEqual(b["last_direct"]["ns"],b["last_parent_seen"]["ns"])
        self.assertIsNone(b["membership_is_current"])

    def test_future_events_never_attached(self):
        q=lookup.lookup(self.events,"u04","y",34_499_801_999)
        self.assertEqual(q["last_direct"]["action"],"contents")
        self.assertIsNone(q["removal_interval"])
        self.assertEqual(q,lookup.lookup(list(reversed(self.events)),"u04","y",34_499_801_999))
        r=lookup.lookup(self.events,"u04","y",34_499_802_000)
        self.assertEqual(r["last_direct"]["action"],"removed")
        self.assertIsNone(r["exact_removal_ns"])
        self.assertIsNone(r["actual_destination"])

    def test_no_prior_observation(self):
        result=lookup.lookup(self.events,"u03","x",1_200_000_000)
        self.assertEqual(result["last_relation_record"],"no_observation")
        self.assertIsNone(result["last_direct"])
        self.assertNotIn("audit_latest_uses_future",result)
        with self.assertRaises(ValueError):
            run.query("u01","y",1000)

    def test_report_integrity(self):
        folder=HERE/"reports"
        files=log.read(folder/"summary.json")["files"]
        for name,checksum in files.items():
            self.assertEqual(log.sha(folder/name),checksum)
        self.assertEqual(len(self.answers),120)
        self.assertEqual(lookup.history_grid(self.f,self.events),list(log.stream_rows(folder/"fixture.jsonl")))
        self.assertEqual(citations.compare_pairs(self.answers,"mode")[0]["model"],"G")
        gallery=(source.MEDIA/"gallery.html").read_text(encoding="utf8")
        for a in self.targets.values():
            for f in a["required"]:
                self.assertIn('id="'+f.replace(":","_")+'"',gallery)


if __name__=="__main__":
    unittest.main()
