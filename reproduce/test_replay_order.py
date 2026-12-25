"""Tests for the offline derivation of input bytes used in a field-order trial."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import replay_order as replay


class Derivation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.task = "fields/link/Q/P/image/a+b"
        self.ticket = dict(task_id=self.task)
        self.cfg = dict(images=[])
        self.key = "a" * 32
        self.folder = self.root / "raw" / self.key[:2] / self.key
        self.folder.mkdir(parents=True)
        self.rows = [dict(path=f"raw/{self.key[:2]}/{self.key}/{k}", attempt_id=self.key, task_id=self.task,
                          sha256=replay.digest(b), size=len(b))
                     for k, b in (("wire.bin", b"request"), ("crop.jpg", b"crop"), ("response.bin", b"reply"))]

    def recover(self, crop=b"crop", wire=b"request"):
        with patch.object(replay.original, "RUN", self.root), \
             patch.object(replay.plan, "stream_rows", return_value=self.rows), \
             patch.object(replay.original, "material", return_value=({}, crop, wire)):
            replay.restore_inputs(self.cfg, [self.ticket], {self.task})

    def test_repeat_keeps_existing_bytes_and_does_not_create_a_reply(self):
        self.recover()
        times = {p.name: p.stat().st_mtime_ns for p in self.folder.iterdir()}
        self.assertEqual(set(times), {"wire.bin", "crop.jpg"})
        self.recover()
        self.assertEqual(times, {p.name: p.stat().st_mtime_ns for p in self.folder.iterdir()})
        self.assertEqual((self.folder/"wire.bin").read_bytes(), b"request")
        self.assertEqual((self.folder/"crop.jpg").read_bytes(), b"crop")

    def test_same_size_different_bytes(self):
        with self.assertRaisesRegex(ValueError, "recorded digest"):
            self.recover(wire=b"changed")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_no_overwriting(self):
        path = self.folder / "wire.bin"
        path.write_bytes(b"existing")
        with self.assertRaisesRegex(ValueError, "existing input"):
            self.recover()
        self.assertEqual(path.read_bytes(), b"existing")

    def test_noncanonical_path_and_output_are_rejected(self):
        for bad in ("../wire.bin", f"raw/ab/{self.key}/crop.jpg",
                    f"raw/aa/{self.key}/output.json", f"raw/aa/{self.key}/response.bin"):
            with self.subTest(path=bad), self.assertRaisesRegex(ValueError, "derived path"):
                replay.material_path(self.root, dict(self.rows[0], path=bad))

    def test_wrong_assembly_hash(self):
        with patch.object(replay.original, "compute", return_value=({}, [{}])), \
             patch.object(replay, "read", return_value=dict(scores={}, cells=1, requests=1, graph_sha256="0"*64)):
            with self.assertRaisesRegex(ValueError, "reassembly differs"):
                replay.graph_check("main", None, {}, {"task": {}}, {"task"})


if __name__ == "__main__":
    unittest.main()
