import json
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import order_plan as p
import send_order as send
import results
import vision
from sg_log import Journal


class TestWire(unittest.TestCase):
    def test_permutation(self):
        for stage, schema in (("joint", vision.detection("Q", True)[1]), ("P", vision.obj(edges=vision.edges(["A", "B"]))),
                              ("F", vision.obj(edges=vision.edges(["n1", "n2", "n3"]))),
                              ("text", vision.obj(edges=vision.edges(["n1", "n2"], True)))):
            spec = vision.request("Q", "関係", b"img", schema)
            before = send.request_bytes(spec, b"img")
            for arm in p.VARIANTS.get(stage, ("fields",)):
                after = send.permutation(before, stage, arm)
                root = json.loads(after)["response_format"]["json_schema"]["schema"]["properties"]
                self.assertEqual(json.loads(before), json.loads(after))
                self.assertEqual(next(iter(root)), "nodes" if arm in ("root", "both") else "edges")
                self.assertEqual(next(iter(root["edges"]["items"]["properties"])),
                                 "object_id" if arm == "root" else "subject_id")
                with self.assertRaises(ValueError):
                    send.permutation(after, stage, arm)
        with self.assertRaises(ValueError):
            send.permutation(before, "text", "root")

    def test_attempt_replay_cache_and_tamper(self):
        image = b"sample"
        req = vision.request("G", "report", image, vision.obj(edges=vision.edges(["A", "B"])))
        before = send.request_bytes(req, image)
        wire = send.permutation(before, "P", "fields")
        info = dict(variant="fields", original_sha256=p.digest(before), wire_sha256=p.digest(wire), size=len(wire))
        spec = dict(req, transport=info)
        calls = []
        def post(url, **kw):
            calls.append(kw["data"])
            msg = '{"edges":[{"subject_id":"A","predicate":"on","object_id":"B"}]}'
            obj = {"choices":[{"message":{"content":msg}, "finish_reason":"stop"}]}
            return SimpleNamespace(ok=True, request=SimpleNamespace(body=kw["data"]), status_code=200,
                                   content=p.packed(obj), json=lambda:obj)
        with TemporaryDirectory() as tmp, patch.object(results, "RUN", Path(tmp).resolve()):
            root = results.RUN
            server = vision.Server("G", root)
            server.url = "http://localhost.invalid"
            server.client.post = post
            log = Journal(root, "fp")
            for tid in ("1", "2", "1"):
                log.plan(tid, "A-OG-PG", "P", "image")
                log.execute(tid, spec, lambda f: send.send(server, f, spec, image, wire, "P"))
            self.assertEqual(log.tasks["1"]["outcome"], "ok", next(iter(log.done.values())).get("error"))
            self.assertEqual(calls, [wire])
            self.assertEqual(log.tasks["2"]["reused_from"], "1")
            log = Journal(root, "fp")
            a = next(iter(log.done.values()))
            reply, order = results.verify_attempt(a, spec, image, wire, "P", "fp", log.artifacts)
            self.assertEqual(order["first"], {"subject_id": 1})
            (root/a["log_ref"]/"wire.bin").write_bytes(before)
            with self.assertRaisesRegex(ValueError, "archived"):
                results.verify_attempt(a, spec, image, wire, "P", "fp", log.artifacts)
            server.client.close()

    def test_missing_is_not_malformed_or_empty(self):
        gt = dict(id="x", group="holding", predicate="holding",
                  subject=dict(label="person", bbox=[0,0,1,1]), object=dict(label="dog", bbox=[0,0,1,1]))
        graph = dict(edges=[], failed=["t"], issues=[dict(task_id="t", reason="missing")])
        row = results.score(gt, graph, [])
        self.assertFalse(row["empty"])
        self.assertEqual((row["issues"], row["missing"], row["hit"]), ({}, 1, False))


class IdentityExperiment(unittest.TestCase):
    def test_reassemble_1760_with_previous_responses(self):
        s = p.source()
        class Original:
            def __getitem__(self, key):
                value = s.result(key.split("/", 1)[1], True)
                return (value, value)
        expected = 0
        for phase in p.PHASES:
            summary, rows = results.compute(s, phase, Original())
            self.assertTrue(all(x["base"] == x["first"] == x["selected"] for x in summary.values()))
            for r in rows:
                base = s.result("graph/"+r["condition"]+"/"+r["image"], True)
                self.assertEqual(base, r["first"]["graph"])
                self.assertEqual(base, r["selected"]["graph"])
            expected += len(rows)
        self.assertEqual(expected, 1760)


if __name__ == "__main__":
    unittest.main()
