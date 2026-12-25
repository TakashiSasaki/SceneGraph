"""Check repeat isolation and ordering without launching a model."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import repeat_order as repeat
import run_versions


class Repeat(unittest.TestCase):
    def setUp(self):
        skip_runtime = patch.object(repeat, "check_versions")
        skip_runtime.start()
        self.addCleanup(skip_runtime.stop)

    def test_gpu_environment_explains_which_version_differs(self):
        with patch.object(run_versions, "version", return_value="2.6.0+cpu"), \
                self.assertRaisesRegex(ValueError, r"torch 2\.6\.0\+cpu .*2\.6\.0\+cu124"):
            run_versions.check_versions({"torch": "2.6.0+cu124"})
        with patch.object(run_versions, "version", side_effect=run_versions.PackageNotFoundError), \
                self.assertRaisesRegex(ValueError, "torch missing"):
            run_versions.check_versions({"torch": "2.6.0+cu124"})
        with patch.object(run_versions, "version", return_value="2.6.0+cu124"):
            run_versions.check_versions({"torch": "2.6.0+cu124"})

    def test_label_cannot_select_the_archived_trial(self):
        for label in ("", "../field-order-v1", "a/b", "C:", "..", "x" * 33):
            with self.subTest(label=label), self.assertRaises(ValueError):
                repeat.location(label)
        self.assertNotEqual(repeat.location("sample"), repeat.plan.BASE)

    def test_all_writable_paths_are_scoped_even_on_error(self):
        original = repeat.original
        old = [original.RUN, original.BASE, original.HERE, repeat.plan.JOBS, repeat.sender.RUN]
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve() / "field-order-v1"
            with self.assertRaisesRegex(RuntimeError, "interrupt"), repeat.isolated(base):
                self.assertEqual(repeat.plan.JOBS, base / "requests.jsonl")
                self.assertEqual(repeat.sender.RUN, original.RUN)
                self.assertEqual(original.RUN, base / "inference")
                self.assertEqual(original.BASE, base)
                self.assertEqual(original.HERE / "reports", base / "reports")
                self.assertNotEqual(repeat.plan.HERE, base)
                self.assertFalse(repeat.plan.PARENT.is_relative_to(base))
                raise RuntimeError("interrupt")
        self.assertEqual(old, [original.RUN, original.BASE, original.HERE, repeat.plan.JOBS, repeat.sender.RUN])

    def test_prepare_stops_before_writing_on_drift(self):
        with patch.object(repeat.plan, "build", return_value=({}, b"", b"")), \
                patch.object(repeat.plan, "publish") as write, self.assertRaisesRegex(ValueError, "registration"):
            repeat.prepare(False)
        write.assert_not_called()

    def test_runtime_command_does_not_call_an_inference_server(self):
        fake = SimpleNamespace(portable=lambda: None)
        with patch.dict(sys.modules, infer=fake), patch.object(repeat.plan, "load", return_value=({"weights": {}}, [])), \
                patch.object(repeat.sender, "check_model_files", return_value={"x": 1}), \
                patch.object(repeat.sender, "launch") as launch, self.assertRaisesRegex(ValueError, "runtime"):
            repeat.repeat("runtime", None)
        launch.assert_not_called()

    def test_run_scores_twice_and_verify_cannot_write(self):
        log = []
        mocks = {"torch": SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True)),
                 "infer": SimpleNamespace(portable=lambda: log.append("pin"))}
        with patch.dict(sys.modules, mocks), \
                patch.object(repeat.sender, "launch", side_effect=lambda phase: log.append(phase)), \
                patch.object(repeat.original, "run", side_effect=lambda phase, save: log.append((phase, save))):
            repeat.repeat("run", "main")
            self.assertEqual(log, ["pin", "main", ("main", True), ("main", False)])
            log.clear()
            repeat.repeat("verify", "dino")
            self.assertEqual(log, [("dino", False)])

    def test_no_scoring_after_inference_failure(self):
        mocks = {"torch": SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True)),
                 "infer": SimpleNamespace(portable=lambda: None)}
        with patch.dict(sys.modules, mocks), patch.object(repeat.sender, "launch", side_effect=RuntimeError("stop")), \
                patch.object(repeat.original, "run") as score, self.assertRaisesRegex(RuntimeError, "stop"):
            repeat.repeat("run", "relay")
        score.assert_not_called()


if __name__ == "__main__":
    unittest.main()
