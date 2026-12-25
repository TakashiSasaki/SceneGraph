"""Verify the archived baseline, output isolation and the publisher's prefix checks."""
from contextlib import nullcontext, redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import first_retry_archive as archive
import replay_first_retry as trial
from test_probe import MockServer

p, replay = trial.probe, trial.replay


class ArchivedFirst(unittest.TestCase):
    def test_prefix_stops_before_other_frames(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "tasks.jsonl"
            end = b'{"task_id":"R1-G-staged-local/a","state":"finished"}\n'
            f.write_bytes(end + b'incomplete next line')
            self.assertEqual(archive.prefix(f, "a"), end)
            with self.assertRaisesRegex(ValueError, "unfinished"):
                archive.prefix(f, "b")

    def test_changed_snapshot_is_never_replaced(self):
        with TemporaryDirectory() as tmp, patch.object(archive, "COPY", Path(tmp).resolve()):
            path = archive.COPY / "run/tasks.jsonl"
            first = archive.seal(path, b"one")
            self.assertEqual(first, archive.seal(path, b"one"))
            with self.assertRaisesRegex(ValueError, "changed snapshot"):
                archive.seal(path, b"two")
            self.assertEqual(path.read_bytes(), b"one")

    def test_reject_mixed_paths(self):
        for label in ("a/b", "../", ":x", "", "a" * 33):
            with self.subTest(label=label), self.assertRaises(ValueError):
                trial.target(label)
        self.assertNotEqual(trial.target("new"), trial.TRIAL)
        self.assertNotEqual(trial.target("new"), p.RUN)

    def test_saved_baseline(self):
        with trial.isolated() as out:
            self.assertEqual(out, trial.TRIAL)
            self.assertEqual(p.ORIGINAL, trial.SOURCE)
            cfg, tasks, _, _ = trial.source()
            self.assertEqual(len(cfg["baseline"]), 6)
            self.assertEqual(len(tasks), 18)
        self.assertNotEqual(p.ORIGINAL, trial.SOURCE)

    def test_synthetic_repeat(self):
        with trial.isolated(), redirect_stdout(io.StringIO()):
            args = trial.source()
            assets = p.read(p.ORIGINAL / "manifest.json")["config"]
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            root = Path(tmp).resolve()
            MockServer.calls = 0
            with patch.object(trial, "ROOT", root), patch.object(p.s, "ROOT", root), \
                    patch.object(p, "config", return_value=args), patch.object(p.a, "runtime", return_value=assets), \
                    patch.object(p.s.base, "monitor", return_value=nullcontext()), \
                    patch.object(p.stage_v2, "InventoryServer", MockServer), trial.isolated("new") as out:
                with p.a.recipe():
                    p.run(*args)
                    p.run(*args)
                self.assertEqual(MockServer.calls, 18)
                replay.verify(True)
                replay.verify(False)
                report = out.parent.parent / "reports"
                self.assertTrue((report / "receipt.json").is_file())
                self.assertEqual(len((report / "rows.tsv").read_text("utf8").splitlines()), 25)
                next((out / "raw").glob("*/*/response.bin")).write_bytes(b"corrupt")
                with self.assertRaises(ValueError):
                    replay.verify(False)


if __name__ == "__main__":
    unittest.main()
