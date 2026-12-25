"""Check annotation recovery, correspondence and the offline default."""
from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

import order_labels as labels


class LabelTests(unittest.TestCase):
    def test_git_only(self):
        with patch.object(labels, "fetch", side_effect=AssertionError("network access")):
            positives, absent = labels.labels("git")
            self.assertEqual((len(positives), sum(map(len, positives.values())), sum(map(len, absent.values()))),
                             (40, 88, 7))
            shots = labels.load_source()[3]
            with redirect_stdout(io.StringIO()):
                for phase in ("main", "dino"):
                    labels.check(phase, shots, positives, absent)

    def test_wrong_source_lines(self):
        positives, _ = labels.labels("git")
        absent = labels.read(labels.NEGATIVE)
        absent[0][2] = [42]
        with patch.object(labels, "official", return_value=(positives, absent)):
            with self.assertRaisesRegex(ValueError, "source lines"):
                labels.labels("offline")

    def test_repeated_negative(self):
        negatives = labels.read(labels.NEGATIVE)
        negatives[-1] = negatives[0]
        saved = labels.read
        with patch.object(labels, "read", side_effect=lambda p: negatives if p == labels.NEGATIVE else saved(p)):
            with self.assertRaisesRegex(ValueError, "repeated absence"):
                labels.labels("git")

    def test_mismatched_summary(self):
        shots = labels.load_source()[3]
        refs, absent = labels.labels("git")
        with patch.object(labels.audit, "table", return_value=b""):
            with self.assertRaisesRegex(ValueError, "different annotation totals"):
                labels.check("dino", shots, refs, absent)


if __name__ == "__main__":
    unittest.main()
