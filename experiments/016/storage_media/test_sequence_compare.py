"""Exercise offline checks on mock outputs for all requests in an isolated journal."""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sequence_compare as compare
from test_sequence_qa import MockServer,answer,qa


class OfflineChecks(unittest.TestCase):
    def test_unknown_is_not_failure(self):
        ref = dict(query_id="s",at_ms=1,text="?",provisional_status="unknown",provisional_answer="?",
                   head_evidence=["h"],optional_wrist_evidence=["w"])
        mapping = {"F01":dict(frame_id="h",camera_id="head")}
        task = dict(task_id="a",state="finished",outcome="ok",selected_attempt_id="test")
        a = compare.row("Q","head",ref,mapping,task,answer())
        self.assertEqual(a["flags"],["unknown_to_visible"])
        mapping["F02"] = dict(frame_id="w",camera_id="right")
        b = compare.row("Q","both",ref,mapping,task,
                        answer(category="unknown",position="",evidence_frames=["F02"]))
        s = compare.summarize([a,b])
        self.assertEqual(s["paired"]["Q"]["to_candidate"],["s"])
        self.assertEqual(s["paired"]["Q"]["wrist_cited"],1)
        failed = compare.row("Q","both",ref,mapping,dict(task,outcome="invalid"),None)
        s = compare.summarize([a,failed])
        self.assertEqual(s["paired"]["Q"]["valid"],0)
        self.assertEqual(s["conditions"]["Q-both"]["matrix"]["unknown"]["missing"],1)
        with self.assertRaises(ValueError):
            compare.row("Q","both",ref,{"F01":mapping["F01"]},task,answer())

    def test_mock_to_report(self):
        with tempfile.TemporaryDirectory(dir=qa.HERE/".local") as tmp:
            folder = Path(tmp)/"runs"/"mock"
            cfg = qa.config()
            qa.log.write(folder/"config.json",cfg)
            j = qa.log.Journal(folder,qa.log.digest(cfg))
            prompts,frames = qa.load_inputs()
            work = qa.plan(j,prompts,qa.sheets(prompts,frames))
            with self.assertRaisesRegex(ValueError,"unfinished journal"):
                compare.collect(folder)
            fake = MockServer()
            with patch("builtins.print"):
                for model in qa.MODELS:
                    qa.infer(j,fake,work[model])
            self.assertEqual(fake.calls,54)
            original = qa.log.sha(folder/"tasks.jsonl")
            # Redirect only the output destination. The frozen references stay in place.
            with (patch.object(qa,"RUNS",folder.parent),
                  patch.object(compare,"OUTPUT",Path(tmp)/"reports")):
                report = compare.compare("mock")
            rows = list(qa.log.stream_rows(report/"outputs.jsonl"))
            self.assertEqual(qa.log.sha(folder/"tasks.jsonl"),original)
            s = qa.log.read(report/"summary.json")
            self.assertEqual(len(rows),60)
            for model in qa.MODELS:
                self.assertEqual(s["paired"][model]["distinct_inputs"],12)
                self.assertEqual(s["paired"][model]["identical_inputs"],3)
                d = s["conditions"][model+"-both"]
                self.assertEqual(d["valid"],15)
                self.assertEqual(d["flags"]["unknown_to_visible"],5)
                self.assertEqual(d["reused"],3)
            page = (report/"comparison.md").read_text(encoding="utf8")
            self.assertIn("u05-q03",page)
            self.assertIn("AIの未確認",page)


if __name__=="__main__":
    unittest.main()
