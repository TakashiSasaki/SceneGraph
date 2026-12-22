"""Coordinate replay checks. Does not start a model or write a trial."""
from collections import Counter
import copy
import unittest

import rounding as r


class InputChecks(unittest.TestCase):
    def test_exact_only(self):
        bank, jobs = {}, {}
        meta = dict(subjects=["a"], model="G", payload="abc", image="id")
        spec = {"prompt": "x"}
        for key, expected in (("a", "a"), ("b", "a")):
            self.assertEqual(r.add_job(bank, jobs, key, meta, spec, b"image"), expected)
        for tweak, prompt, raw in ((dict(subjects=[]), spec, b"image"), ({}, {}, b"image"), ({}, spec, b"X")):
            with self.assertRaises(ValueError):
                r.add_job(bank, jobs, "c", dict(meta, **tweak), prompt, raw)
        self.assertEqual(r.add_job(bank, jobs, "q", dict(meta, model="Q"), spec, b"image"), "q")

    def test_round_from_source_and_flag_flat(self):
        item = dict(shown=["a"])
        box = [0.12349, 0.06, 0.124501, 0.08]
        obj = dict(id="a", label="book", bbox=box)
        head = "Question? Candidates: "
        spec = dict(prompt=head+r.log.packed([dict(id="a", label="book", xyxy=[round(v, 5) for v in box])]).decode())
        variants = r.detector_inputs.variants(item, spec, {"a": obj})
        self.assertEqual(variants["5"], spec)
        self.assertIn("0.125", variants["3"]["prompt"])
        self.assertEqual(r.collapsed(variants["3"]), [])
        self.assertEqual(r.collapsed(variants["2"]), ["a"])


@unittest.skipUnless(all((r.OUTPUT/name/"comparison.json").is_file() for name in
                         ("cpu-detector-first", "cpu-locate-first", "cpu-linked-first")),
                     "restore the three earlier trials and panel-images")
class ReferenceChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sources = r.sources()
        cls.base, cls.detector = sources[:2]
        cls.f, cls.jobs = r.design(*sources)
        # Feed old responses into the scoring functions only. No model requests here.
        cells = {c["cell"]: c for c in cls.f["cells"]}
        previous = {s["key"]:s for s in cls.base["rows"]}
        cls.calls = []
        for t in cls.jobs:
            c = cells[t]
            row = previous[c["source"]]["before" if c["side"]=="gpu" else "after"]
            cls.calls.append(dict(task=t, outcome=row["outcome"], choice=dict(
                subject=row["subject"], link=row["link"])))

    def test_registration(self):
        self.assertEqual(r.registration(self.f), r.log.read(r.PIN))
        self.assertEqual(Counter(t.split("/")[1] for t in self.jobs), {"5":76, "3":60, "2":54})
        self.assertEqual({s["task"] for s in self.f["cells"] if s["task"]}, set(self.jobs))
        self.assertTrue(all(r.src.payload_sha(spec, raw) == m["payload"] for m, spec, raw in self.jobs.values()))

    def test_expected_missing_and_sharing(self):
        rows, totals = r.score(self.f, self.base, self.detector, self.calls)
        self.assertEqual(len(r.table(rows).splitlines()), 289)
        self.assertEqual(sum(t["missing"] for t in totals.values()), 60)
        self.assertEqual(sum(t["shared"] for t in totals.values()), 38)
        self.assertEqual(Counter(row["change"] for row in rows if row["digits"]==5),
                         {"unchanged":76, "missing":20})
        self.assertTrue(all(not t["gain"] and not t["loss"] for k,t in totals.items() if k.endswith("/5")))

    def test_reject_missing_or_wrong_choice(self):
        for wrong in (self.calls[:-1], self.calls[::-1], [*self.calls, self.calls[0]]):
            with self.assertRaises(ValueError):
                r.score(self.f, self.base, self.detector, wrong)
        changed = copy.deepcopy(self.calls)
        changed[0]["choice"] = dict(subject="fake", link=None)
        with self.assertRaises(ValueError):
            r.score(self.f, self.base, self.detector, changed)


if __name__ == "__main__":
    unittest.main()
