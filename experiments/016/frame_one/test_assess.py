import unittest
from pathlib import Path
import tempfile

import assess as a
import run_one as o
from test_one import Dry


class ReadBack(unittest.TestCase):
    def test_pilot(self):
        root = a.EXP/"runs/tum-pilot-v1"
        samples = a.read(root/"manifest.json")["config"]["sources"]
        refs = {r["frame_id"]:r for r in samples}
        for arm in ("R1-Q","R1-G"):
            results, assets = a.read_out(root, arm, refs, False)
            self.assertEqual(len(results), 6)
            self.assertTrue(assets)
            for row in results.values():
                if row["outcome"] != "ok":
                    self.assertFalse(row["nodes"])
            if arm=="R1-Q":
                self.assertEqual(sum(x["outcome"]=="ok" for x in results.values()), 3)
            with self.assertRaises(ValueError):
                a.read_out(root, arm, refs, True)
            with self.assertRaises(ValueError):
                a.read_out(root, arm, {**refs, "absent":{}}, False)

    def test_replay(self):
        rows = o.records("tum","freiburg1_desk","shuffle")[:3]
        cfg = o.config("tum","freiburg1_desk","shuffle","Q",rows,{"mock":True})
        with tempfile.TemporaryDirectory(dir=a.HERE) as td:
            root = Path(td)
            j = o.configure(root,cfg)
            o.execute(j,cfg,rows,Dry())
            o.export(j,cfg)
            source = {r["frame_id"]:r for r in rows}
            result, _ = a.read_out(root,"R1-Q",source,True)
            self.assertEqual(len(result),3)
            with self.assertRaises(ValueError):
                a.read_out(root,"R1-Q",dict(reversed(list(source.items()))),True)
            next(root.glob("raw/*/*/input.json")).write_bytes(b"{}")
            with self.assertRaises(ValueError):
                a.read_out(root,"R1-Q",source,True)

    def test_absent(self):
        with self.assertRaises(KeyError):
            a.analyze([dict(frame_id="missing",selected=["K3"])],{},"K3","features",[])


if __name__ == "__main__":
    unittest.main()
