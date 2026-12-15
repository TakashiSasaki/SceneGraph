import csv
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import blind as b
import examples
import score


def candidate(j, label, x0=0, x1=1):
    return dict(label=label, score=.99-.01*j, bbox=[x0, 0, x1, 1], source=[b.rec.LABELS.index(label), j])


def batch(nodes):
    return dict(sequence=nodes, selection={policy: b.suppress(nodes, policy) for policy in b.POLICIES})


class Policies(unittest.TestCase):
    def test_fixed_cap_and_refill(self):
        pool = [candidate(1, "book"), candidate(2, "shelf"), candidate(3, "chair", 0, .4)]
        fixed = b.suppress(pool, "80-fixed", 2)
        refill = b.suppress(pool, "80-refill", 2)
        self.assertEqual(fixed["kept"], ["2.1"])
        self.assertEqual(refill["kept"], ["2.1", "7.3"])
        self.assertEqual(refill["refill"], 1)
        self.assertEqual(refill["suppressed"]["3.2"]["by"], "2.1")
        self.assertEqual(b.suppress(pool, "keep", 2)["kept"], ["2.1", "3.2"])

    def test_identity_and_inclusive_cross_iou(self):
        pool = [candidate(1, "book"), candidate(2, "book"), candidate(3, "chair", 0, .8)]
        self.assertEqual(len(b.suppress(pool, "80-refill")["kept"]), 2)
        self.assertEqual(len(b.suppress(pool, "90-refill")["kept"]), 3)

    def test_removed_row_cannot_suppress_next(self):
        pool = [candidate(1, "book", 0, .8), candidate(2, "shelf", .08, .88),
                candidate(3, "chair", .16, .96)]
        self.assertEqual(b.suppress(pool, "80-refill")["kept"], ["2.1", "7.3"])

    def test_score_is_strict_and_boundaries_follow_nms(self):
        p = dict(id="x", width=100, height=100)
        rows = []
        for j, (s, x) in enumerate(((.3, 30), (.31, 50), (.8, -2), (.6, -.5))):
            rows.append(dict(index=j, score=s, xyxy=[x, 0, x+12, 12], decoded={"0.25": "book"}))
        preds = [dict(width=100, height=100, image_sha256="a", min_box_threshold=.2,
                      rows=rows if j == 2 else []) for j in range(10)]
        x = b.block(p, "bare", 30, preds)
        self.assertEqual(x["states"]["2.0"], "below_threshold")
        self.assertEqual(x["states"]["2.2"], "reject")
        self.assertEqual(x["states"]["2.3"], "nms")
        self.assertEqual(x["selection"]["keep"]["kept"], ["2.1"])

    def test_clipping_is_inclusive_one_pixel(self):
        corrected = b.rec.boundary.corrected
        self.assertEqual(corrected([-1, 0, 20, 50], 100, 100, "clip1px")[0], [0, 0, .2, .5])
        self.assertIsNone(corrected([-1.00001, 0, 20, 50], 100, 100, "clip1px")[0])

    def test_localization_is_distinct_and_unknown_is_not_absent(self):
        ref = dict(id="x", boxes=[dict(label="book", bbox=[0,0,1,1])],
                   present=["book"], unknown=["shelf"], absent=["chair"])
        result = score.image(ref, batch([candidate(0, "shelf")]), "keep")
        self.assertEqual(result["geometry"], 1)
        self.assertEqual(result["hits"], {})
        self.assertEqual(result["results"][.5].emitted, set())

    def test_one_prediction_cannot_explain_two_instances(self):
        ref = dict(id="x", boxes=[dict(label="book", bbox=[0,0,1,1])]*2,
                   present=["book"], unknown=[], absent=[])
        result = score.image(ref, batch([candidate(0, "book")]), "keep")
        self.assertEqual(len(result["hits"]), 1)
        self.assertEqual(result["geometry"], 1)

    def test_existing_outputs_not_overwritten(self):
        with tempfile.TemporaryDirectory(dir=b.HERE) as tmp:
            p = Path(tmp)/"report"
            b.publish(p, {"x": b"original"}, True)
            with self.assertRaisesRegex(ValueError, "changed report"):
                b.publish(p, {"x": b"second"}, True)
            self.assertEqual((p/"x").read_bytes(), b"original")


class Evidence(unittest.TestCase):
    def test_checksums(self):
        b.official()
        root = b.OUT/"scores"
        seal = json.loads((root/"receipt.json").read_bytes())
        for name, expected in seal["decoded_sha256"].items():
            examples.checked(root/name, expected)

    def test_210_conditions(self):
        with (b.OUT/"scores/summary.tsv").open(encoding="utf8") as f:
            rows = {r["condition"]: r for r in csv.DictReader(f, delimiter="\t")}
        self.assertEqual(len(rows), 210)
        for r in rows.values():
            self.assertEqual((r["images"], r["boxes"], r["absent_pairs"]), ("56", "127", "42"))
            self.assertGreaterEqual(int(r["geometry50"]), int(r["matched"]))
        self.assertEqual((rows["bare-30-keep"]["matched"], rows["bare-30-keep"]["absent_emitted"]), ("68","37"))
        self.assertEqual((rows["bare-30-80-refill"]["matched"], rows["bare-30-80-refill"]["absent_emitted"]),
                         ("48","16"))
        self.assertFalse(any(int(v["matched"]) >= 68 and int(v["absent_emitted"]) < 37 for v in rows.values()))

    def test_strictly_cumulative_scoring(self):
        path = b.OUT/"predictions/pools.jsonl.gz"
        data = gzip.decompress(path.read_bytes())
        self.assertEqual(b.digest(data), b.read(path.parent/"lock.json")["serialized_sha256"])
        n = 0
        for line in data.splitlines():
            block = json.loads(line)
            n += 1
            for cut in b.CROSS:
                before = block["selection"][f"{cut}-fixed"]["kept"]
                after = block["selection"][f"{cut}-refill"]["kept"]
                self.assertEqual(before, after[:len(before)])
        self.assertEqual(n, 1680)

    def test_loss_details(self):
        rows = examples.extract()
        self.assertEqual(len({(r["id"],r["gt"]) for r in rows}), 20)
        self.assertEqual(sum(r["state"] == "absent" for r in rows), 4)
        self.assertTrue(all(r["overlap"] > .97 for r in rows))


if __name__ == "__main__":
    unittest.main()
