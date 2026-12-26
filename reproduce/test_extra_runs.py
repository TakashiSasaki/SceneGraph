"""Small tests without release downloads, inference, or external packages."""
import base64
import csv
import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest

import extra_runs as x


class Diagnostics(unittest.TestCase):
    def test_counts_and_compact_lookup(self):
        data = gzip.decompress((x.TABLES/"attempts.tsv.gz").read_bytes())
        rows = list(csv.DictReader(io.StringIO(data.decode()), delimiter="\t"))
        self.assertEqual(len(rows), 1538)
        self.assertEqual(len(set(r["attempt_id"] for r in rows)), 1538)
        self.assertEqual(x.Counter(r["outcome"] for r in rows), {"ok":1496,"invalid":15,"truncated":27})
        self.assertEqual({r["image_sha256"] for r in rows}, x.images().keys())
        self.assertEqual(x.counts(rows), (x.TABLES/"conditions.tsv").read_bytes())
        self.assertEqual(len(x.counts(rows).splitlines()), 64)
        for r in rows:
            aid = r["attempt_id"]
            self.assertTrue(r["output_path"].endswith("/raw/" + aid[:2] + "/" + aid + "/output.json"))

    def test_narrow_recipe_and_file_permissions(self):
        prefix = "experiments/015/diagnostics/gold/gold-dev40-v1/"
        for f in ("recipe/vision.py", "recipe/coverage_plan/ledger.py", "summary.json"):
            self.assertEqual(x.destination(x.ROOT, prefix + f), x.ROOT / (prefix + f))
        for f in ("recipe/local.py", "../summary.json", "recipe/v.py.json",
                  "anything.log", "bad.exe", "raw/01/" + "0"*32 + "/input.json"):
            with self.assertRaises(ValueError):
                x.destination(x.ROOT, prefix + f)
        for f in ("experiments/016/photo_order/.local/photo-order-v1/recipe/vision.py",
                  "experiments/015/diagnostics/blank/blank-v11/manifest.json",
                  ".local/data/household016/sources/YCB_LICENSE.txt.bak"):
            with self.assertRaises(ValueError):
                x.destination(x.ROOT, f)

    def test_image_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            part = {"type":"image_url", "image_url":{"url":"data:image/jpeg;base64," +
                                                      base64.b64encode(b"pixels").decode()}}
            payload = {"messages":[{"content":[part]}]}
            body = json.dumps(payload, indent=1).encode()
            info = dict(wire_bytes=len(body), wire_sha256=x.digest(body),
                        canonical_sha256=x.fingerprint(payload), prepared_body_sha256=x.digest(body))
            (folder/"wire.json").write_text(json.dumps(info), encoding="utf8")
            (folder/"wire.bin").write_bytes(body)
            req = dict(transport=info, image_sha256=x.digest(b"pixels"))
            result = dict(payload_sha256=x.fingerprint(payload))
            x.check_body(folder, req, result)
            with self.assertRaises(ValueError):
                x.check_body(folder, dict(req, image_sha256=x.digest(b"different")), result)
            (folder/"wire.bin").write_bytes(body+b" ")
            with self.assertRaises(ValueError):
                x.check_body(folder, req, result)

    def test_graph_export(self):
        task = dict(unit_id="x", task_id="t", condition_id="c", outcome="invalid")
        req = dict(image_sha256="hash")
        row = dict(id="x", task_id="t", condition="c", sha256="hash", outcome="invalid",
                   nodes=[], edges=[], source_ref="a")
        x.check_export(row, task, req, {}, "a")
        for change in ({"outcome":"ok"}, {"source_ref":"b"}, {"nodes":[1]}):
            with self.assertRaises(ValueError):
                x.check_export(row | change, task, req, {}, "a")

    def test_missing_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            record = dict(schema_version=1, run_id=folder.name, event_seq=1, task_id="a",
                          config_sha256="token", parent_task_ids=[], state="planned")
            (folder/"tasks.jsonl").write_text(json.dumps(record)+"\n", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "states"):
                x.tasks(folder, "token", 1)
            with self.assertRaisesRegex(ValueError, "registration"):
                x.tasks(folder, "different", 1)


if __name__ == "__main__":
    unittest.main()
