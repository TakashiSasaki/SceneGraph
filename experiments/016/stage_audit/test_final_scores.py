"""Validate the final-condition path that is not exercised by the mock run names."""
import gzip
import json
import unittest

import collect_stage as c


REPORT = c.HERE/"reports"/"render"


class FinalScores(unittest.TestCase):
    @unittest.skipUnless((REPORT/"observations.jsonl.gz").is_file() and
                         (c.EXP/"runs/render-stage-Q-v2/record_status.json").is_file(),
                         "requires local C01 observation archive")
    def test_finals_are_scored_exactly_once_with_real_run_names(self):
        rows = [json.loads(l) for l in gzip.decompress((REPORT/"observations.jsonl.gz").read_bytes()).splitlines()]
        self.assertEqual(len(rows),150)
        _,_,baseline = c.base_cases("render")
        scored, files = c.render_score(rows,baseline)
        expected = {r["condition"] for r in rows if r["level"]!="reading"}
        finals = {r["condition"] for r in rows if r["level"]=="final"}
        self.assertEqual(len(finals),8)
        self.assertEqual(set(scored["groups"]),expected)
        self.assertEqual(len(scored["readings"]),4)
        self.assertEqual(len(scored["comparisons"]),36)
        self.assertTrue(set(scored["readings"]).isdisjoint(expected))
        for k,v in scored["groups"].items():
            self.assertEqual(sum(v["outcomes"].values()),6,k)
        details = [json.loads(l) for l in gzip.decompress(files["visible.jsonl.gz"]).splitlines()]
        self.assertCountEqual(((r["condition"],r["task_id"]) for r in rows),
                              ((r["condition"],r["task"]) for r in details))
        states = c.state_summary(rows)
        rendered = c.markdown("render",dict(proof={"runs":{}},states=states,results=scored))
        for name in finals:
            self.assertEqual(rendered.count(("|"+name+"|").encode()),1)
