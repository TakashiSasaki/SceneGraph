"""No server/GPU. Archive integration uses the read-only TUM development pilot and temporary mock runs."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import run as local
from records import (Archive, HERE, Source, base, digest, packed, read, staged, write)
from paired import changes, indicators


class MockServer:
    def __init__(self, model="Q", limited=0, invalid=0):
        self.m = model
        self.calls = []
        self.limited = limited
        self.invalid = invalid

    def call(self, folder, spec, raw, stage):
        if spec["model"] != self.m or digest(raw) != spec["image_sha256"]:
            raise AssertionError("bad request")
        self.calls.append(spec)
        ids = spec["scope_ids"]
        # Emit reverse order and one edge; the merged output must still follow the source order.
        nodes = [dict(id=k, label="item", kind="item", color="", text="") for k in reversed(ids)]
        edges = [dict(subject_id=ids[0], predicate="on", object_id=ids[1])] if len(ids) >= 2 else []
        data = dict(nodes=nodes, edges=edges)
        if self.invalid:
            self.invalid -= 1
            data["nodes"][0]["id"] = "bad"
        response = packed(dict(choices=[dict(message=dict(content=json.dumps(data)))]))
        write(folder / "response.bin", response)
        if self.limited and len(spec["primary_ids"]) > 1:
            self.limited -= 1
            return dict(_outcome="truncated", response_sha256=digest(response))
        return dict(data=data, response_sha256=digest(response))


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = Source("tum-pilot-v1")
        cls.frozen = local.freeze(cls.src, ["R3"], ["Q"], 4, 2, limit=1)

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "mock"
        self.guard = patch.object(base.v, "Server", side_effect=AssertionError("GPU forbidden"))
        self.guard.start()
        self.addCleanup(self.guard.stop)

    def test_exact_archive(self):
        frozen = local.freeze(self.src, ["R3", "R4"], ["Q", "G"], 4, 2)
        self.assertEqual(len(frozen[2]), 48)
        self.assertEqual(sum(z["calls_before_splits"] for z in frozen[0]["stats"].values()), 158)
        self.assertEqual(frozen[0]["stats"]["R4-Q"]["upstream_failed"], 3)
        self.assertEqual(frozen[0]["stats"]["R4-G"]["upstream_failed"], 2)
        self.assertEqual(sum(z["full_frame_fallbacks"] for z in frozen[0]["stats"].values()), 11)
        for i in range(0, len(frozen[2]), 2):
            a, b = frozen[2][i:i+2]
            self.assertEqual(a["groups"], b["groups"])
            self.assertEqual(a["pool_sha256"], b["pool_sha256"])

    def test_split_and_resume(self):
        local.register(self.folder, *self.frozen, mock=True)
        fake = MockServer(limited=1)
        status = local.process(self.folder, "Q", fake)
        self.assertEqual(status["outcomes"], {"ok": 2})
        self.assertEqual(len(fake.calls), 16)
        local.process(self.folder, "Q", fake)
        self.assertEqual(len(fake.calls), 16)
        for i in range(0, len(fake.calls), 2):
            a, b = fake.calls[i:i+2]
            for k in ("scope_ids", "primary_ids", "pool_sha256", "schema", "settings"):
                self.assertEqual(a[k], b[k])
            self.assertEqual(a["scope_ids"], sorted(a["scope_ids"], key=lambda x: int(x[1:])))
        self.assertTrue(any(x["rect"] != fake.calls[0]["rect"] for x in fake.calls))
        src = Archive(self.folder)
        pool = self.frozen[1][0]["nodes"]
        for t in src.pred:
            self.assertEqual([(x["id"], x["bbox"]) for x in src.row(t)["nodes"]],
                             [(x["id"], x["bbox"]) for x in pool])
        report = local.report(self.folder, mock=True)
        self.assertEqual(report["totals"]["R3-Q"]["global-group_vs_local:nodes_both"], len(pool))
        self.assertEqual(report["totals"]["R3-Q"]["groups"], 7)
        self.assertEqual(report["totals"]["R3-Q"]["all_vs_local:paired"], 1)
        with self.assertRaises(ValueError):
            local.config(self.folder)
        with self.assertRaises(FileExistsError):
            local.register(self.folder, *self.frozen, mock=True)

    def test_failed_leaf_kept(self):
        local.register(self.folder, *self.frozen, mock=True)
        fake = MockServer(invalid=1)
        local.process(self.folder, "Q", fake)
        report = local.report(self.folder, mock=True)["frames"][0]
        self.assertNotIn("global-group_vs_local", report["comparisons"])
        self.assertEqual(report["outcomes"]["global-group"], "incomplete")
        child = Archive(self.folder)
        tid = "R3-Q-global-group/" + report["id"]
        self.assertEqual(child.row(tid)["nodes"], [])
        self.assertTrue(child.evidence(tid)[1]["failures"])
        self.assertTrue(child.evidence(tid)[1]["nodes"])

    def test_terminal_limit_and_modified_plan(self):
        frozen = local.freeze(self.src, ["R3"], ["G"], 4, 0, 1)
        local.register(self.folder, *frozen, mock=True)
        status = local.process(self.folder, "G", MockServer("G", limited=2))
        self.assertEqual(status["outcomes"], {"incomplete": 2})
        write(self.folder / "pools.jsonl", b"bad\n")
        with self.assertRaises(ValueError):
            local.process(self.folder, "G", MockServer("G"))

    def test_missing_not_empty(self):
        frozen = local.freeze(self.src, ["R4"], ["Q"], 4, 2, 2)
        local.register(self.folder, *frozen, mock=True)
        status = local.process(self.folder, "Q", MockServer())
        self.assertEqual(status["outcomes"], {"ok": 2, "upstream_failed": 2})
        report = local.report(self.folder, mock=True)
        self.assertEqual(report["frames"][1]["missing"], {"R1-Q": "truncated"})
        self.assertEqual(report["frames"][1]["comparisons"], {})

    def test_detect_artifact_change_in_mock(self):
        local.register(self.folder, *self.frozen, mock=True)
        local.process(self.folder, "Q", MockServer())
        child = Archive(self.folder)
        tid = next(iter(child.pred))
        write(self.folder / child.pred[tid]["source_ref"], {})
        with self.assertRaises(ValueError):
            child.row(tid)

    def test_scope_projection(self):
        b = [.25, .3, .4, .8]
        rect = [15, 8, 95, 99]
        size = (100, 100)
        restored = staged.dx._mapped(staged.local_box(b, rect, size), rect, size)
        for x, y in zip(b, restored):
            self.assertAlmostEqual(x, y)


if __name__ == "__main__":
    unittest.main()
