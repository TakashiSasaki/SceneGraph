"""CPU tests use temporary plans only. No live locks or model calls."""
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import acquire as a
import nested_run as runner
from nested_run import rec,HERE


class Test(unittest.TestCase):
    def test_inputs(self):
        manifest=runner.checked()
        samples=a.rows(HERE/"sample_frames.jsonl")
        self.assertEqual(manifest,[{k:x[k] for k in runner.FIELDS} for x in samples])
        self.assertEqual(a.sha(HERE/"verification.json"),"4799375dcbc5147cdad2b73b3fc6243534cc83b3bc6263e6ddf074e02dbe518c")
        self.assertRaises(ValueError,runner.run,["D","G"])

    def test_queries(self):
        path=HERE/"queries.jsonl"
        self.assertEqual(a.sha(path),"cfd949dfb3cc0aa12c9af825f6458fa6be56f1063f4d3256d213454b7bd86272")
        questions=a.rows(path)
        self.assertEqual(len(set(q["id"] for q in questions)),12)
        samples={x["frame_id"]:x for x in runner.checked()}
        concepts={}
        cases={"visible":"visible_frames","parent_only":"parent_frames","unknown":"context_frames"}
        for clip in ("n01","n02","n03"):
            self.assertEqual(Counter(q["status"] for q in questions if q["clip_id"]==clip),
                             {"visible":2,"parent_only":1,"unknown":1})
        for q in questions:
            self.assertNotEqual(q["text"],q["alternate"])
            self.assertTrue(q["english"] and q["cues_en"])
            key=q["name_ja"],q["name_en"],q["cues_en"]
            self.assertEqual(concepts.setdefault(q["name_ja"],key),key)
            self.assertTrue(any(r["clip_id"]==q["clip_id"] and r["t_ms"]==q["cutoff_ms"] for r in samples.values()))
            for field in cases.values():
                self.assertEqual(bool(q[field]),field==cases[q["status"]])
                for k in q[field]:
                    self.assertEqual(samples[k]["clip_id"],q["clip_id"])
                    self.assertLessEqual(samples[k]["t_ms"],q["cutoff_ms"])
        self.assertEqual(len(concepts),6)
        available=[q for q in questions if q["status"]!="unknown"]
        # This known shortcut invalidates an interpretation as independent retrieval accuracy.
        self.assertEqual(len(available),9)
        self.assertTrue(all(q["cutoff_ms"]==max(samples[k]["t_ms"] for k in q[cases[q["status"]]])
                            for q in available))

    def test_isolated_plan(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            root=Path(tmp)
            class Scope(runner.Paths):
                def __truediv__(self,name):
                    return root/"runs" if name=="runs" else super().__truediv__(name)
            with patch.object(runner,"Paths",Scope),patch.object(rec,"lock",lambda *_:nullcontext()), \
                    patch.object(rec,"monitor",lambda *_:nullcontext()),patch.object(rec,"check_model_files",lambda:{}), \
                    patch.object(rec,"Detector",side_effect=AssertionError),patch.object(rec.v,"Server",side_effect=AssertionError):
                runner.run(["prepare"])
            folder=root/"runs"/runner.NAME
            planned=a.rows(folder/"tasks.jsonl")
            self.assertEqual(len(planned),630)
            self.assertTrue(all(x["state"]=="planned" for x in planned))
            self.assertEqual(rec.read(folder/"manifest.json")["config"]["sources"],runner.checked())
            self.assertFalse((folder/"attempts.jsonl").exists())


if __name__=="__main__":
    unittest.main()
