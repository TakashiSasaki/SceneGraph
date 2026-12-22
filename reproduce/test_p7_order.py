"""Exercise the P7 order transport with scripted replies and verify exact wire bytes."""
from contextlib import contextmanager, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import p7_order as experiment
import p7_order_report as review
from p7_order import ARMS, log, p7


class TestOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls, cls.refs, cls.parent = experiment.design()

    def test_matrix(self):
        self.assertEqual(log.read(experiment.PLAN), [x[0] for x in self.calls.values()])
        self.assertEqual(len(self.calls), 96)
        for k, (meta, spec, raw, _) in self.calls.items():
            original, sent = experiment.wire(spec, raw, meta["arm"])
            source = self.parent[meta["source"]][0]
            self.assertEqual(source["payload"], log.digest(original))
            self.assertEqual(meta["payload"], log.digest(sent))
            self.assertEqual(json.loads(original), json.loads(sent))
            self.assertEqual(sent == original, meta["arm"] == "baseline")
            props = json.loads(sent)["response_format"]["json_schema"]["schema"]["properties"]
            first = "nodes" if meta["arm"] in ("root", "both") else "edges"
            self.assertEqual(next(iter(props)), first)
            name = "subject_id" if meta["arm"] in ("fields", "both") else "object_id"
            self.assertEqual(next(iter(props["edges"]["items"]["properties"])), name)

    def test_record_and_replay(self):
        jobs = {k: v for k, v in self.calls.items() if k.startswith("G/single-inner/local/")}
        self.assertEqual(len(jobs), len(ARMS))
        expected = {x[0]["payload"] for x in jobs.values()}

        @contextmanager
        def archive(model, folder, threads):
            srv = p7.st.v.Server(model, folder)
            srv.url = "http://127.0.0.1:0"

            def post(url, data, **params):
                expected.remove(log.digest(data))
                props = json.loads(data)["response_format"]["json_schema"]["schema"]["properties"]
                fields = props["edges"]["items"]["properties"]
                relation = dict(subject_id=p7.TARGET, predicate="inside", object_id=p7.PARENT)
                g = dict(nodes=[dict(id=p7.TARGET, label="bottle", kind="item"),
                                dict(id=p7.PARENT, label="bin", kind="container")],
                         edges=[{k: relation[k] for k in fields}])
                text = json.dumps({k: g[k] for k in props})
                obj = dict(usage={}, choices=[dict(message=dict(content=text), finish_reason="stop")])
                return SimpleNamespace(ok=True, request=SimpleNamespace(body=data), status_code=200,
                                       json=lambda: obj, content=log.packed(obj))
            srv.client.post = post
            try:
                yield srv
            finally:
                srv.client.close()

        with TemporaryDirectory() as d:
            folder = Path(d).resolve()
            cfg = experiment.config(self.calls, 4)
            with patch.object(experiment, "server", archive), redirect_stdout(io.StringIO()):
                for _ in range(2):
                    j = p7.prepare(folder, jobs, cfg)
                    experiment.infer(j, jobs, 4)
            self.assertFalse(expected)
            report = experiment.evaluate(folder, jobs, self.refs, cfg)
            for row in report["rows"]:
                self.assertTrue(row["result"]["unique"])
                self.assertEqual(row["observed"]["subjects"], int(row["arm"] in ("fields", "both")))
            result = review.reports(folder, jobs, report)
            lines = result["trials.tsv"].decode("ascii").splitlines()
            self.assertEqual(len(lines), 5)
            keys = lines[0].split("\t")
            for line in lines[1:]:
                fields = dict(zip(keys, line.split("\t"), strict=True))
                self.assertEqual(fields["root_match"], "1")
                self.assertEqual(fields["fields_match"], "1")
                self.assertEqual(fields["unique"], "1")
            page = result["review.html"].decode()
            self.assertEqual(page.count('<article class="success">'), 4)
            self.assertNotIn("<script", page)
            next((folder/"raw").glob("*/*/wire.bin")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                experiment.evaluate(folder, jobs, self.refs, cfg)


if __name__ == "__main__":
    unittest.main()
