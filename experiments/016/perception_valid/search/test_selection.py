"""Keep the annotation family distinct from the sampling policy (no video needed)."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import score_valid as scoring


class Selection(unittest.TestCase):
    def setUp(self):
        self.ids = ["a", "b"]
        self.clock = dict.fromkeys(self.ids)
        self.records = [dict(video="b", family="bag-box"), dict(video="a", family="book-bag")]
        self.meta = {"selected": dict.fromkeys(self.ids, "valid-stratified")}
        self.audit = {"round_order": [["b", "bag-box"], ["a", "book-bag"]],
                      "assigned": {"book-bag": ["a", "c"], "bag-box": ["b"]}}

    def validate(self):
        scoring.check_selection(self.records, self.clock, self.meta, self.audit, self.ids)

    def test_sampling_order_is_not_id_order(self):
        self.validate()
        self.records.reverse()
        self.validate()

    def test_sampling_method_is_not_family(self):
        self.meta["selected"]["a"] = "book-bag"
        with self.assertRaisesRegex(ValueError, "method"):
            self.validate()

    def test_wrong_family(self):
        self.records[0]["family"] = "book-bag"
        with self.assertRaisesRegex(ValueError, "families"):
            self.validate()

    def test_unassigned_family(self):
        self.audit["assigned"]["book-bag"] = ["c"]
        with self.assertRaisesRegex(ValueError, "families"):
            self.validate()

    def test_duplicate_reference(self):
        self.records.append(self.records[0])
        with self.assertRaisesRegex(ValueError, "IDs"):
            self.validate()

    def test_duplicate_selection(self):
        self.audit["round_order"].append(self.audit["round_order"][0])
        with self.assertRaisesRegex(ValueError, "IDs"):
            self.validate()

    def test_missing_or_replaced_video(self):
        del self.clock["a"]
        with self.assertRaisesRegex(ValueError, "IDs"):
            self.validate()
        self.clock["c"] = None
        with self.assertRaisesRegex(ValueError, "IDs"):
            self.validate()

    def test_changed_inputs_fail_before_scoring(self):
        with TemporaryDirectory() as d, patch.object(scoring, "MEDIA", Path(d)):
            p = Path(d)
            (p / ".local").mkdir()
            refs = p / ".local/reference.jsonl"
            refs.write_bytes(b"".join(scoring.packed(dict(row, metadata=dict(
                video_id=row["video"], split="valid", is_cup_game=False))) + b"\n"
                for row in self.records))
            audit = p / ".local/selection_audit.json"
            audit.write_bytes(scoring.packed(self.audit))
            ids = p / "selected_ids.txt"
            ids.write_bytes(b"a\nb\n")
            (p / "sampling.json").write_bytes(scoring.packed(dict(
                self.meta, reference=scoring.sha(refs), split="valid",
                selection_audit_sha256=scoring.sha(audit), video_ids=scoring.sha(ids))))
            (p / "frame_exceptions.json").write_bytes(b"{}")
            with patch.object(scoring.s, "validate_lengths") as lengths:
                self.assertEqual(len(scoring.load_refs(self.clock)), 2)
                for file in (refs, audit, ids):
                    original = file.read_bytes()
                    file.write_bytes(original + b" ")
                    with self.subTest(path=file.name), self.assertRaises(ValueError):
                        scoring.load_refs(self.clock)
                    file.write_bytes(original)
                lengths.assert_called_once()


if __name__ == "__main__":
    unittest.main()
