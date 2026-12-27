"""Integrity tests for per-question 3D comparisons."""
import json
import unittest

import render_view as v
import render_queries as q


class Viewer(unittest.TestCase):
    def test_history_keys_and_evidence_boundaries(self):
        prompts,truth=v.library()
        self.assertEqual(len(prompts),240)
        for key,t in truth.items():
            self.assertEqual(t["at_ms"],prompts[key]["at"])
            self.assertEqual(len(prompts[key]["text"]),2)
        self.assertEqual(prompts["r07-q02"]["targets"],["can"])
        index=v.picture_index(json.loads(q.blobs(v.DEST/"reference.json.gz")))
        self.assertEqual(len(index),144)
        self.assertEqual(index["r07:00000005"]["time"],120700)
        self.assertEqual(index["r07:00000005"]["inv"]["can"][1],"side")

    def test_rank_tracing(self):
        row=dict(frame="r07:00000005",node="n3",time=120700,path=[dict(id="n3")])
        act=dict(state="candidate",failures=2,ranked=[row])
        score=dict(task="alias",proposed=1,failed=2,state="candidate",item_1=True)
        self.assertEqual(v.compact_record(act,score,120700),
                         ["candidate",2,["item_1"],[["r07:00000005","n3",["n3"],[]]]])
        with self.assertRaises(ValueError):
            v.compact_record(act,score,120699)
        with self.assertRaises(ValueError):
            v.compact_record(act,dict(score,proposed=2),120700)

    def test_embedded_data_cannot_close_script(self):
        payload={"label":"</script>缶"}
        raw=v.encode(payload)
        self.assertNotIn("<",raw)
        self.assertEqual(json.loads(raw),payload)
        text='<script id="photos" type="application/json">'+raw+'</script>'
        self.assertEqual(v.encoded_photos(text),payload)
        with self.assertRaises(ValueError):
            v.encoded_photos(text*2)


if __name__=="__main__":
    unittest.main()
