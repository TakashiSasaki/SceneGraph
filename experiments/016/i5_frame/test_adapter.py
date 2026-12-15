"""CPU only. Real PNG packets, temporary staged journals, no calls to any model."""
import argparse
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import adapter
from adapter import FrameArchive, plan, stage
from test_stage_packets import Simulated, never, portion


class BoxFixture(Simulated):
    def post(self, *args, **kwargs):
        reply = super().post(*args, **kwargs)
        data = reply.json()
        message = data["choices"][0]["message"]
        message["content"] = message["content"].replace("tea strainer", "box")
        reply.content = stage.s.packed(data)
        return reply


@contextmanager
def fixture(model="Q", variant="normal", dataset="tum", clip_id="freiburg1_desk", mock=False):
    # Build the unrestricted registration but process only its first image. The sentinel
    # weights can never pass real dispatch. Everything is confined to a temp directory.
    temp = adapter.HERE/".local"
    temp.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=temp) as tmp, patch.object(stage, "RUNS", Path(tmp)), \
            patch.object(stage.s.base, "check_model_files", never), \
            patch.object(stage.s.base, "Detector", never), patch.object(stage.s.base, "monitor", never), \
            patch.object(stage.stage_v2.InventoryServer, "running", never), \
            patch.object(stage.s.v.Server, "running", never), adapter.connected() as cli, \
            patch.object(cli, "HERE", Path(tmp)):
        clip, blocks = stage.capture(dataset, clip_id)
        rows = blocks["k2"]
        folder = stage.location(stage.run_name(dataset, clip_id, "k2", model))
        folder.mkdir()
        with stage.recipe():
            base = stage.design(dataset, clip, "k2", model, rows, mock)
            assets = dict(stage.runtime(True), weights={"fixture": "never-dispatch"})
            cfg = stage.register(folder, base, assets)
            portion(folder, cfg, clip, rows, BoxFixture(model, variant), 1)
        args = argparse.Namespace(source=folder.name, clip=clip_id, arm=model+"-staged",
                                  through_ms=None, view="global", question=["q03"],
                                  pilot=True, methods=list(plan.METHODS))
        yield cli, args, folder


class Tests(unittest.TestCase):
    def test_catalog_and_deadline(self):
        full = adapter.coverage("tum", "freiburg1_desk")
        self.assertEqual((full["required"], full["shared"], full["unused"]), (89, 89, 0))
        prefix = adapter.coverage("tum", "freiburg1_desk", 9999)
        self.assertEqual(prefix["through_ms"], 9999)
        self.assertEqual(prefix["missing"], ["freiburg1_desk:00000246", "freiburg1_desk:00000299"])
        self.assertEqual(prefix["shared"] + len(prefix["missing"]), prefix["required"])

    def test_pilot_ledger_and_frozen_source(self):
        with fixture() as (cli, args, folder):
            cfg = cli.build(args)
            before = cfg["plans"][0]["before"]
            self.assertEqual((before["usable"], before["required"], before["status"]), (1, 89, "pilot"))
            self.assertEqual(before["tags"], ["R1-Q-staged-global"])
            self.assertEqual(len(cfg["plans"][0]["windows"]), 91)
            self.assertEqual(cfg["bridge"]["upstream_audit"]["records"], 2)
            self.assertEqual(cfg["weights"], {"fixture": "never-dispatch"})
            path = cli.path("simulated-i5")
            plan.rq.register_run(path, cfg)
            self.assertEqual(cli.check(path, True), cfg)
            # Even a semantically identical reserialization changes the pinned source.
            data = folder/"intake.jsonl"
            data.write_bytes(data.read_bytes().replace(b"\n", b" \n"))
            with self.assertRaisesRegex(ValueError, "changed source"):
                cli.check(path)

    def test_local_and_full_short_prefix(self):
        with fixture("G", dataset="ego", clip_id="ego_7115c084e3af") as (cli, args, _):
            args.view, args.through_ms, args.pilot = "local", 0, False
            cfg = cli.build(args)
            case, = cfg["plans"]
            self.assertEqual(case["before"]["tags"], ["R1-G-staged-local"])
            self.assertEqual(case["before"]["status"], "full")
            self.assertEqual(case["windows"], list(cfg["frames"]))
            self.assertEqual(len(case["windows"]), 1)
            self.assertEqual(case["anchors"][0]["stop"], 0)
            args.arm = "Q-staged"
            with self.assertRaisesRegex(ValueError, "mismatch"):
                cli.build(args)

    def test_pilot_does_not_admit_failed_or_missing(self):
        with fixture("G", variant="incomplete") as (cli, args, _):
            trace = StringIO()
            with redirect_stdout(trace):
                adapter.inspect_source([args.source])
            views = json.loads(trace.getvalue())["views"]
            self.assertEqual([v["view"] for v in views], ["global", "local"])
            for view in views:
                self.assertEqual(view["failed"], ["freiburg1_desk:00000000"])
                self.assertEqual((view["usable"], len(view["missing"])), (0, 88))
            with self.assertRaisesRegex(ValueError, "cannot dispatch failed"):
                cli.build(args)
        with fixture(variant="empty") as (cli, args, _):
            args.pilot = False
            with self.assertRaisesRegex(ValueError, "cannot dispatch pilot"):
                cli.build(args)
            args.through_ms = 0
            cfg = cli.build(args)
            self.assertFalse(cfg["plans"][0]["anchors"])
            self.assertFalse(list(plan.rq.tasks(cfg["plans"][0], cfg["methods"])))

    def test_mock_and_tamper_rejection(self):
        with fixture(mock=True) as (_, args, _):
            with self.assertRaisesRegex(ValueError, "non-mock"):
                FrameArchive(args.source)
        with fixture() as (_, args, folder):
            next(folder.rglob("crop.json")).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "crop mismatch|bad artifact"):
                FrameArchive(args.source)

    def test_scope_and_restoration(self):
        orig = adapter.bridge_cli.archive
        with adapter.connected() as cli:
            self.assertEqual(set(cli.ARMS), {"Q-staged", "G-staged"})
            self.assertIs(cli.archive, FrameArchive)
            self.assertEqual(cli.path("fresh").parent, adapter.HERE/".local/runs")
            for bad in ("../other", "n/x", ".."):
                with self.assertRaises(ValueError):
                    cli.path(bad)
                with self.assertRaises(ValueError):
                    FrameArchive(bad)
        self.assertIs(adapter.bridge_cli.archive, orig)


if __name__ == "__main__":
    unittest.main()
