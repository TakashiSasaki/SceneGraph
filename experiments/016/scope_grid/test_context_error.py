"""Exercise a real rejected call without requiring the complete run or a server."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import context_error as err
import rejection_case as case

sys.path.insert(0, str(case.HERE/"prefix"))
import audit
import diagnostic_proof as proof

sys.path.insert(0, str(case.HERE.parents[2]/"reproduce"))
import recheck_context as control


class TestContext(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = case.FOLDER
        cls.trial = SimpleNamespace(name=case.RUN, folder=cls.folder)
        cls.event = json.loads((cls.folder/"event.json").read_bytes())
        raw = cls.folder/case.ORIGIN
        cls.result = json.loads((raw/"output.json").read_bytes())["result"]
        cls.body = (raw/"response.bin").read_bytes()

    def test_failed_review_remains_incomplete(self):
        spec, _, info = case.verified()
        self.assertEqual([info[k] for k in ("prompt","limit","excess")], [8416,8192,224])
        self.assertEqual(spec["settings"]["max_tokens"], 4096)
        self.assertEqual({r["failure"]["task"] for r in self.event["downstream"]}, {case.TASK})
        self.assertEqual({r["outcome"] for r in self.event["downstream"]}, {"ok","incomplete"})
        self.assertEqual(control.decode(spec, 400, self.body)["nodes"], None)

    def test_unsupported_failures_are_not_silently_accepted(self):
        for values in (dict(code=500), dict(n_ctx=8416), dict(type="other"), dict(n_prompt_tokens=-1)):
            doc = json.loads(self.body)
            doc["error"].update(values)
            with self.assertRaises(ValueError):
                err.reason(case.packed(doc))
        for change in (dict(http_status=200), dict(text=""), dict(usage=None), dict(nodes=[])):
            with self.assertRaises(ValueError):
                err.validate(self.event, dict(self.result, **change), self.body)
        with self.assertRaises(ValueError):
            err.validate(self.event, self.result, self.body+b" ")
        for change in (dict(tokens=0), dict(source_ref="other"), dict(run="another"),
                       dict(request=""), dict(hit_limit=True)):
            with self.assertRaises(ValueError):
                err.rejection(self.trial, dict(self.event, **change))

    def test_no_generation_flag(self):
        # Supply the same event shape produced by stage_audit/replay.py after sealing.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root/"reports"/case.RUN
            repo.mkdir(parents=True)
            data = gzip.compress(case.packed(dict(self.event, reused_from=None))+b"\n")
            (repo/"events.jsonl.gz").write_bytes(data)
            receipt = dict(run=case.RUN, verified=True, hashes={"events.jsonl.gz":case.digest(data)},
                           tasks=1, stages={"review":1})
            (repo/"receipt.json").write_bytes(case.packed(receipt))
            with patch.object(audit,"HERE",root/"prefix"):
                row, = audit.source(self.trial)
            self.assertEqual((row["tokens"], row["chars"], row["finish"], row["flags"]), (None,0,None,{}))
            self.assertEqual(row["rejection"]["excess"], 224)
            for r in audit.summary([row]):
                self.assertEqual((r["calls"], r["flags"], r["tokens"]), (1,0,"NA"))

    def test_change_only_label_prefixes(self):
        spec, image, _ = case.verified()
        self.assertEqual(case.packed(control.design(spec,image))+b"\n", control.PLAN.read_bytes())
        self.assertEqual(control.variant(spec, "original"),spec)
        for key in control.RUNS:
            before = case.components(spec["prompt"])
            new = control.variant(deepcopy(spec), key)
            self.assertEqual(dict(new, prompt=spec["prompt"]), spec)
            after = case.components(new["prompt"])
            self.assertEqual((before[0],before[2],before[3]["edges"]),(after[0],after[2],after[3]["edges"]))
            for name, source, result in (("candidates",before[1],after[1]),("prior",before[3]["nodes"],after[3]["nodes"])):
                for prior, now in zip(source, result, strict=True):
                    label = prior["label"][:96] if key in (name,"both") else prior["label"]
                    self.assertEqual(dict(prior, label=label), now)

    def test_legacy_receipt_drift_is_not_allowed(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            src, receipt, history = (base/k for k in ("script.py","receipt.json","versions.json"))
            src.write_bytes(b"current")
            v1, v2 = case.digest(b"past"), case.digest(b"current")
            archived = dict(code={"script.py":v1}, inputs={"evidence":"stable"})
            current = dict(archived, code={"script.py":v2})
            receipt.write_bytes(case.packed(archived)+b"\n")
            manifest = dict(receipts={"receipt.json":proof.digest(receipt)},reader=proof.digest(proof.READER),
                            versions={"script.py":{"before":v1,"now":v2}})
            history.write_bytes(case.packed(manifest))
            with patch.object(proof, "BASE", base), patch.object(proof, "HISTORY", history):
                self.assertTrue(proof.source_matches(src,v1,receipt))
                proof.publish_result(receipt,case.packed(current),True)
                self.assertEqual(proof.digest(receipt),manifest["receipts"]["receipt.json"])
                for change in (dict(code={"script.py":"other"}),dict(inputs={})):
                    with self.assertRaises(ValueError):
                        proof.publish_result(receipt,case.packed(dict(current, **change)),False)
                src.write_bytes(b"future")
                self.assertFalse(proof.source_matches(src,v1,receipt))
                receipt.write_bytes(case.packed(current))
                with self.assertRaises(ValueError):
                    proof.publish_result(receipt,case.packed(current),True)

    def test_review_failure_in_repeated_inputs(self):
        # Exercise the production extractor against an isolated single-event ledger.
        import shutil
        sys.path.insert(0, str(case.HERE/"repeated_inputs"))
        import repeats
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            records, saved = root/"run", root/"reports"/case.RUN
            saved.mkdir(parents=True)
            server = records/"servers"/self.result["server"]
            server.mkdir(parents=True)
            (server/"start.json").write_bytes(case.packed({"cmd":["test","--port","8888"]}))
            (server/"props.json").write_bytes(case.packed({"media_marker":"test"}))
            shutil.copytree(case.FOLDER/case.ORIGIN, records/case.ORIGIN)
            e = dict(self.event, reused_from=None, state="finished")
            data = gzip.compress(case.packed(e)+b"\n")
            (saved/"events.jsonl.gz").write_bytes(data)
            config = dict(model="G",mock=False,weights={},code={},packages={})
            (records/"manifest.json").write_bytes(case.packed(dict(config=config)))
            attempt = dict(event="end",run_id=case.RUN,attempt_id=case.ATTEMPT,task_id=case.TASK,
                           request_sha256=e["request"],duration_s=e["seconds"],utc=e["utc"],outcome=e["outcome"])
            (records/"attempts.jsonl").write_bytes(case.packed(attempt)+b"\n")
            (records/"model.jsonl").write_bytes(case.packed({"environment":{"load_seconds":1}})+b"\n")
            info = dict(config=case.digest(config),verified=True,stages={"review":1},
                        pin={k:proof.digest(records/k) for k in ("attempts.jsonl","manifest.json")},
                        hashes={"events.jsonl.gz":case.digest(data)})
            (saved/"receipt.json").write_bytes(case.packed(info))
            t = SimpleNamespace(name=case.RUN,model="G",threshold=20,folder=records)
            with patch.object(repeats,"HERE",root/"repeated_inputs"):
                rows, _ = repeats.prepare(t,info["config"])
                self.assertEqual([r["outcome"] for r in rows],["http_error"])
                self.assertEqual(rows[0]["output"],case.digest([self.result["response_sha256"],
                                 "exceed_context_size_error",False,"http_error"]))
                synthetic_second = dict(rows[0],attempt="second")
                stats, index, _ = repeats.analyze([*rows,synthetic_second])
                self.assertEqual(len(index),1)
                for r in stats:
                    self.assertEqual((r["calls"],r["repeats"],r["repeated_ok"]), (2,1,0))
                (records/case.ORIGIN/"response.bin").write_bytes(b"other")
                with self.assertRaises(ValueError):
                    repeats.prepare(t,info["config"])

    def test_cpu_contents_and_conflicting_parents(self):
        spec, photo, _ = case.verified()
        plan = control.design(spec, photo)
        control.replay(control.BASE, spec, plan)
        self.assertEqual(self.body, (control.BASE/"original.bin").read_bytes())
        calls = json.loads((control.BASE/"results.json").read_bytes())["calls"]
        self.assertEqual([calls[k]["prompt"] for k in control.RUNS],[8416,7290,3455,2329])
        self.assertEqual([calls[k]["outcome"] for k in control.RUNS],["http_error","truncated","ok","ok"])
        self.assertEqual(calls["prior"]["prompt"]+calls["prior"]["tokens"],8192)
        content = [json.loads((control.BASE/(k+".bin")).read_bytes())["choices"][0]["message"]["content"]
                   for k in ("candidates","both")]
        self.assertEqual(content[0],content[1])
        graph = json.loads(content[0])
        earlier = case.components(spec["prompt"])[3]
        self.assertEqual(graph["edges"],earlier["edges"])
        self.assertEqual([n["id"] for n in graph["nodes"]],[n["id"] for n in earlier["nodes"]])
        self.assertEqual({e["subject_id"] for e in graph["edges"]},{"n113"})
        self.assertEqual({e["object_id"] for e in graph["edges"]},{"n48","n74","n110"})

    def test_new_receipt_pins_both_decoders(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            receipt = root/"proof.json"
            data = dict(code={"sample.py":"example"}, result=1)
            with patch.object(proof, "BASE", root):
                proof.publish_result(receipt, case.packed(data), True)
                proof.publish_result(receipt, case.packed(data), False)
                obj = json.loads(receipt.read_bytes())
                self.assertEqual(obj["context_reader"], proof.digest(proof.READER))
                self.assertEqual(obj["diagnostic_reader"], proof.digest(Path(proof.__file__)))
                with self.assertRaises(ValueError):
                    proof.publish_result(receipt, case.packed(dict(data, result=2)), False)


if __name__ == "__main__":
    unittest.main()
