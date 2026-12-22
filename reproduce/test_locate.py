"""Synthetic replies for the CPU location trial. Never load weights or talk to a model."""
from contextlib import contextmanager, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import locate as trial
import locate_pairs as pairs
import locate_review as review
from locate import log, src


def triple(a="n1", p="inside", b="n2"):
    return dict(b_subject_id=a, c_predicate=p, d_object_id=b)


class TestDecision(unittest.TestCase):
    def test_order_and_link(self):
        m = dict(form="ids", subjects=["n1"])
        c = dict(shown=["n1", "n2"], adjacent=False)
        self.assertEqual(src.validate(triple(), m, c)["link"], ["n1", "inside", "n2"])
        self.assertIsNone(src.validate(triple("n1", "none", "none"), m, c)["link"])
        self.assertIsNone(src.validate(triple("none", "none", "none"), m, c)["subject"])
        for bad in [triple("n2"), triple(b="none"), triple(p="none"), triple(b="n1"),
                    triple(p="left_of"), triple(b="x50"), triple(a="none"), {}]:
            with self.assertRaises(ValueError):
                src.validate(bad, m, c)
        m["form"] = "labels"
        for bad in [[("n1", "x")], [("n1", " "), ("n2", "z")], [("n1", "x"), ("n1", "y")]]:
            with self.assertRaises(ValueError):
                src.validate(dict(triple(), a_labels=[dict(id=k, label=v) for k, v in bad]), m, c)

    def test_embedded_text(self):
        payload = {"message": "</script><b>物品</b>"}
        page = review.render(payload).decode("utf8")
        raw = page.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0]
        self.assertNotIn("<", raw)
        self.assertEqual(json.loads(raw), payload)

    def test_right_neighbor(self):
        m = dict(form="ids", subjects=["n1"])
        c = dict(shown=["n1", "n2"], adjacent=True)
        self.assertEqual(src.validate(triple(p="left_of"), m, c)["link"], ["n1", "left_of", "n2"])
        with self.assertRaises(ValueError):
            src.validate(triple(), m, c)


def available():
    path = src.S/"panel/inputs.jsonl"
    return all(p.exists() for p in src.SOURCES) and all(
        (src.ROOT/r["path"]).exists() for r in log.stream_rows(path))


@unittest.skipUnless(available(), "get the storage panel from Git and restore 016-images render")
class TestArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = src.inputs()
        cls.frozen, cls.jobs = src.design(cls.panel)
        cls.cfg = trial.config(cls.frozen, 4)

    def test_plan(self):
        self.assertEqual(self.frozen, log.read(src.PLAN))
        self.assertEqual(len(self.jobs), 140)
        self.assertEqual(len({(m["model"], m["payload"]) for m, _, _ in self.jobs.values()}), 140)
        self.assertEqual(len({m["payload"] for m, _, _ in self.jobs.values()}), 70)
        self.assertEqual(sum(not c["task"] for c in self.frozen["cells"]), 40)
        self.assertEqual(sum(c["task"] not in (None, c["cell"]) for c in self.frozen["cells"]), 12)
        for r in self.panel.values():
            self.assertEqual(set(r["query"]), {"ja", "label", "code", "hint"})
        for m, spec, _ in self.jobs.values():
            case = self.frozen["cases"][m["photo"]]
            self.assertTrue(set(m["subjects"]) <= set(case["shown"]))
            wire = json.loads(log.packed(spec))["schema"]
            self.assertEqual(list(wire["properties"]), wire["required"])
            self.assertEqual(wire["required"][-3:], ["b_subject_id", "c_predicate", "d_object_id"])

    def test_replay(self):
        choices = {m["model"]+m["payload"]: m for m, _, _ in self.jobs.values()}
        loaded = []

        @contextmanager
        def fake(model, folder, threads):
            loaded.append(model)
            server = src.v.Server(model, folder)
            server.url = "http://127.0.0.1:0"

            def post(url, data, **kwargs):
                m = choices.pop(model+log.digest(data))
                shown = self.frozen["cases"][m["photo"]]["shown"]
                if m["photo"] == "p19":
                    answer = triple("x4", "inside", "n17")
                else:
                    answer = triple("none", "none", "none")
                if m["form"] == "labels":
                    answer["a_labels"] = [dict(id=k, label="known") for k in shown]
                    if m["photo"] == "p01":
                        answer["a_labels"][0]["label"] = ""
                item = dict(message=dict(content=log.packed(answer).decode()), finish_reason="stop")
                body = dict(choices=[item], usage={})
                return SimpleNamespace(ok=True, status_code=200, content=log.packed(body), json=lambda: body)

            server.client.post = post
            try:
                yield server
            finally:
                server.client.close()

        with TemporaryDirectory() as d:
            folder = Path(d).resolve()
            with redirect_stdout(io.StringIO()), patch.object(trial, "server", fake):
                for _ in range(2):
                    journal = trial.prepare(folder, self.cfg, self.jobs)
                    trial.infer(journal, self.frozen, self.jobs, 4)
            self.assertEqual(loaded, ["G", "Q"])
            self.assertFalse(choices)
            report = trial.evaluate(folder, self.cfg, self.panel, self.frozen, self.jobs)
            self.assertEqual(len(report["rows"]), 600)
            table = trial.score.table(report["rows"])
            self.assertEqual(len(table.splitlines()), 601)
            saved = folder/"trials.tsv"
            saved.write_bytes(table)
            header, *totals = pairs.lines(pairs.load(saved))
            self.assertEqual(len(totals), 50)
            for row in totals:
                t = report["totals"][row[0]+"/"+row[1]]
                self.assertEqual(row[2:8], [t[k] for k in ("n", "hit", "other", "hold", "failed", "missing")])
            self.assertEqual(pairs.change({"p02", "p10"}, {"p10", "p19"}), ["p19", "p02"])
            saved.write_bytes(table + table.splitlines()[1] + b"\n")
            with self.assertRaises(ValueError):
                pairs.load(saved)
            saved.unlink()
            self.assertEqual(report["totals"]["real/G/3/labels"]["failed"], 1)
            self.assertEqual(report["totals"]["real/GQD/3/ids"]["hit"], 1)
            photos = review.cases(self.panel, self.frozen, report)
            self.assertEqual(sum(len(x["methods"]) for x in photos.values()), 600)
            self.assertTrue(photos["p19"]["methods"]["GQD/3/ids"]["hit"])
            self.assertEqual(photos["p03"]["methods"]["G/3/ids"]["outcome"], "no_candidate")
            self.assertEqual(photos["p01"]["methods"]["G/3/labels"]["reason"], "empty label")
            self.assertEqual(photos["p13"]["target"][1], "left_of")
            self.assertEqual(photos["p07"]["ranked"].index(photos["p07"]["target"][0]), 1)
            with self.assertRaises(ValueError):
                review.cases(self.panel, self.frozen, dict(report, rows=report["rows"][:-1]))
            self.assertEqual(report["totals"]["synthetic/Q/1/ids"]["missing"], 4)
            self.assertEqual(report["totals"]["real/GQ/3/ids"]["answered"], 1)
            next((folder/"raw").glob("*/*/response.bin")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                trial.verify(folder, self.cfg, self.frozen, self.jobs)


if __name__ == "__main__":
    unittest.main()
