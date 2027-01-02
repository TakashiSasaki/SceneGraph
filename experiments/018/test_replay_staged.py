"""Verify frozen linkage and failure handling using the published K2/K4 graphs only."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import replay_staged as r


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        q = r.script_jobs()
        group = r.stage.sources(q, 1363, r.stage.inventory())
        _, _, path = next(r.stage.plan(q, 1363))
        cls.path = r.ROOT / path
        cls.refs = json.loads(gzip.decompress((cls.path / "sources.json.gz").read_bytes()))
        cls.frames = [f for f in r.assess.stream_rows(r.EXP / "tum_frames.jsonl")
                      if f["clip_id"] == path.parts[-3]]
        cls.questions = [v for v in r.assess.stream_rows(r.EXP / "queries/tum.jsonl")
                         if v["segment"] == path.parts[-3]]
        cls.data = r.graphs(group, path.parent.name, r.inputs(), cls.refs,
                            {f["frame_id"]: f["t_ms"] for f in cls.frames})

    def test_k4_uses_separate_inference(self):
        self.assertEqual(len(self.data[True]), 89)
        self.assertEqual(self.data[True].keys(), self.data[False].keys())
        for fid, before in self.data[False].items():
            after = self.data[True][fid]
            self.assertEqual(after["sha256"], before["sha256"])
            self.assertNotEqual(after["run_id"], before["run_id"])
            self.assertNotEqual(after["source_ref"], before["source_ref"])
        self.assertEqual(30, r.replay(self.path, self.data, self.frames, self.questions))

    def test_response_clock_and_provenance(self):
        fid, p = next(iter(self.data[True].items()))
        ref = self.refs["True"][fid]
        raw = dict(p, source_ref=p["source_ref"].split("/", 3)[3])
        args = p["run_id"], p["condition"], p["t_ms"], p["sha256"]
        self.assertEqual(p, r.linked(raw, ref, *args))
        for edit in (dict(t_ms=p["t_ms"] + 1), dict(sha256="0" * 64), dict(source_ref="raw/../output.json")):
            with self.assertRaises(ValueError):
                r.linked({**raw, **edit}, ref, *args)
        with self.assertRaises(ValueError):
            r.linked(raw, self.refs["False"][fid], *args)
        with self.assertRaises(ValueError):
            r.linked(dict(raw, outcome="invalid", nodes=[{}]), ref[:3] + ["invalid"], *args)

    def test_changed_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / self.path.name
            dst.mkdir()
            for name in ("metrics.tsv", "last_ms.tsv", "answers.json.gz", "repeat.tsv"):
                (dst / name).write_bytes((self.path / name).read_bytes())
            for name in ("last_ms.tsv", "repeat.tsv", "answers.json.gz"):
                path = dst / name
                original = path.read_bytes()
                path.write_bytes(gzip.compress(b"{}") if name.endswith(".gz") else b"other")
                with self.assertRaises(ValueError):
                    r.replay(dst, self.data, self.frames, self.questions)
                path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
