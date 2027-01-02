"""Test the one-interval update with the actual frozen c2 records in a temporary directory."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import advance as a


END = "sg021-ego-g-20270103-c2"


class Interval(unittest.TestCase):
    def test_append_and_recheck_saved_bytes(self):
        # Use only intervals at or before this fixture even as new jobs are added.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cutoff = next(r["start"] for r in a.rows(a.HERE / "timing.tsv") if r["run"] == END)
            keep = {r["run"] for r in a.rows(a.HERE / "timing.tsv") if r["start"] <= cutoff}
            expected = {}
            for src in (a.STAGES, a.HERE / "timing.tsv", a.HERE / "first-requests.tsv", a.HERE / "continuations.tsv"):
                lines = src.read_bytes().splitlines(keepends=True)
                runs = [r["run"] for r in a.rows(src)]
                pairs = list(zip(runs, lines[1:], strict=True))
                dst = root / src.name
                expected[dst] = lines[0] + b"".join(line for run, line in pairs if run in keep)
                dst.write_bytes(lines[0] + b"".join(line for run, line in pairs if run in keep and run != END))
            (root / "completed.tsv").write_bytes(b"number\n")
            with patch.object(a, "HERE", root), patch.object(a, "STAGES", root / a.STAGES.name), \
                    patch.object(a.stage_pairs, "table") as build:
                with self.assertRaises(ValueError):
                    a.update(END)
                a.update(END, write=True)
                a.update(END)
                self.assertEqual(build.call_count, 2)
                for path, content in expected.items():
                    self.assertEqual(path.read_bytes(), content)
                with self.assertRaises(ValueError):
                    a.update("sg021-ego-g-20270103-c1", write=True)

    def test_conflicting_measurement_and_group_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.tsv"
            p.write_bytes(b"number\trun\tvalue\n1\ta\t1\n4\tz\t4\n")
            entry = dict(number=2, run="b", value=2)
            a.extend(p, entry, True, by_number=True)
            original = p.read_bytes()
            self.assertEqual([r["run"] for r in a.rows(p)], ["a", "b", "z"])
            with self.assertRaises(ValueError):
                a.extend(p, dict(entry, value=3), True, by_number=True)
            self.assertEqual(p.read_bytes(), original)

    def test_selection(self):
        with self.assertRaises(ValueError):
            list(a.colab.submissions("../not-a-run"))
        self.assertEqual([path.name for path, *_ in a.colab.submissions(END)], [END])


if __name__ == "__main__":
    unittest.main()
