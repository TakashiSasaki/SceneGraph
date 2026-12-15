import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import review
from trace_d08 import (FOCUS, HERE, audit, decode, detector, digest, geometry, prior)


class Geometry(unittest.TestCase):
    def test_zero_overflow_is_official(self):
        r = geometry([0, 0, 100, 50], [20, 60, 120, 110], (200, 200))
        self.assertEqual(r["strict"], [0, 0, 1, 1])
        self.assertIsNone(r["alternative"])

    def test_official_tolerance_and_subpixel_arm_are_separate(self):
        rect = [0, 0, 100, 50]
        a = geometry([-.0099, 0, 100, 50], rect, (200, 200))
        b = geometry([-.0101, 0, 100, 50], rect, (200, 200))
        self.assertEqual(a["strict"], [0, 0, 1, 1])
        self.assertIsNone(b["strict"])
        self.assertEqual(b["alternative"], [0, 0, .5, .25])
        self.assertTrue(b["outside_photo"])

    def test_only_crop_boundary_crossed(self):
        r = geometry([1, 0, 100.1, 50.2], [20, 60, 120, 110], (200, 200))
        self.assertIsNone(r["strict"])
        self.assertFalse(r["outside_photo"])
        self.assertEqual(r["outside"], ["right", "bottom"])
        self.assertEqual(r["alternative"][2:], [.6, .55])

    def test_never_recover_one_pixel_or_empty(self):
        for box in [[-1, 0, 9, 9], [-.01, 0, -.001, 2]]:
            self.assertIsNone(geometry(box, [0, 0, 10, 10], (30, 30))["alternative"])

    def test_crop_alone_can_exceed_half(self):
        whole, center = review.controls([0, 0, 140, 140], (200, 200), [.1, .1, .6, .6])
        self.assertGreater(whole, .5)
        self.assertAlmostEqual(whole, 1/(1.4**2))
        self.assertAlmostEqual(center, 1.)

    def test_same_public_box_not_two_separate_objects(self):
        a, b = [0, .1, .3, .7], [.6, .2, 1., .8]
        boxes = [dict(label="Man", bbox=a, line=1), dict(label="Man", bbox=b, line=2)]
        self.assertEqual(review.common_boxes(a, b, "person", boxes), [])
        self.assertEqual(review.common_boxes(a, a, "person", boxes), [1])
        self.assertEqual(review.common_boxes(a, a, "horse", boxes), [])

    def test_no_fallback_for_failed_bundle_or_empty_box(self):
        x = dict(image="a", task="t", state="unknown", parent="invalid", local="ok", best=None,
                 seed=dict(bbox=[0, 0, 1, 1], id="n", label="horse"), size=(10, 10),
                 full=True, rect=[0, 0, 10, 10], area_ratio=1)
        self.assertEqual(review.assess_crop(x, "official", [])["repeated"], "NA")
        self.assertEqual(review.assess_crop(x, "local_ok", [])["repeated"], 0)

    def test_changed_raw_hash_fails_before_decoding(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            p = Path(tmp)/"raw.npz"
            p.write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "raw tensor hash"):
                decode(p, dict(raw_sha256=digest(b"original")))


class Evidence(unittest.TestCase):
    def setUp(self):
        self.report = review.REPORT
        self.details = [json.loads(x) for x in gzip.decompress((self.report/"trace.jsonl.gz")
                                                              .read_bytes()).splitlines()]

    def test_scope_and_replay(self):
        jobs, seeds, _, _ = prior()
        self.assertEqual((len(jobs), len(seeds)), (640, 160))
        self.assertEqual(sum(len(x["traces"]) for x in self.details), 282)
        self.assertEqual(sum(x["parent"] == "invalid" for x in self.details), 12)
        self.assertEqual(sum(x["local"] == "invalid" for x in self.details), 3)
        self.assertEqual(sum(x["full"] for x in self.details), 28)
        self.assertEqual(sum(x["parent"] == "invalid" and x["local"] == "ok" and x["best"]["iou"] >= .5
                             for x in self.details), 9)

    def test_raw_boundaries_already_outside(self):
        bad = [t for r in self.details for t in r["traces"] if t["stage"] == "invalid_coordinate"]
        self.assertEqual(len(bad), 3)
        self.assertEqual(sum(t["geometry"]["outside_photo"] for t in bad), 2)
        for t in bad:
            self.assertTrue(any(x < -1e-4 or x > 1.0001 for x in t["decoded"]["corners"]))
            self.assertTrue(0 < max(t["geometry"]["over_px"]) < 1)
            self.assertIsNone(t["geometry"]["strict"])

    def test_horse_is_explicitly_absent(self):
        rows = list(audit.stream_rows(audit.DEV / "dev40.jsonl"))
        _, boxes, checks = review.public_boxes(rows)
        target, = [r for r in self.details if r["state"] == "absent"]
        case = review.case_analysis(target, boxes[FOCUS], checks)
        self.assertGreater(case["result"]["iou"], .999)
        self.assertTrue(all(case["public"][0][f] > .98 for f in ["seed_iou", "repeat_iou"]))
        self.assertEqual(len(case["competing"]), 7)
        self.assertNotIn("cattle", detector.CLASSES)

    def test_counts_and_controls(self):
        with (self.report/"summary.tsv").open(encoding="utf8") as f:
            rows = [row for row in csv.DictReader(f, delimiter="\t") if row["subset"] == "all"]
        totals = [(int(x["eligible"]), int(x["repeated"])) for x in rows if x["threshold"] == "0.5"]
        self.assertEqual(totals, [(148, 146), (157, 155), (160, 158)])
        self.assertEqual([int(x["centered"]) for x in rows[:2]], [148, 69])
        self.assertEqual([int(x["whole_crop"]) for x in rows[:2]], [144, 36])


if __name__ == "__main__":
    unittest.main()
