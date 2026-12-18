"""Local tests for plan_check.py. No model access or experiment writes."""
from pathlib import Path
import tempfile
import unittest

import plan_check as p


class PlanTests(unittest.TestCase):
    def test_registry(self):
        src = [{"name": "a"}, {"name": "b"}]
        dst = [{"id": "b"}, {"id": "a"}]
        p.compare_ids(src, dst, "name", "id")
        for bad in (dst[:1], dst + dst, [dst[0]] * 2):
            with self.assertRaises(ValueError):
                p.compare_ids(src, bad, "name", "id")

    def test_no_shared_duplicate(self):
        repeated = [{"id": "a"}] * 2
        with self.assertRaises(ValueError):
            p.compare_ids(repeated, repeated, "id", "id")

    def test_queue_order(self):
        grid = [["grid", "check"], ["grid", "score"]]
        self.assertEqual(p.section([["init"], *grid, ["other"]], grid), (1, 3))
        for jobs in (grid[::-1], grid * 2, [grid[0], ["other"], grid[1]], grid[1:]):
            with self.assertRaises(ValueError):
                p.section(jobs, grid)

    def test_duration(self):
        a = dict(key="job1", pid=1, event="start", utc="2026-12-17T23:00:00+00:00",
                 job=["check", "r"])
        b = dict(a, event="done", utc="2026-12-18T09:00:00+09:00", exit=0)
        self.assertEqual(p.durations([a, b]), {"job1": 3600})
        for bad in ([b], [a, dict(b, pid=2)], [a, dict(b, exit=1)],
                    [a, dict(b, job=["other"])], [a, dict(b, event="error"), b]):
            self.assertEqual(p.durations(bad), {})
        with self.assertRaises(ValueError):
            p.durations([dict(a, utc=b["utc"]), dict(b, utc=a["utc"])])

    def test_costs(self):
        data = [(["check"], 70), (["grid", "a"], 1800), (["grid", "b"], 900),
                (["score", "other"], None)]
        self.assertEqual(p.block_time(data, {"a", "b"}), "0.75h")
        for ids in ({"q"}, {"b", "other"}):
            self.assertEqual(p.block_time(data, ids), "記録不足")

    def test_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for name in ("Q-t0-d0", "Q-t0-d2"):
                folder = path / "pairs" / name
                folder.mkdir(parents=True)
                (folder / "proof.json").touch()
                if name.endswith("d0"):
                    self.assertEqual(p.grid_blocks(path), [name])
            with self.assertRaises(ValueError):
                p.grid_blocks(path)


if __name__ == "__main__":
    unittest.main()
