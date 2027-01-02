"""Offline tests only. No L4 observations are included here."""
from copy import deepcopy
import gzip
import json
import unittest

import compare_gpus as g
from compare_gpus import c


class GpuReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = c.HERE / "records" / g.REFERENCE
        cls.pc = json.loads(gzip.decompress(c.PC.read_bytes()))
        cls.info, cls.rows = g.load_run(cls.folder, "T4", cls.pc)

    def test_generation(self):
        source, plan = c.build(g.REFERENCE)
        self.assertEqual(gzip.decompress((self.folder / "source.py.gz").read_bytes()), source)
        self.assertEqual(plan, c.read(self.folder / "receipt.json")["request"])
        other, request = c.build(g.REFERENCE, "L4")
        self.assertEqual(source.replace(b"T4", b"L4"), other)
        self.assertEqual(request["machine_shape"], "L4")
        self.assertEqual(request["sha256"], c.sha(other))
        with self.assertRaises(ValueError):
            c.build(g.REFERENCE, "unrecognized")

    def test_t4_cannot_be_used_for_l4(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            g.compare(self.folder)
        files = {k: (self.folder / k).read_bytes() for k in c.FILES}
        _, plan = c.build(g.REFERENCE, "L4")
        with self.assertRaisesRegex(ValueError, "hardware"):
            c.measurements(g.REFERENCE, plan, self.pc, files)

    def test_temp_fixture_and_driver_rejection(self):
        # Exercise file parsing without invoking a VM. The fixture is never written to records.
        from pathlib import Path
        from tempfile import TemporaryDirectory

        rid = "sg022-fixed-test-fixture"
        data = {k: (self.folder / k).read_bytes() for k in c.FILES}
        report = json.loads(data["result.json"])
        report.update(run_id=rid, machine_shape="L4", device=["NVIDIA L4"],
                      driver=report["driver"].replace("Tesla T4", "NVIDIA L4"))
        blob = c.encoded(report)
        marker = f"RESULT {rid} {c.sha(blob)} success True bytes {len(blob)}"
        data["result.json"] = blob
        data["worker.log"] = f'GPU {report["driver"].strip()}\n{marker}\n'.encode()
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            for name, content in data.items():
                (folder / name).write_bytes(content)
            _, timings = g.compare(folder)
            self.assertEqual(len(timings), 12)
            self.assertTrue(all(r["l4_speed_ratio"] == 1 for r in timings))
            (folder / "worker.log").write_bytes(data["worker.log"].replace(b"NVIDIA L4", b"Tesla T4"))
            with self.assertRaisesRegex(ValueError, "GPU driver"):
                g.compare(folder)

    def test_ratio_and_filters(self):
        faster = deepcopy(self.rows)
        for r in faster:
            for k in ("http_s", "prompt_s", "decode_s"):
                r["colab"][k] *= .5
        faster[0]["colab"]["text"] = "different"
        faster[-1]["colab"]["generated"] += 1
        data = g.summarize(g.paired(self.rows, faster))
        self.assertTrue(all(r["l4_speed_ratio"] == 2 and r["l4_faster"] == r["n"] for r in data))
        self.assertEqual([r["n"] for r in data if r["model"] == "QG"], [128, 127, 16, 15])
        for mode, name in (("serial", "comparison.tsv"), ("direct", "direct-comparison.tsv")):
            import csv
            with (self.folder / name).open(encoding="utf8") as f:
                ref = next(r for r in csv.DictReader(f, delimiter="\t") if r["model"] == "QG" and r["subset"] == "all")
            match = next(r for r in data if r["task"] == mode and r["model"] == "QG" and r["subset"] == "all")
            self.assertAlmostEqual(match["t4_http_s"], float(ref["colab_total_s"]), places=5)

    def test_identity(self):
        for changed in (self.rows[:-1], list(reversed(self.rows)), [dict(self.rows[0], payload="other")] + self.rows[1:]):
            with self.assertRaises(ValueError):
                g.paired(self.rows, changed)
        dup = self.rows[:-1] + self.rows[:1]
        with self.assertRaises(ValueError):
            g.paired(dup, dup)


if __name__ == "__main__":
    unittest.main()
