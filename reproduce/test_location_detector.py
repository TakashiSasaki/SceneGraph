"""No live detector. Use the original GPU archive only for the optional 456-request round trip."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import location_detector as trial
from location_detector import src, log


def node(ident, name, box):
    return dict(id=ident, label=name, bbox=box)


def pair(first, second):
    return dict(nodes=[first, second], edges=[dict(subject_id=first["id"], predicate="inside",
                                                  object_id=second["id"])])


class TestMatch(unittest.TestCase):
    def test_text_thresholds(self):
        data = {"rows": [{"decoded": {"0.25": "cup"}}]}
        trial.validate_labels(data, True)
        with self.assertRaisesRegex(ValueError, "missing decoded"):
            trial.validate_labels(data, False)
        data["rows"][0]["decoded"] = {"0.15": "", "0.35": "cup"}
        with self.assertRaisesRegex(ValueError, "missing decoded"):
            trial.validate_labels(data, True)
        data["rows"][0]["decoded"]["0.25"] = ""
        trial.validate_labels(data, False)

    def test_exact_replay_only(self):
        cfg = trial.config(4)
        key = "reproduce/location_detector.py"
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / "cpu-detector-first"
            folder.mkdir()
            (folder / "manifest.json").write_bytes(b"other")
            self.assertIs(trial.replay_config(folder, cfg), cfg)
            with patch.object(trial, "FIRST_MANIFEST", log.digest(b"other")):
                frozen = trial.replay_config(folder, cfg)
                self.assertEqual(frozen["files"][key], trial.FIRST_DRIVER)
                self.assertNotEqual(cfg["files"][key], trial.FIRST_DRIVER)
                self.assertEqual(frozen, dict(cfg, files={**cfg["files"], key: trial.FIRST_DRIVER}))
                self.assertNotEqual(trial.replay_config(folder, trial.config(3)), frozen)
                (folder / "manifest.json").write_bytes(b"tampered")
                self.assertIs(trial.replay_config(folder, cfg), cfg)

    def test_same_labels_and_direction(self):
        a = node("a", "cup", [0., 0., .1, .1])
        b = node("b", "drawer", [0., 0., 1., 1.])
        x = dict(a, id="new")
        y = dict(b, id="other")
        self.assertEqual(trial.aligned(pair(a, b), pair(x, y))["common_edges"], 1)
        self.assertEqual(trial.aligned(pair(a, b), pair(y, x))["common_edges"], 0)
        self.assertEqual(trial.aligned(pair(a, b), pair(x, dict(y, label="box")))["comparable"], 0)
        self.assertEqual(trial.aligned(pair(a, b), pair(x, dict(y, bbox=[0., 0., .1, .1])))["shared"], 1)

    def test_source_names(self):
        for name in ("../bad", "unknown", "book-common-v1/../"):
            with self.assertRaises(ValueError):
                trial.original_root(name)
        self.assertEqual(len(set(trial.QUERIES)), 19)


def pictures():
    return all(p.is_file() for p in [*src.SOURCES, *trial.SOURCES]) and all(
        (trial.ROOT/p["path"]).is_file() for p in log.stream_rows(trial.S/"panel/inputs.jsonl"))


@unittest.skipUnless(pictures(), "restore 016-images render and load the detector checkout")
class TestPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = src.inputs()
        cls.jobs = trial.requests(cls.panel)

    def test_selection(self):
        self.assertEqual(len(self.jobs), 456)
        self.assertEqual(self.jobs, log.read(trial.DESIGN))
        graphs = {i: {k: p[k] for k in ("nodes", "edges")} for i, p in self.panel.items()}
        report = trial.assessment(self.panel, graphs, [])
        self.assertEqual(len(trial.summary(report).splitlines()), 25)
        self.assertEqual(report["payloads"]["shared"], 140)
        self.assertEqual(report["totals"]["real/gpu"], report["totals"]["real/cpu"])
        self.assertEqual(report["totals"]["synthetic/gpu"], report["totals"]["synthetic/cpu"])
        for med, n in (("real", 4), ("synthetic", 1)):
            self.assertEqual(sum(r["cpu"]["where"]["first"] for r in report["pairs"] if r["medium"] == med), n)

    def test_replay_and_resume(self):
        if not (trial.source_dir(next(iter(self.jobs.values())))/"raw.npz").is_file():
            self.skipTest("restore the GPU detector archives for a full mock run")
        # Check all original inputs. Never download, launch a model or alter the stored arrays.
        requests = {(m["image"], m["query"]): m for m in self.jobs.values()}
        loads = []

        class Recorded:
            def __init__(self, threads):
                loads.append(threads)
                self.environment = dict(device="recorded")

            def predict(self, raw, query, dest):
                meta = requests.pop((log.digest(raw), query))
                srcdir = trial.source_dir(meta)
                if log.read(srcdir/"input.json") != trial.spec_for(meta):
                    raise ValueError("wrong original request")
                shutil.copyfile(srcdir/"raw.npz", dest)
                # Mock the actual CPU schema, not the richer grouped GPU record.
                result = log.read(srcdir/"output.json")["result"]
                for row in result["rows"]:
                    row["decoded"] = {"0.25": row["decoded"]["0.25"]}
                return result

        with TemporaryDirectory() as tmp, patch.object(trial.cpu_dino, "CpuDetector", Recorded):
            folder = Path(tmp).resolve()
            cfg = trial.config(4)
            with redirect_stdout(io.StringIO()):
                for _ in range(2):
                    j = trial.prepare(folder, self.jobs, cfg)
                    trial.infer(j, self.panel, self.jobs, 4)
            self.assertEqual(loads, [4])
            self.assertFalse(requests)
            report = trial.replay(folder, self.panel, self.jobs, cfg)
            self.assertEqual(len(report["calls"]), 456)
            self.assertEqual(report["payloads"]["shared"], 140)
            for p in report["pairs"]:
                self.assertEqual(p["cpu"], p["gpu"])
                self.assertEqual(p["alignment"]["shared"], p["cpu"]["counts"]["nodes"])
                self.assertEqual(p["alignment"]["common_edges"], p["cpu"]["counts"]["all_edges"])
            with self.assertRaises(ValueError):
                trial.prepare(folder, self.jobs, trial.config(3))
            path = next((folder/"raw").glob("*/*/raw.npz"))
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                trial.replay(folder, self.panel, self.jobs, cfg)


if __name__ == "__main__":
    unittest.main()
