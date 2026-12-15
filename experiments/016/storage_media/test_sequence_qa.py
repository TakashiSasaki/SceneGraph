"""Real frames, local CPU-only mock completions. No server or model is started."""
from __future__ import annotations

from collections import Counter
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import sequence_qa as qa


def answer(**fields):
    return dict(dict(category="visible",evidence_frames=["F01"],position="机の上",answer="画像で確認"),**fields)


class MockServer:
    def __init__(self):
        self.calls = 0

    def call(self,folder,spec,raw,stage):
        self.calls += 1
        if spec["image_sha256"]!=qa.log.digest(raw) or stage!="sequence_qa":
            raise AssertionError("wrong panel")
        return {"data":answer()}


class SearchQA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prompts,cls.frames = qa.load_inputs()
        cls.images = qa.sheets(cls.prompts,cls.frames)

    def test_clock_and_stable_grid(self):
        for q in self.prompts:
            sizes = []
            for mode in qa.MODES:
                img,key = self.images[q["query_id"],mode]
                with Image.open(io.BytesIO(img)) as im:
                    self.assertFalse(im.getexif())
                    sizes.append(im.size)
                ts = [v["head_relative_ns"] for v in key.values()]
                self.assertEqual(sorted(ts),ts)
                self.assertLessEqual(max(ts),q["at_ms"]*10**6)
                for f in key.values():
                    self.assertEqual(f["frame_id"].split("_")[0].split(":")[0],q["segment"])
                    if mode=="head":
                        self.assertEqual(f["camera_id"],"head")
            self.assertEqual(*sizes)

    def test_exact_boundary_before_rounding(self):
        q = self.prompts[0]
        t = q["at_ms"]*10**6
        a = dict(self.frames[0],head_relative_ns=t)
        b = dict(a,head_relative_ns=t+1)
        self.assertEqual(qa.select(q,[a,b,dict(a,clip_id="u010")],"both"),[a])

    def test_no_hints_in_request(self):
        for q in self.prompts:
            for mode in qa.MODES:
                raw,mapping = self.images[q["query_id"],mode]
                req = qa.make_request("Q",q,raw,mapping)
                self.assertEqual(req["prompt"],qa.PROMPT.format(text=q["text"],seconds=q["at_ms"]/1000))
                self.assertEqual(req["schema"]["properties"]["evidence_frames"]["items"]["enum"],list(mapping))
                serialized = json.dumps(req,ensure_ascii=False)
                for forbidden in (q["segment"],".png","frame_id","provisional","evidence.json","path","cases.jsonl"):
                    self.assertNotIn(forbidden,serialized)

    def test_no_references_in_runtime(self):
        original = qa.log.stream_rows
        def check(path,*args):
            self.assertIn(path.name,qa.FIXED)
            return original(path,*args)
        with patch.object(qa.log,"stream_rows",check):
            qa.load_inputs()
        with self.assertRaises(ValueError):
            qa.location("../bad")

    def test_invalid_evidence(self):
        for ids in (["F11"],["F01","F01"],[2],None):
            with self.assertRaises(ValueError):
                qa.validate(answer(evidence_frames=ids),["F01"])
        with self.assertRaises(ValueError):
            qa.validate(answer(category="confident"),["F01"])
        qa.validate(answer(category="unknown",evidence_frames=[],position=""),["F01"])

    def test_real_planning_resume_no_gpu(self):
        with tempfile.TemporaryDirectory(dir=qa.HERE/".local") as tmp:
            folder = Path(tmp)
            cfg = qa.log.digest(qa.config())
            j = qa.log.Journal(folder,cfg)
            work = qa.plan(j,self.prompts,self.images)
            self.assertEqual(len(j.tasks),60)
            self.assertEqual(len({qa.log.digest(s) for items in work.values() for _,s,_,_ in items}),54)
            fake = MockServer()
            # Exercise the exact on-disk journal, including an identical H/H+W pair.
            with patch("builtins.print"):
                qa.infer(j,fake,work["Q"][:2])
                j = qa.log.Journal(folder,cfg)
                work = qa.plan(j,self.prompts,self.images)
                qa.infer(j,fake,work["Q"][:2])
            self.assertEqual(fake.calls,1)
            self.assertEqual(Counter(v["state"] for v in j.tasks.values()),{"planned":58,"reused":1,"finished":1})
            self.assertEqual(j.result(work["Q"][1][0])["data"],answer())


if __name__=="__main__":
    unittest.main()
