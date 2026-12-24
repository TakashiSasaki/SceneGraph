"""The per-object audit is read-only and includes a single complete score replay."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import audit_replay as replay


class Nested(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.addCleanup(setattr, sys, "path", sys.path)
        sys.path = sys.path.copy()
        self.proof = base/"checkpoints"/"one"/"proof.json"
        self.proof.parent.mkdir(parents=True)
        receipt = base/"reports"/"one"/"receipt.json"
        receipt.parent.mkdir(parents=True)
        receipt.write_bytes(b"{}")
        self.server = SimpleNamespace(BINARY="on-this-machine")
        self.score = SimpleNamespace(REPORTS=base/"reports", BY_ID={"one": "trial"}, run=Mock(),
                                     register=lambda: {"one": "cfg"}, s=SimpleNamespace(v=self.server))
        self.objects = SimpleNamespace(ROOT=base/"checkpoints", run=Mock())
        modules = patch.dict(sys.modules, score=self.score, checkpoint=self.objects)
        modules.start()
        self.addCleanup(modules.stop)

    def test_score_only_does_not_need_checkpoints(self):
        replay.nested(["one"])
        self.score.run.assert_called_once_with("trial", {"one": "cfg"}, False)
        self.objects.run.assert_not_called()

    def test_missing_proof_is_not_silently_skipped(self):
        with self.assertRaisesRegex(ValueError, "missing object report"):
            replay.nested(["one"], objects=True)
        self.score.run.assert_not_called()
        self.objects.run.assert_not_called()
        self.assertFalse(self.proof.exists())
        self.assertEqual(self.server.BINARY, "on-this-machine")

    def test_once_and_read_only(self):
        self.proof.write_bytes(b"{}")

        def verify_server(*args):
            self.assertEqual(self.server.BINARY, replay.HISTORIC_SERVER)

        self.objects.run.side_effect = verify_server
        replay.nested(["one", "one"], objects=True)
        self.objects.run.assert_called_once_with("trial", {"one": "cfg"}, False)
        self.score.run.assert_not_called()
        self.assertEqual(self.server.BINARY, "on-this-machine")


if __name__ == "__main__":
    unittest.main()
