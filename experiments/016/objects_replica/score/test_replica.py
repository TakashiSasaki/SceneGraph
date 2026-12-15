"""Synthetic cases plus replay of the old set. Do not load replica labels or results."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import score_replica as s

A, B = [0, 0, .25, .25], [.50, .50, .75, .75]


def block(i, k, items):
    name = s.c.SOURCE[k]
    reqs = [s.g.b.tid("bare", i, j) if k == "S" else s.g.ident("bare", name, dict(id=i), j)
            for j in range(s.COST[k])]
    nodes = [dict(id=f"n{j}", label=label, bbox=rect, score=.9) for j, (label, rect) in enumerate(items, 1)]
    trace = [dict(**n, source=[0, 100+j], rank=j) for j, n in enumerate(nodes, 1)]
    return dict(status="ok", requests=reqs, nodes=nodes, trace=trace)


def trial(i="im1", **items):
    return {i: {"bare-"+name: block(i, k, items.get(k, [])) for k, name in s.c.SOURCE.items()}}


def ref(i="im1", boxes=(("book", A),), absent=("drawer",)):
    present = sorted({k for k, _ in boxes})
    return dict(id=i, boxes=[dict(label=k, bbox=r, occluded=False) for k, r in boxes],
                present=present, absent=list(absent), unknown=sorted(set(s.m.LABELS)-set(absent)-set(present)))


def snapshots(data):
    return s.project({i: dict(id=i) for i in data}, data)


def main(files):
    return {r["method"]: r for r in s.a.parsed(files["main.tsv"])}


class Tests(unittest.TestCase):
    def test_original(self):
        with TemporaryDirectory(dir=s.HERE) as temp, patch.object(s, "OUT", Path(temp).resolve()):
            old = s.reference(True)
            self.assertEqual(old["input_records"], 224)
            self.assertEqual(old["compared"]["matches.tsv.gz"], 7*127*3)
            self.assertEqual(old["compared"]["guard.tsv"], 112)
            rows = main({"main.tsv": (s.OUT/"reference/main.tsv").read_bytes()})
            self.assertEqual([(rows[k]["matched"], rows[k]["absent_emitted"]) for k in ("S", "S+T", "guard+T")],
                             [("68", "37"), ("71", "37"), ("69", "34")])

    def test_dynamic_denominator_and_normal_empty(self):
        data = trial(S=[("drawer", A), ("chair", B)], T=[("book", A)]) | trial("im2")
        files = s.evaluate(snapshots(data), [ref(), ref("im2", (), ())])
        rows = main(files)
        self.assertEqual(len(rows), 8)
        self.assertEqual([rows["S"][k] for k in ("images", "positive_images", "unknown_pairs",
                         "unknown_emitted", "absent_pairs", "absent_emitted")], ["2", "1", "18", "1", "1", "1"])
        self.assertEqual(rows["guard"]["predictions"], "1")
        self.assertEqual(rows["S+T"]["complete"], "1")
        self.assertEqual(rows["guard+T"]["cleared_absent"], "1")
        self.assertEqual(json.loads(files["criteria.json"]),
            dict(S_plus_T=True, guard_plus_T=True, evaluable=True, guard_keeps_every_S_match=None))

    def test_guard_preserves_confirmed_and_uncontested(self):
        data = trial(S=[("drawer", A), ("chair", B)], B=[("drawer", A)], T=[("book", A)])
        x = snapshots(data)["im1"]
        self.assertEqual(x["guarded_out"], {})
        self.assertEqual(x["selected"]["guard"], ["S/n1", "S/n2"])
        self.assertEqual(x["selected"]["S-any"], ["S/n1"])

    def test_no_truth_is_not_absence(self):
        data = trial(S=[("drawer", A)])
        files = s.evaluate(snapshots(data), [ref(boxes=(), absent=())])
        self.assertEqual(main(files)["S"]["absent_emitted"], "0")
        self.assertIsNone(json.loads(files["criteria.json"])["guard_plus_T"])
        for key in ("matches.tsv.gz", "absent.tsv.gz", "changes.tsv", "guard_vs_plus.tsv"):
            self.assertEqual(s.a.parsed(files[key]), [])

    def test_no_double_credit(self):
        data = trial(S=[("book", A)], T=[("book", A)])
        files = s.evaluate(snapshots(data), [ref(boxes=(("book", A), ("book", A)))])
        self.assertEqual(main(files)["S+T"]["matched"], "1")
        self.assertEqual(main(files)["S+T"]["skipped_duplicate"], "1")

    def test_guard_frees_last_slot(self):
        data = trial(S=[("drawer", A)]+[("chair", B)]*23, T=[("book", A)])
        files = s.evaluate(snapshots(data), [ref()])
        self.assertEqual(main(files)["S+T"]["matched"], "0")
        self.assertEqual(main(files)["guard+T"]["matched"], "1")
        change, = s.a.parsed(files["guard_vs_plus.tsv"])
        self.assertEqual((change["change"], change["reason"], change["source_uid"]), ("gain", "at_cap", "T/n1"))

    def test_guard_loss_is_reported(self):
        files = s.evaluate(snapshots(trial(S=[("book", A)], T=[("drawer", A)])), [ref()])
        change, = s.a.parsed(files["guard_vs_plus.tsv"])
        self.assertEqual((change["change"], change["reason"]), ("loss", "veto"))
        result = json.loads(files["criteria.json"])
        self.assertFalse(result["guard_keeps_every_S_match"])
        self.assertFalse(result["guard_plus_T"])

    def test_reject_changes(self):
        for broken in [dict(status="upstream_failed"), dict(requests=["wrong"]), dict(nodes=[{}, {}]*13)]:
            data = trial()
            data["im1"]["bare-ten"].update(broken)
            with self.assertRaises(ValueError):
                snapshots(data)
        data = trial()
        del data["im1"]["bare-two"]
        with self.assertRaises(ValueError):
            snapshots(data)

    def test_reject_duplicate_or_missing_annotation(self):
        wrong = ref()
        wrong["unknown"].remove("chair")
        for refs in ([], [ref(), ref()], [wrong], [ref("other")], [ref(absent=("book",))]):
            with self.assertRaises(ValueError):
                s.evaluate(snapshots(trial()), refs)

    def test_reject_overlap(self):
        im = dict(id="one", sha256="abc")
        for q in (dict(im), dict(im, id="two"), dict(im, sha256="def")):
            with self.assertRaises(ValueError):
                s.cohort([im], [q])
            with self.assertRaises(ValueError):
                s.cohort([im, q], [])

    def test_mock_replica_path(self):
        # Use only the fake verifier, references and candidate artifacts in the scoped directory.
        with TemporaryDirectory(dir=s.HERE) as temp:
            folder = Path(temp).resolve()
            media, output = folder/"media", folder/"reports"
            media.mkdir()
            reports = folder/"record/reports"
            reports.mkdir(parents=True)
            manifest = dict(plan=s.PLAN)
            for name, r in [("images.jsonl", dict(id="im1", sha256="abc")),
                            ("candidate_order.json", {}), ("evaluation.jsonl", ref())]:
                (media/name).write_bytes(s.packed(r)+b"\n")
                manifest[name] = s.sha(media/name)
            (folder/"media_lock.json").write_bytes(s.packed(manifest))
            archive = trial(S=[("book", A)])
            receipt = dict(images=1, outputs=4, calls=18, source=manifest["images.jsonl"], cfg=s.CFG)
            (reports/"receipt.json").write_bytes(s.packed(receipt))
            fake = SimpleNamespace(HERE=folder/"record", g=s.g, verify=lambda: (archive, receipt))

            def check_frozen(*args, **kwargs):
                self.assertTrue((output/"predictions/lock.json").is_file())

            with patch.multiple(s, HERE=folder, MEDIA=media, RECORD=fake.HERE, OUT=output), \
                 patch.object(s, "reference", return_value={}), patch.dict(sys.modules, replica=fake), \
                 patch("subprocess.run", side_effect=check_frozen), patch("builtins.print"), \
                 patch.object(sys, "path", list(sys.path)):
                s.score(True)
                s.score(False)
                (media/"evaluation.jsonl").write_bytes(b"{}\n")
                with self.assertRaisesRegex(ValueError, "evaluation"):
                    s.score(True)
                (output/"predictions/lock.json").write_bytes(b"{}\n")
                with self.assertRaisesRegex(ValueError, "lock.json"):
                    s.score(True)


if __name__ == "__main__":
    unittest.main()
