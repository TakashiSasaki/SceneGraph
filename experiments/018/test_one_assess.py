"""Check direct R1 dependency tracking and graph replay without any model calls."""
import gzip
import json
import unittest
from unittest.mock import patch

import replay_one as r
import one_assess as o


class DirectSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q = o.script_jobs()
        cls.table = o.searches()
        cls.schedule = r.inputs()
        _, _, folder = next(o.plan(cls.q, 762))
        cls.folder = o.ROOT / folder
        cls.clocks = {f["frame_id"]: f["t_ms"] for f in r.assess.stream_rows(r.EXP / "ego_frames.jsonl")
                      if f["clip_id"] == cls.table[762]["clip"]}

    def refs(self):
        return json.loads(gzip.decompress((self.folder / "sources.json.gz").read_bytes()))

    def test_registered_jobs(self):
        modes = []
        for n, row in self.table.items():
            (a, x, p), (b, y, q) = o.plan(self.q, n)
            self.assertEqual((n, n + 1, y + ["--save"], p), (a, b, x, q))
            if max(o.needs(row)) > 482:
                modes.append(o.receipt(n, row))
        self.assertEqual(len(set(modes)), 82)
        self.assertEqual(o.receipt(844, self.table[844]).parent.name, "pc-one-678")
        self.assertEqual(o.receipt(846, self.table[846]).parent.name, "pc-one-681")
        with self.assertRaises(ValueError):
            o.receipt(762, self.table[762])

    def test_needs_unshuffled_and_fresh_inputs(self):
        self.assertEqual(o.needs(self.table[679]), [462, 678])
        self.assertEqual(o.needs(self.table[844]), [462, 482, 678])
        self.assertEqual(o.needs(self.table[846]), [462, 482, 681])
        wrong = dict(self.table[762], direct_needs="462")
        with self.assertRaises(ValueError):
            r.graphs(wrong, self.schedule, self.refs(), self.clocks)

    def test_different_command(self):
        changed = {**self.q, 680: self.q[683]}
        with self.assertRaises(ValueError):
            list(o.plan(changed, 679))

    def test_replay_real_records(self):
        self.assertEqual(r.check(self.q, 622, self.schedule), 60)
        self.assertEqual(r.check(self.q, 762, self.schedule), 80)

    def test_reject_wrong_origin_and_missing_frame(self):
        refs = self.refs()
        frame = next(iter(refs["False"]))
        refs["False"][frame][1] = "runs/other/output.json"
        with self.assertRaises(ValueError):
            r.graphs(self.table[762], self.schedule, refs, self.clocks)
        refs = self.refs()
        refs["True"][frame] = refs["False"].pop(frame)
        with self.assertRaises(ValueError):
            r.graphs(self.table[762], self.schedule, refs, self.clocks)
        with patch.object(r, "records", return_value=[]), self.assertRaises(ValueError):
            r.graphs(self.table[762], self.schedule, self.refs(), self.clocks)


if __name__ == "__main__":
    unittest.main()
