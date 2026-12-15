"""Preflight, exact real reuse and mock-only recovery. Never initialize a detector."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import extension as ex
import extension_score as scoring


class MockCPU:
    environment = dict(mock=True)

    def __init__(self, interrupt=False):
        self.interrupt = interrupt
        self.calls = 0

    def predict(self, picture, query, path):
        self.calls += 1
        if self.interrupt:
            self.interrupt = False
            raise KeyboardInterrupt()
        # One tiny non-matching rectangle. No model-derived data.
        np.savez(path, query=query, image_sha256=ex.digest(picture),
                 logits=np.array([[-1.]]), pred_boxes=np.array([[0., 0., .0001, .0001]]),
                 offset_mapping=np.array([[0,len(query)]]))
        return dict(query=query, image_sha256=ex.digest(picture), raw_sha256=ex.sha(path))


class Planned(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(ex.d, "Detector", side_effect=AssertionError("GPU forbidden")):
            cls.cfg, cls.jobs, cls.crops, cls.old, cls.rows = ex.preflight()
        cls.src = {s["id"]: s for s in cls.old.config["sources"]}

    def test_no_extra_calls_and_frozen_requests(self):
        counts = Counter(j["ref"]["kind"] if j["ref"] else "new" for j in self.jobs.values())
        self.assertEqual(counts, dict(new=2010, same_pair=360, same_input=30))
        self.assertEqual(len({r["request"] for r in self.jobs.values() if not r["ref"]}), 1980)
        for j in self.jobs.values():
            self.assertEqual(ex.digest(self.crops[j["image_sha256"]]), j["image_sha256"])

    def test_replay_every_external_pair_on_its_own_boxes(self):
        covered = Counter()
        for row in self.rows:
            pic = (ex.ROOT/self.src[row["id"]]["path"]).read_bytes()
            for i, pair, prev in ex.split(row):
                job = self.jobs[ex.tid(row["id"], i, 0, "holding")]
                if not job["ref"]:
                    continue
                with self.subTest(ident=row["id"], pair=pair):
                    res = scoring.pair_result(row, pic, i, pair, self.jobs, self.old, None)
                    self.assertEqual(res["status"], "ok")
                    self.assertEqual([n["id"] for n in res["local"]], row["pairs"][pair]["ids"])
                    self.assertEqual(len(res["decisions"]), 8)
                    if prev is not None:
                        self.assertEqual(res["decisions"], row["subset"][pair]["decisions"])
                    covered[job["ref"]["kind"]] += 1
        self.assertEqual(covered, dict(same_pair=36, same_input=3))

    def test_interrupt_resume_budget_cache_and_substitution(self):
        tmp = ex.HERE/".local"
        tmp.mkdir(exist_ok=True)
        first = next(j for j in self.jobs.values() if not j["ref"])
        ident, slot = first["ident"], first["slot"]
        chosen = {t:j for t,j in self.jobs.items() if j["ident"]==ident and j["slot"]==slot}
        row = next(r for r in self.rows if r["id"] == ident)
        pic = (ex.ROOT/self.src[ident]["path"]).read_bytes()
        fake = MockCPU(interrupt=True)
        with tempfile.TemporaryDirectory(dir=tmp) as name:
            folder = Path(name)
            cfg = dict(mock=True, assets=self.cfg["assets"])
            journal = ex.open_run(cfg, chosen, folder)
            with self.assertRaises(KeyboardInterrupt):
                ex.execute(journal, chosen, self.crops, lambda: fake)
            journal = ex.open_run(cfg, chosen, folder)
            self.assertEqual(ex.execute(journal, chosen, self.crops, lambda: fake, 2), 2)
            with self.assertRaisesRegex(ValueError, "still pending"):
                scoring.snapshot(folder, cfg, chosen)
            self.assertEqual(ex.execute(journal, chosen, self.crops, lambda: fake), 8)
            before = fake.calls
            journal = ex.open_run(cfg, chosen, folder)
            self.assertEqual(ex.execute(journal, chosen, self.crops, lambda: fake), 0)
            self.assertEqual(before, fake.calls)
            snap = scoring.snapshot(folder, cfg, chosen)
            res = scoring.pair_result(row, pic, slot, first["pair"], chosen, self.old, snap)
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["failed_first"][first["task"]], "interrupted")
            self.assertEqual(res["edges"], [])
            with self.assertRaisesRegex(ValueError, "changed manifest"):
                ex.open_run(dict(cfg, mock=False), chosen, folder)
            file = next((folder/"raw").glob("*/*/raw.npz"))
            file.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "corrupt output"):
                ex.open_run(cfg, chosen, folder)

    def test_duplicate_requests_are_cached(self):
        groups = {}
        for t, job in self.jobs.items():
            if not job["ref"]:
                groups.setdefault(job["request"], {})[t] = job
        chosen = next(group for group in groups.values() if len(group) == 2)
        tmp = ex.HERE/".local"
        tmp.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=tmp) as name:
            cfg = dict(mock=True, assets=self.cfg["assets"])
            j = ex.open_run(cfg, chosen, Path(name))
            mock = MockCPU()
            ex.execute(j, chosen, self.crops, lambda: mock)
            self.assertEqual(mock.calls, 1)
            self.assertEqual(Counter(r["state"] for r in j.tasks.values()), {"finished":1, "reused":1})
            snap = scoring.snapshot(Path(name), cfg, chosen)
            for t,r in chosen.items():
                scoring.selected(snap, t, self.crops[r["image_sha256"]], r["query"])

    def test_incomplete_is_separate_from_abstention(self):
        simulated = [dict(id=row["id"], pairs=[
            dict(pair=pair, status="incomplete", failed_first={"t": "interrupted"})
            for _,pair,_ in ex.split(row)]) for row in self.rows]
        summary = scoring.tables(self.rows, simulated, self.old, True, ex.read(scoring.REFERENCE))[2]
        self.assertEqual(summary["totals"]["target_incomplete"], 22)
        self.assertEqual(summary["totals"]["incomplete_pairs"], 240)
        self.assertEqual(summary["reasons"], {})


if __name__ == "__main__":
    unittest.main()
