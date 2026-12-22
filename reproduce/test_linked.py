"""Verify both reuse and real prompt changes without running a new model."""
from contextlib import redirect_stdout, contextmanager
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import linked
from linked import det, locate, src, log, ORIGINAL


class TestPolicy(unittest.TestCase):
    def test_labels(self):
        for label in ("", "../first", "x/"*5, "x"*22):
            with self.assertRaises(ValueError):
                linked.folder_for("cpu-linked-", label)

    def test_transitions(self):
        for first, second, result in [(0, 1, "gain"), (1, 0, "loss"), (1, 1, "both"), (0, 0, "neither")]:
            self.assertEqual(linked.changed({"hit": first}, {"hit": second}), result)


@unittest.skipUnless((ORIGINAL/"comparison.json").is_file() and all(p.is_file() for p in
                     [*src.SOURCES, *det.SOURCES]), "restore panel-images and cpu-locate-first")
class TestLinked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = src.inputs()
        cls.baseline, cls.jobs = linked.original(cls.panel)
        cls.graphs = {i: {k: p[k] for k in ("nodes", "edges")} for i, p in cls.panel.items()}
        cls.report = det.assessment(cls.panel, cls.graphs, [])

    def test_recorded(self):
        frozen, keep, new = linked.requests(self.panel, self.report, self.jobs, False)
        self.assertEqual((len(keep), len(new)), (140, 0))
        cfg = linked.config(self.baseline, self.report, Path("test"), frozen, keep, new, 4, False)
        with self.assertRaises(ValueError):
            linked.config(self.baseline, self.report, Path("test"), frozen, keep, new, 2, False)
        with TemporaryDirectory() as d, patch.object(locate, "server") as server:
            folder = Path(d).resolve()
            j = locate.prepare(folder, cfg, new)
            locate.infer(j, frozen, new, 4)
            server.assert_not_called()
            r = linked.evaluate(folder, cfg, frozen, new, self.baseline, self.report)
            self.assertEqual(len(r["rows"]), 216)
            self.assertTrue(all(row["before"] == row["after"] for row in r["rows"]))
            self.assertEqual(len(linked.table(r["rows"]).splitlines()), 217)
            self.assertFalse(r["calls"])
            self.assertTrue(all(c["reused"] for c in r["selected"].values()))
        _, keep, new = linked.requests(self.panel, self.report, self.jobs, True)
        self.assertEqual((len(keep), len(new)), (0, 140))
        with self.assertRaises(ValueError):
            linked.join([], self.baseline, {"new": list(new), "reused": {}})

    def test_replay_files(self):
        with (TemporaryDirectory() as d, patch.object(linked, "OUTPUT", Path(d).resolve()),
              patch.object(linked, "original", return_value=(self.baseline, self.jobs)),
              patch.object(linked, "detector", return_value=self.report),
              patch.object(src, "inputs", return_value=self.panel),
              patch.object(locate, "setup") as setup, patch.object(locate, "server") as server,
              redirect_stdout(io.StringIO())):
            for flags in (["--prepare-only"], [], [], ["--verify"]):
                with patch("sys.argv", ["linked.py", "check", *flags]):
                    linked.main()
            setup.assert_not_called()
            server.assert_not_called()
            folder = linked.OUTPUT/"cpu-linked-check"
            self.assertEqual(len(log.read(folder/"design.json")["cells"]), 192)
            self.assertEqual(len(log.read(folder/"comparison.json")["selected"]), 140)
            self.assertEqual(len((folder/"pairs.tsv").read_bytes().splitlines()), 217)
            # In a downloaded raw archive, the table lives in Git rather than the run directory.
            (folder/"pairs.tsv").unlink()
            with patch("sys.argv", ["linked.py", "check", "--verify"]):
                linked.main()
            (folder/"pairs.tsv").write_bytes(b"changed")
            with patch("sys.argv", ["linked.py", "check", "--verify"]), self.assertRaises(ValueError):
                linked.main()

    def test_disappearing_subject(self):
        altered = dict(self.graphs, p07=dict(nodes=[], edges=[]))
        report = det.assessment(self.panel, altered, [])
        frozen, keep, new = linked.requests(self.panel, report, self.jobs, False)
        self.assertEqual((len(keep), len(new)), (132, 0))
        selected = linked.join([], self.baseline, {"new": [], "reused": keep})
        rows, totals = linked.compare(self.baseline, report, frozen, selected)
        self.assertEqual(totals["real/G/3/ids"]["loss"], 1)
        self.assertEqual(totals["real/Q/3/ids"]["loss"], 1)
        self.assertEqual(sum(r["source"] == "missing" for r in rows), 48)
        self.assertEqual(len(rows), 216)

    def test_changed_ids_reuse_and_resume(self):
        old = self.graphs["p07"]
        # Renaming the matching table forces a new prompt while keeping identical boxes.
        def rename(k):
            return "x99" if k == "n10" else k

        g = dict(nodes=[dict(n, id=rename(n["id"])) for n in old["nodes"]],
                 edges=[dict(e, subject_id=rename(e["subject_id"]), object_id=rename(e["object_id"]))
                        for e in old["edges"]])
        report = det.assessment(self.panel, dict(self.graphs, p07=g), [])
        frozen, keep, new = linked.requests(self.panel, report, self.jobs, False)
        self.assertEqual((len(keep), len(new)), (132, 8))
        cfg = linked.config(self.baseline, report, Path("test"), frozen, keep, new, 4, False)
        loaded = []
        calls = []

        @contextmanager
        def fake(model, folder, threads):
            loaded.append(model)

            def call(path, spec, raw, stage):
                payload = src.payload_sha(spec, raw)
                task, = [k for k, (m, _, _) in new.items() if m["model"] == model and m["payload"] == payload]
                self.assertNotIn(task, calls)
                calls.append(task)
                valid = "/3/" in task
                data = dict(b_subject_id="x3" if valid else "none", c_predicate="on" if valid else "none",
                            d_object_id="x99" if valid else "none")
                if "/labels/" in task:
                    data["a_labels"] = [dict(id=k, label="test") for k in frozen["cases"]["p07"]["shown"]]
                text = log.packed(data).decode()
                body = log.packed(dict(usage={}, choices=[dict(message=dict(content=text), finish_reason="stop")]))
                (path/"response.bin").write_bytes(body)
                return dict(payload_sha256=payload, response_sha256=log.digest(body), server=model+"-mock",
                            text=text, data=data, usage={}, http_status=200, finish_reason="stop")

            yield SimpleNamespace(folder=folder/(model+"-mock"), call=call)

        with TemporaryDirectory() as d, patch.object(locate, "server", fake), redirect_stdout(io.StringIO()):
            folder = Path(d).resolve()
            for _ in range(2):
                journal = locate.prepare(folder, cfg, new)
                locate.infer(journal, frozen, new, 4)
            self.assertEqual(loaded, ["G", "Q"])
            self.assertEqual(calls, list(new))
            r = linked.evaluate(folder, cfg, frozen, new, self.baseline, report)
            item, = [t for t in r["rows"] if t["key"] == "G/3/ids/p07"]
            self.assertEqual(item["status"], "both")
            self.assertNotEqual(item["before"]["target"], item["after"]["target"])
            self.assertEqual(r["totals"]["real/G/3/labels"]["gain"], 1)
            self.assertEqual(sum(v["reused"] for v in r["selected"].values()), 132)
            next((folder/"raw").glob("*/*/response.bin")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                linked.evaluate(folder, cfg, frozen, new, self.baseline, report)


if __name__ == "__main__":
    unittest.main()
