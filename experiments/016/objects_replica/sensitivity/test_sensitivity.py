"""Use the approved ID table and synthetic data. Never perform the actual replica scoring."""
import contextlib
import gzip
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


p = module("sensitivity_check", Path(__file__).resolve().with_name("profile.py"))
s = p.s
f = module("synthetic_replica", p.SCORE/"test_replica.py")


def exercise_case(change=True):
    effect = dict(S=[("drawer", f.A)], T=[("book", f.A)])
    keep = dict(S=[("book", f.A)]) if change else effect
    data = f.trial(p.OMIT, **effect) | f.trial("retain", **keep)
    frozen = f.snapshots(data)
    refs = [f.ref(i) for i in data]
    full = s.evaluate(frozen, refs)
    return dict(full=full, **p.subset(frozen, refs, full, p.OMIT))


class Sensitivity(unittest.TestCase):
    def test_fixed_ids_only(self):
        images, info, _ = p.preflight()
        self.assertEqual(len(images), 60)
        self.assertEqual(info, dict(excluded=p.OMIT, matched_rows=2, unique_images=1))
        self.assertEqual(p.sha(s.OUT/"reference/receipt.json"), p.REFERENCE)

    def test_profile_not_display(self):
        a = dict(comparison_group="replica60", comparison_id=p.OMIT, same_author_profile=True)
        ignored = [dict(a, comparison_id="two", same_author_display=True, same_author_profile=False),
                   dict(a, comparison_group="other", comparison_id="three")]
        self.assertEqual(p.exclusion([a, a]+ignored, {p.OMIT})["matched_rows"], 2)
        for rows in ([], ignored, [a, dict(a, comparison_id="other")], [dict(a, same_author_profile=1)]):
            with self.assertRaises(ValueError):
                p.exclusion(rows, {p.OMIT, "other"})
        with self.assertRaises(ValueError):
            p.exclusion([a], {"other"})

    def test_switch(self):
        groups = exercise_case()
        verdict = p.compare(groups)
        self.assertEqual(verdict["changed"], dict(evaluable=False, S_plus_T=True, guard_plus_T=True,
                                                   guard_keeps_every_S_match=False))
        self.assertTrue(verdict["full"]["S_plus_T"])
        self.assertFalse(verdict["retained"]["S_plus_T"])
        self.assertIn("判定に変化あり", p.report(groups, verdict, p.OMIT).decode())
        self.assertEqual(len(verdict["directions"]), 8)
        plus = verdict["directions"][1]
        self.assertEqual(plus["direction_changes"], "matched|complete")
        rows = p.method_rows(groups["omitted"])
        self.assertEqual(rows["guard+T"]["gain"], 1)
        self.assertEqual(rows["guard+T"]["cleared_absent"], 1)
        self.assertEqual(rows["guard+T"]["unknown_pairs"], 8)

    def test_stability(self):
        groups = exercise_case(False)
        verdict = p.compare(groups)
        self.assertFalse(any(verdict["changed"].values()))
        self.assertTrue(all(r["direction_changes"] == "-" for r in verdict["directions"]))
        self.assertIn("判定に変化なし", p.report(groups, verdict, p.OMIT).decode())

    def test_shift_to_undefined(self):
        data = f.trial(p.OMIT, S=[("book", f.A)]) | f.trial("other")
        refs = [f.ref(p.OMIT), f.ref("other", boxes=(), absent=())]
        frozen = f.snapshots(data)
        full = s.evaluate(frozen, refs)
        verdict = p.compare(dict(full=full, **p.subset(frozen, refs, full, p.OMIT)))
        self.assertTrue(verdict["changed"]["evaluable"])
        self.assertIsNone(verdict["retained"]["S_plus_T"])

    def test_invalid_subset(self):
        data = f.trial(p.OMIT) | f.trial("other")
        refs = [f.ref(p.OMIT), f.ref("other")]
        frozen = f.snapshots(data)
        full = s.evaluate(frozen, refs)
        full["images.tsv.gz"] = b"id\nunknown\n"
        with self.assertRaisesRegex(ValueError, "individual evidence"):
            p.subset(frozen, refs, full, p.OMIT)
        groups = exercise_case()
        groups["omitted"] = groups["full"]
        with self.assertRaisesRegex(ValueError, "nonadditive"):
            p.compare(groups)

    def test_primary_replay_and_no_overwrite(self):
        with contextlib.redirect_stdout(io.StringIO()), TemporaryDirectory(dir=p.HERE) as tmp:
            root = Path(tmp).resolve()
            media, record, out = root/"media", root/"record", root/"primary"
            media.mkdir()
            (record/"reports").mkdir(parents=True)
            (out/"reference").mkdir(parents=True)
            archive = f.trial(p.OMIT, S=[("book", f.A)]) | f.trial("other", T=[("book", f.A)])
            images = {i: dict(id=i) for i in archive}
            refs = [f.ref(i) for i in images]
            labels = b"".join(p.packed(r)+b"\n" for r in refs)
            (media/"evaluation.jsonl").write_bytes(labels)
            manifest = {"images.jsonl": "fake", "evaluation.jsonl": p.digest(labels)}
            data = b"".join(p.packed(dict(id=i, method=k, **row))+b"\n"
                            for i, rows in archive.items() for k, row in rows.items())
            path = record/"reports/records.jsonl.gz"
            path.write_bytes(gzip.compress(data))
            receipt = dict(source="fake", cfg=s.CFG, files={path.name: p.sha(path)}, images=2, calls=36, outputs=8)
            (record/"reports/receipt.json").write_bytes(p.packed(receipt))
            ref = out/"reference/receipt.json"
            ref.write_bytes(b"{}")
            with patch.multiple(s, OUT=out, RECORD=record, MEDIA=media), \
                 patch.multiple(p, HERE=root, REFERENCE=p.sha(ref)), \
                 patch.object(p, "preflight", return_value=(images, dict(excluded=p.OMIT), manifest)):
                frozen, seal = s.freeze(images, archive, receipt, {}, True)
                files = s.evaluate(frozen, refs)
                original = dict(lock=p.digest(seal), media=manifest, hashes=s.sealed_files(files))
                files["receipt.json"] = p.packed(original)+b"\n"
                p.store(out/"scores", files, True)
                snapshot = {f: p.sha(f) for f in out.rglob("*") if f.is_file()}
                p.execute(True)
                p.execute(False)
                self.assertEqual(snapshot, {f: p.sha(f) for f in out.rglob("*") if f.is_file()})
                self.assertEqual(json.loads((root/"reports/comparison.json").read_text())["full"],
                                 json.loads(files["criteria.json"]))
                (root/"reports/RESULTS.md").write_text("tamper")
                with self.assertRaisesRegex(ValueError, "report mismatch"):
                    p.execute(True)
                (out/"scores/main.tsv").write_text("tamper")
                with self.assertRaisesRegex(ValueError, "main.tsv"):
                    p.execute(False)
                path.write_bytes(b"")
                with self.assertRaisesRegex(ValueError, "archive changed"):
                    p.execute(False)


if __name__ == "__main__":
    unittest.main()
