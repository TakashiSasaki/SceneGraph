"""CPU study of matching, phase separation, failure isolation and journal replay."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sequence_followup as study
import followup_compare
from sequence_followup import qa,log


class LocalServer:
    def __init__(self,fail=False):
        self.fail = fail
        self.calls = []

    def call(self,folder,spec,raw,stage):
        self.calls.append(stage)
        if spec["image_sha256"]!=log.digest(raw):
            raise AssertionError("unexpected input")
        if stage=="record":
            if self.fail:
                return {"_outcome":"truncated","text":"incomplete"}
            result = {"text":"現時点では分かりません。"}
        else:
            result = {"data":{"category":"unknown","evidence_frames":["F01"],"position":""}}
            result["text"] = json.dumps(result["data"])
        log.write(folder/"response.bin",{"choices":[{"message":{"content":result["text"]}}]})
        result["response_sha256"] = log.sha(folder/"response.bin")
        return result


class Followup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.questions,cls.images = study.matched_inputs()

    def test_no_hint_in_text_or_schema(self):
        self.assertEqual(len(self.images),30)
        for q in self.questions:
            for mode in qa.MODES:
                raw,codes = self.images[q["query_id"],mode]
                req = study.request_a("G",q,raw)
                self.assertIsNone(req["schema"])
                self.assertIn(q["text"],req["prompt"])
                for s in qa.STATUS+[q["segment"],"category","evidence_frames","position","分類"]:
                    self.assertNotIn(s,req["prompt"])
                source = '候補は「棚」です。\n"引用"'
                follow = study.request_b("G",q,raw,codes,source)
                self.assertEqual(follow["image_sha256"],req["image_sha256"])
                self.assertIn(json.dumps(source,ensure_ascii=False),follow["prompt"])
                self.assertNotIn("answer",follow["schema"]["properties"])
                self.assertEqual(follow["settings"],req["settings"])
                with self.assertRaises(ValueError):
                    study.request_b("G",q,raw,codes," ")

    def test_failure_blocks_review(self):
        with tempfile.TemporaryDirectory(dir=qa.HERE/".local") as tmp:
            j = log.Journal(Path(tmp),log.digest(study.cfg()))
            jobs = study.plan_a(j,self.questions,self.images)["Q"][:1]
            with self.assertRaises(ValueError):
                study.plan_b(j,"Q",jobs)
            mock = LocalServer(True)
            with patch("builtins.print"):
                study.process(j,mock,"Q",jobs)
            self.assertEqual(mock.calls,["record"])
            self.assertEqual(j.tasks["CHECK-Q-head/u01-q01"]["state"],"upstream_failed")

    def test_independent_and_matching(self):
        with self.assertRaises(ValueError):
            study.location(study.SOURCE)
        with self.assertRaises(ValueError):
            study.location("../../outside")
        with tempfile.TemporaryDirectory(dir=qa.HERE/".local") as tmp:
            j = log.Journal(Path(tmp),log.digest(study.cfg()))
            jobs = study.plan_a(j,self.questions,self.images)
            self.assertEqual(len(j.tasks),60)
            servers = {}
            for model in qa.MODELS:
                servers[model] = LocalServer()
                with patch("builtins.print"):
                    study.process(j,servers[model],model,jobs[model])
                self.assertEqual(servers[model].calls,["record"]*27+["classify"]*27)
            state = j.snapshot()
            self.assertEqual(state["states"],{"finished":108,"reused":12})
            for tid,t in j.tasks.items():
                if tid.startswith("CHECK-"):
                    parent, = t["parent_task_ids"]
                    self.assertEqual(t["meta"]["answer_sha256"],log.digest(j.result(parent)["text"].encode()))
                    self.assertEqual(t["meta"]["panel_sha256"],j.tasks[parent]["meta"]["panel_sha256"])
            again = log.Journal(Path(tmp),log.digest(study.cfg()))
            with patch("builtins.print"):
                study.process(again,servers["Q"],"Q",jobs["Q"])
            self.assertEqual(len(servers["Q"].calls),54)
            self.assertEqual(again.snapshot()["attempts"],108)
            log.write(Path(tmp)/"config.json",study.cfg())
            with (patch.object(followup_compare,"BASE",Path(tmp)/"test-output"),
                  patch.object(study,"location",return_value=Path(tmp))):
                report = followup_compare.compare(Path(tmp).name)
            summary = log.read(report/"summary.json")
            self.assertEqual(summary["distinct"]["completed"],54)
            self.assertEqual(summary["distinct"]["answer_only_status"],0)
            self.assertEqual(summary["conditions"]["G-head"]["same_status"],5)
            self.assertEqual(summary["paired"]["Q"]["count"],12)


if __name__=="__main__":
    unittest.main()
