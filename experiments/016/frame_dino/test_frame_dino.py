"""CPU only. Borrow old boxes' real raw arrays as mock responses, never creating a detector."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run_dino as w
import schedule_dino as sched
import verify_dino as v

KEY = "ego", w.BOX, "shuffle"


class OldResponses:
    """Replay matching bytes in a disposable test journal. It is never a K4 measurement."""
    def __init__(self):
        self.environment = dict(asset=w.read(w.d.ASSETS), mock=True)
        self.calls = []
        self.data = {}
        folder = w.EXP/"runs/box-k2-v1"
        for row in w.stream_rows(folder/"artifacts.jsonl"):
            if row["kind"] == "raw" and row["task_id"].startswith("D/"):
                path = folder/row["path"]
                spec = w.read(path.with_name("input.json"))
                self.data[spec["image_sha256"],spec["query"]] = path

    def predict(self, data, query, path):
        key = w.digest(data), query
        self.calls.append(key)
        src = self.data[key]
        w.write(path, src.read_bytes())
        return w.read(src.with_name("output.json"))["result"]


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real, selection = w.partition(*KEY)
        cls.rows = selection[:2]
        cls.images = list(w.packets(w.s.video(*KEY[:2]), cls.rows))
        cls.engine = OldResponses()

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory(dir=w.HERE))).resolve()
        self.folder = root/self.real.name
        stack.enter_context(patch.object(w, "RUNS", root))
        stack.enter_context(patch.object(v, "RUNS", root))
        self.cfg = w.settings(*KEY, self.rows)
        self.engine.calls.clear()

    def create(self):
        return w.register(self.folder, self.cfg)

    def finish(self):
        journal = self.create()
        w.process(journal, self.images, lambda:self.engine)
        w.export(journal, self.cfg)
        return journal

    def audit(self, **kwargs):
        with patch.object(w, "partition", return_value=(self.folder, self.rows)):
            return v.audit(*KEY, **kwargs)

    def test_schedule(self):
        with patch.object(w, "RUNS", self.real.parent):
            for file, content in sched.design().items():
                self.assertEqual(content, (w.PLAN/file).read_bytes())
        self.assertEqual(w.location("ego", w.BOX, "equal").name, "box-gap-v1")
        self.assertEqual(w.location("ego", w.BOX, "k2").name, "box-k2-v1")
        self.assertEqual(w.location("tum", "freiburg1_desk", "k2").name, "tum-k2-v1")
        with self.assertRaisesRegex(ValueError, "verify only"):
            w.run("prepare", "ego", w.BOX, "k2")

    def test_raw_and_order(self):
        journal = self.finish()
        records, receipt = self.audit()
        self.assertEqual(receipt["arrays"], 10)
        self.assertEqual(list(records), [r["frame_id"] for r in self.rows])
        self.assertTrue(all(not t["cacheable"] for t in journal.tasks.values()))
        self.assertEqual(self.engine.calls, [(x["sha256"], q) for x in self.rows for q in w.r.VOCAB])
        self.assertEqual(records[self.rows[0]["frame_id"]]["R2-geo"]["nodes"],
                         records[self.rows[0]["frame_id"]]["R2-D"]["nodes"])
        # Swap first two calls in the attempt log while preserving each start/end pair.
        p = self.folder/"attempts.jsonl"
        hist = list(w.stream_rows(p))
        w.write(p, w.lines(hist[2:4]+hist[:2]+hist[4:]))
        with self.assertRaisesRegex(ValueError, "submission order"):
            self.audit(deep=False)

    def test_resume(self):
        j = self.create()
        w.process(j, self.images[:1], lambda:self.engine)
        w.export(j, self.cfg)
        self.assertEqual(self.audit(deep=False, partial=True)[1]["records"], 2)
        with self.assertRaisesRegex(ValueError, "missing records"):
            self.audit(deep=False)
        j = self.finish()
        self.assertEqual(len(self.engine.calls), 10)
        self.assertEqual(len(j.done), 14)
        self.assertEqual(self.audit(deep=False)[1]["records"], 4)

    def test_interrupt(self):
        j = self.create()
        with patch.object(self.engine, "predict", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                w.process(j, self.images, lambda:self.engine)
        j = self.finish()
        self.assertEqual(len(j.done), 15)
        self.assertEqual(self.audit(deep=False)[1]["attempts"], 11)

    def test_failure_is_not_empty(self):
        j = self.create()
        with patch.object(self.engine, "predict", side_effect=ValueError("bad array")):
            w.process(j, self.images, lambda:self.engine)
        w.export(j, self.cfg)
        records, summary = self.audit(deep=False)
        self.assertEqual(summary["failed_queries"], 10)
        self.assertTrue(all(z["outcome"] == "upstream_failed" and z["source_ref"] is None
                            for pair in records.values() for z in pair.values()))

    def test_tamper(self):
        j = self.finish()
        p = self.folder/"predictions.jsonl"
        source = p.read_bytes()
        w.write(p, source+source)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.audit(deep=False)
        w.write(p, source)
        raw = next(x for x in j.artifacts.values() if x["kind"] == "raw")
        w.write(self.folder/raw["path"], b"altered")
        with self.assertRaisesRegex(ValueError, "bad file"):
            self.audit(deep=False)
        with self.assertRaisesRegex(ValueError, "corrupt output"):
            self.create()

    def test_mixed_inputs(self):
        j = self.create()
        with self.assertRaisesRegex(ValueError, "wrong frame bytes"):
            w.process(j, [(self.images[0][0], self.images[1][1])], lambda:self.engine)
        with self.assertRaisesRegex(ValueError, "run changed"):
            w.register(self.folder, dict(self.cfg, selection="rest"))

    def test_unstored_pixels(self):
        for ds, name in (("tum", "freiburg1_desk"), ("ego", next(clip for ds,clip in w.s.groups()
                                                            if ds=="ego" and clip!=w.BOX))):
            for part in ("equal", "rest"):
                row = w.s.choose(ds, name, part)[0]
                self.assertIsNone(row["path"])
                (meta, raw), = w.packets(w.s.video(ds, name), [row])
                self.assertEqual(meta["sha256"], w.digest(raw))


if __name__ == "__main__":
    unittest.main()
