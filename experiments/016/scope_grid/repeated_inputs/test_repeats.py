import json
import tempfile
from pathlib import Path
import unittest
from repeats import analyze, server


def call(i, output="a", key="first", outcome="ok", trial="trial1"):
    return dict(attempt=i, key=key, output=output, outcome=outcome, seconds=2*i,
                stage="objects", task=str(i), run=trial, utc=str(i))


class RepeatTests(unittest.TestCase):
    def summarize(self, *rows):
        totals, cases, n = analyze(rows)
        all_calls, = [x for x in totals if x["run"] == x["stage"] == "all"]
        return all_calls, cases, n

    def test_order_and_changes(self):
        counts, cases, n = self.summarize(call(3, trial="trial2"), call(2, output="b"), call(1))
        self.assertEqual([c["first"] for c in cases], [1, 1])
        self.assertEqual([c["matched"] for c in cases], [0, 1])
        self.assertEqual(n, 1)
        self.assertEqual(counts["repeat_seconds"], 10)
        self.assertEqual(counts["same_ok_seconds"], 6)
        self.assertEqual(counts["across_runs"], 1)
        self.assertEqual(counts["changed_after_ok"], 1)

    def test_failures(self):
        counts, _, n = self.summarize(call(1, outcome="invalid"), call(2, outcome="invalid"))
        self.assertEqual(n, 0)
        self.assertEqual(counts["same_seconds"], 4)
        self.assertEqual(counts["same_ok_seconds"], 0)

    def test_split_and_duplicates(self):
        counts, _, _ = self.summarize(call(1), call(2, key="different"))
        self.assertEqual(counts["repeats"], 0)
        with self.assertRaises(ValueError):
            self.summarize(call(1), call(1))

    def test_server(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)

            def key(port, marker, context, name):
                (p / "start.json").write_text(json.dumps({"cmd": ["serve", "--port", port, "-c", context]}))
                (p / "props.json").write_text(json.dumps({"media_marker": marker, "model_path": name}))
                return server(p)

            a = key("1234", "x", 4096, "model_a")
            self.assertEqual(a, key("4321", "y", 4096, "model_a"))
            self.assertNotEqual(a, key("4321", "y", 8192, "model_a"))
            self.assertNotEqual(a, key("4321", "y", 4096, "model_b"))


if __name__ == "__main__":
    unittest.main()
