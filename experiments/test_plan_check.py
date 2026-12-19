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

    def test_unpaired_checkpoint(self):
        rows = [dict(model="Q", run_id=f"r{n}", tiles="0", max_depth=str(n//2), frames="6",
                     mode=f"mode{i}") for n in range(4) for i in range(2)]
        paired = [dict(block="Q-t0-d0", graphs="24", ok="5", hits="3", paths="1")]
        queried = []

        def verify(name, cells):
            queried.append(name)
            if name == "r3":
                return None  # no checkpoint yet
            return [dict(x, images="6", ok="1", hits="2", two_typed="0") for x in cells]

        stats = p.score_totals(rows, paired, verify)
        self.assertEqual(queried, ["r2", "r3"])
        self.assertEqual(dict(stats), dict(graphs=36, ok=7, hits=7, paths=1, conditions=6, unpaired=2))
        paired.append(dict(block="Q-t0-d1", graphs="24", ok="2", hits="4", paths="0"))
        counts = p.score_totals(rows, paired, lambda *_: self.fail("double counted a pair"))
        self.assertEqual((counts["graphs"], counts["conditions"], counts["unpaired"]), (48, 8, 0))

    def test_checkpoint_gaps_and_bad_sizes(self):
        row = dict(model="G", run_id="test", mode="global", tiles="0", max_depth="1", frames="6")
        for trials in ([], [dict(row, images="3", ok="1")], [dict(row, images="6", ok="7")]):
            with self.assertRaises(ValueError):
                p.score_totals([row], [], lambda *_: trials)
        with self.assertRaises(ValueError):
            p.score_totals([row, row], [], lambda *_: None)
        with self.assertRaises(ValueError):
            p.score_totals([row], [dict(block="G-t0-d1", graphs="2")], lambda *_: None)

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
