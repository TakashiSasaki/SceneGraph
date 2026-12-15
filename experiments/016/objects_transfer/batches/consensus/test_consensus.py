import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path

import consensus as c


def node(uid, label="shelf", left=0., right=1.):
    return dict(uid=uid, id=uid.split("/")[1], label=label, bbox=[left,0.,right,1.], score=.6)


class Policy(unittest.TestCase):
    def test_cannot_certify_two_items_with_one_word(self):
        a = [node("S/n1"), node("S/n2")]
        b = [node("B/n1")]
        self.assertEqual(len(c.confirmations(a, b)), 1)

    def test_match_label_and_inclusive_overlap(self):
        a = [node("S/n1")]
        self.assertEqual(c.confirmations(a, [node("T/n1", "bookcase")]), {})
        self.assertEqual(c.confirmations(a, [node("T/n1", right=.4999)]), {})
        self.assertEqual(c.confirmations(a, [node("T/n1", right=.5)])["S/n1"]["iou"], .5)

    def test_guard_requires_an_actual_conflict(self):
        s = [node("S/n1")]
        no = {"S/n1": {}}
        self.assertEqual(c.guard(s, no, []), {})
        self.assertEqual(c.guard(s, no, [node("T/n1")]), {})
        self.assertEqual(c.guard(s, no, [node("T/n1", "book", right=.799)]), {})
        self.assertIn("S/n1", c.guard(s, no, [node("T/n1", "book", right=.8)]))

    def test_one_confirmation_protects_from_veto(self):
        s = [node("S/n1")]
        for source in "BFT":
            why = {"S/n1": {source: dict(uid=source+"/n1", iou=.5)}}
            self.assertEqual(c.guard(s, why, [node("T/n9", "book")]), {})

    def test_priority_is_not_score_order(self):
        primary = [dict(node("B/n1"), score=.31)]
        extra = [dict(node("S/n1"), score=.99), node("S/n2", "book"), node("S/n3", "desk")]
        out, reasons = c.add(primary, extra, cap=2)
        self.assertEqual([x["uid"] for x in out], ["B/n1", "S/n2"])
        self.assertEqual([x["action"] for x in reasons.values()], ["duplicate", "admit", "at_cap"])

    def test_extras_do_not_count_twice(self):
        out, reasons = c.add([], [node("S/n1"), node("S/n2", right=.5), node("S/n3", right=.4)])
        self.assertEqual([n["uid"] for n in out], ["S/n1", "S/n3"])
        self.assertEqual(reasons["S/n2"]["uid"], "S/n1")

    def test_source_failure_is_not_empty(self):
        with self.assertRaises(ValueError):
            c.tagged("B", dict(trace=[], nodes=[], status="invalid"))

    def test_tamper_does_not_overwrite(self):
        with tempfile.TemporaryDirectory(dir=c.HERE) as d:
            path = Path(d)/"dummy"
            c.store(path, {"e": b"1"}, True)
            with self.assertRaises(ValueError):
                c.store(path, {"e": b"2"}, True)
            self.assertEqual((path/"e").read_bytes(), b"1")


class Archive(unittest.TestCase):
    def test_saved_sources(self):
        c.upstream()
        path = c.REPORTS/"predictions"
        seal = c.read(path/"lock.json")
        data = gzip.decompress((path/"ledger.jsonl.gz").read_bytes())
        self.assertEqual(seal["sha256"], c.digest(data))
        self.assertEqual(len(data.splitlines()), 56)
        for row in map(json.loads, data.splitlines()):
            self.assertEqual(row["selected"].keys(), c.USED.keys())
            for codes in "BFT":
                ids = [v[codes]["uid"] for v in row["links"].values() if codes in v]
                self.assertEqual(len(ids), len(set(ids)))
            self.assertFalse(set(row["guarded_out"]) & set(row["selected"]["S-any"]))
            self.assertEqual(row["selected"]["guard+T"][:len(row["before_add"])], row["before_add"])
            for k in c.USED:
                keep = row["selected"][k]
                self.assertLessEqual(len(keep), 24)
                self.assertEqual(len(keep), len(set(keep)))
                self.assertTrue(all(x[0] in c.USED[k] for x in keep))
                if k in ("B+S-FT", "T+S-BF"):
                    names = k.split("-")[1]
                    self.assertTrue(all(row["links"][v].keys() & set(names)
                                        for v in keep if v.startswith("S/")))

    def test_aggregate_and_instance_gains(self):
        root = c.REPORTS/"scores"
        with (root/"main.tsv").open(encoding="utf8") as f:
            summary = {r["method"]: r for r in csv.DictReader(f, delimiter="\t")}
        self.assertEqual(len(summary), 14)
        selected = [k for k, v in summary.items() if int(v["matched"]) >= 68 and int(v["absent_emitted"]) < 37]
        self.assertEqual(selected, ["guard+T"])
        with (root/"changes.tsv").open(encoding="utf8") as f:
            changes = [x for x in csv.DictReader(f, delimiter="\t") if x["method"] == "guard+T"]
        self.assertEqual(sorted(r["label"] for r in changes if r["change"] == "lost"), ["box","drawer"])
        self.assertEqual(sorted(r["label"] for r in changes if r["change"] == "new"), ["chair","drawer","drawer"])
        self.assertEqual(len(changes), len({(r["id"], r["gt"]) for r in changes}))

    def test_result_hashes(self):
        root = c.REPORTS/"scores"
        for name, expected in c.read(root/"receipt.json")["hashes"].items():
            raw = (root/name).read_bytes()
            self.assertEqual(c.digest(gzip.decompress(raw) if name.endswith(".gz") else raw), expected)


if __name__ == "__main__":
    unittest.main()
