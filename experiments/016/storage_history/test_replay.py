"""Regression checks for both time axes, delayed evidence and cache reuse."""
from __future__ import annotations

from copy import deepcopy
import unittest

import replay
from replay import NS
import scenario


class RealReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames,cls.prompts = replay.load()
        cls.counts,cls.events,snaps = scenario.run(cls.frames,cls.prompts)
        cls.points = {r["query_id"]:r for r in snaps}

    def test_parent_clock_does_not_refresh_child(self):
        old = self.points["u03-q01"]
        late = self.points["u03-q03"]
        self.assertEqual(old["last_sight"]["frame"],"u03:00000927")
        self.assertEqual(late["last_sight"]["frame"],"u03:00000981")
        self.assertEqual(late["container_sight"]["frame"],"u03:00001176")
        self.assertEqual(late["inferred_from_parent"]["frame"],"u03_right:00001266")
        self.assertIn("parent_obscured",late["flags"])
        self.assertIsNone(late["current_physical_location"])
        self.assertEqual(self.points["u02-q03"]["last_sight"]["at_ns"],0)

    def test_passage_and_temporarily_removed(self):
        r = self.points["u01-q02"]
        self.assertIn("placement_unconfirmed",r["flags"])
        self.assertEqual(r["inferred_from_parent"]["action"],"passage")
        self.assertIn("@p",self.points["u05-q02"]["search_path"])
        self.assertNotIn("@p",self.points["u05-q03"]["search_path"])
        for key in ("u04-q02","u04-q03","u05-q03"):
            self.assertIn("former_container_detached",self.points[key]["flags"])
            self.assertIsNone(self.points[key]["inferred_from_parent"])

    def test_no_future_move_endpoint_in_fixture(self):
        self.assertEqual(len(self.points),15)
        self.assertGreater(self.counts["withheld_intervals"],0)
        for r in self.points.values():
            self.assertFalse(set(r["past_events"])&set(r["audit_only_open_intervals"]))
            self.assertEqual(r["rebuilt_state_sha256"],r["retrospective_state_sha256"])
            self.assertFalse(r["physical_ground_truth"])
        for e in self.events:
            self.assertIsNone(e["exact_move_ns"])
            self.assertEqual(e["known_ns"],max(self.frames[f]["head_relative_ns"] for f in e["evidence"]))
        q = self.prompts["u01-q01"]
        with self.assertRaises(ValueError):
            scenario.point_in_time(q,[r for r in self.events if r["clip"]=="u01"])

    def test_true_ns_and_clock_mismatch(self):
        q = self.prompts["u03-q02"]
        f = next(iter(self.frames.values()))
        t = q["at_ms"]*NS
        a = dict(f,segment=q["segment"],t_ms=0,head_relative_ns=t)
        frames = {"a":a,"b":dict(a,head_relative_ns=t+1)}
        self.assertEqual(list(replay.permitted(frames,q)),["a"])

    def test_injection_and_delayed_label(self):
        q = self.prompts["u04-q01"]
        allowed = replay.permitted(self.frames,q)
        end = q["at_ms"]*NS
        packet = dict(request="a",cache_key="a",segment=q["segment"],known=end,
                      query_id=q["query_id"],panel="p",input_ids=list(allowed),camera_set="both",
                      dependencies={"evidence":dict(seen=0,known=end,refs=[])})
        old = deepcopy(packet)
        replay.guard(packet,q,self.frames,"a","p")
        self.assertEqual(len(replay.poisoned_controls(packet,q,self.frames)),10)
        self.assertEqual(packet,old)
        packet["dependencies"]["alias"] = dict(seen=0,known=end+1,refs=list(allowed))
        with self.assertRaisesRegex(ValueError,"future alias"):
            replay.guard(packet,q,self.frames,"a","p")

    def test_model_no_implicit_entity_fill(self):
        stats,checks,nodes = replay.dino_comparison(self.frames,self.prompts)
        self.assertEqual(stats["predictions"],216)
        self.assertEqual(len(checks),60)
        self.assertTrue(all(r["retrospective_location_sha256"]==r["rebuilt_sha256"] for r in checks))
        self.assertTrue(all("event_id" not in n for n in nodes))
        for c in checks:
            for alias in c["late_identity_candidates"]:
                self.assertGreater(alias["known_ns"],c["at_ms"]*NS)
                self.assertNotIn("bbox",alias)
                self.assertNotIn("parent",alias)

    def test_geometry_clock(self):
        _,_,nodes = replay.dino_comparison(self.frames,self.prompts)
        subset = [r for r in nodes if r["segment"]=="u02" and r["condition"]=="R2-geo"]
        target = next(r for r in replay.current_records(subset)
                      if r["last_geometry_event"]=="u02:00000000.n9")
        self.assertEqual(target["last_geometry_ns"],0)
        self.assertEqual(target["parent_last_detection_ns"],2099971000)
        self.assertTrue(target["parent_later_than_geometry"])
        self.assertIsNone(target["physical_location_time_ns"])

    def test_real_panels_and_matching_prompt(self):
        stats,rows,comparisons,controls = replay.qa_replay(self.frames,self.prompts)
        self.assertEqual(stats["tasks"],180)
        self.assertEqual(stats["requests_equal"],stats["panels_equal"])
        self.assertGreater(stats["cache_hits"],0)
        self.assertEqual(len(controls),15)
        self.assertEqual(len(comparisons),180)
        self.assertTrue(any(r["wrong_cache_same_pixels"] for r in comparisons))
        for r in rows:
            self.assertTrue(set(r["cited"])<=set(r["presented"]))
            self.assertTrue(all(self.frames[f]["head_relative_ns"]<=r["known_ns"] for f in r["presented"]))
            self.assertNotIn("candidate",r)
            self.assertTrue(all(m["physical_event_time_ns"] is None for m in r["mentions"]))


if __name__=="__main__":
    unittest.main()
