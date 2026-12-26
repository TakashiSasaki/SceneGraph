"""Synthetic tests for query cohorts, uncertainty, failure retention and frame isolation."""
from copy import deepcopy
import json
import unittest

import render_queries as r


def example():
    return json.loads(r.blobs(r.DEST/"dino/scenes.json.gz")),json.loads(r.blobs(r.DEST/"reference.json.gz"))


class Schema(unittest.TestCase):
    def test_zero_net_can_hide_different_hits(self):
        a = {0:{"hit":True},1:{"hit":False}}
        b = {0:{"hit":False},1:{"hit":True}}
        self.assertEqual(r.paired(a,b,"hit"),dict(n=2,both=0,only_a=1,only_b=1,neither=0,b_minus_a=0))
        with self.assertRaises(ValueError):
            r.paired(a,{0:b[0],2:b[1]},"hit")

    def test_registered_gaps_are_not_observation_times(self):
        p = r.registration()
        self.assertEqual(sum(t==30000 for clip,t in p["queries"].values()),9)
        self.assertNotIn(30000,r.CLOCK)
        self.assertEqual(len(p["queries"]),240)

    def test_no_success_for_abstention_probes(self):
        self.assertEqual(r.METRICS["uncertain"],("offered",))
        for task in ("closed","gap","absence_check"):
            self.assertEqual(r.group_of(task),"uncertain")

    def test_no_new_images_or_times(self):
        scenes,refs = example()
        methods = r.SETS["dino"][1]
        r.check_frames(scenes,refs,methods)
        for key,value in (("t_ms",30000),("frame_id","r02:00000000"),("sha256","0"*64),
                          ("id","r01_00000003"),("run_id","other"),("condition","R1-G")):
            with self.subTest(key=key):
                data = deepcopy(scenes["r01"])
                data["R2-D"][0][key] = value
                with self.assertRaises(ValueError):
                    r.check_frames(dict(scenes,r01=data),refs,methods)

    def test_failure_is_counted_even_if_other_frames_provide_the_answer(self):
        raw = r.blobs(r.DEST/"dino/assessments.jsonl.gz")
        answers = [json.loads(line) for line in raw.splitlines()]
        proto = r.registration()
        methods = r.SETS["dino"][1]
        target = next(x for x in answers if x.get("item_1"))
        target["failed"] = 1
        rows,totals,pairs = r.summaries(answers,methods,proto)
        self.assertEqual(len(rows),7680)
        self.assertEqual(len(totals),1152)
        self.assertEqual(len(pairs),4320)
        self.assertEqual(sum(x["upstream"] for x in rows),1)
        self.assertEqual(sum(x.get("item_1",0) for x in rows if x["upstream"]),1)
        with self.assertRaisesRegex(ValueError,"duplicate query"):
            r.summaries(answers+[answers[0]],methods,proto)
        with self.assertRaises(ValueError):
            r.summaries(answers[:-1],methods,proto)


if __name__=="__main__":
    unittest.main()
