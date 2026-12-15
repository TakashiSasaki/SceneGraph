"""Run inside the project, without live workers or writes outside coverage_plan."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import advance as report
import audit
import signals
from collect import HERE, load


def row(name):
    return next(r for r in audit.ledger() if r["condition_id"]=="development/"+name)


class TestProgress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Prefer the reproducible archive once published. Before publication exercise the live reader.
        path = HERE/"reports/progress-01/snapshot.json"
        cls.s = load(path) if path.is_file() else signals.collect(False)
        cls.records,cls.reqs = report.reconcile(cls.s, report.facts(cls.s))

    def test_separation(self):
        self.assertEqual(len(self.records),501)
        self.assertEqual(len(self.reqs),32)
        held = [r for r in self.records if r["split"]=="independent"]
        self.assertEqual(len(held),231)
        for r in held:
            self.assertEqual((r["判定"],r["当該行の記録"],r["開発参考"]),("独立実写不足","-","-"))
        self.assertEqual(sum(r["判定"]==report.GRANTED for r in self.records),5)
        self.assertTrue(all(r["最初の操作"] for r in self.records))

    def test_sources(self):
        def state(k):
            return report.assess(self.s,row(k))[0]
        self.assertEqual(state("record/K2/R3/D-G-local/-/-"),report.MEASURED)
        self.assertEqual(state("record/K0/R4/G+D-G-local/-/-"),report.RELATED)
        self.assertEqual(state("record/K3/R2/D-base/-/-"),report.MEASURED)
        self.assertEqual(state("record/K3/R2/D-geometry-base/-/-"),report.RELATED)
        self.assertEqual(state("search/K2/R2/D-geometry/I2/image-vector"),report.RELATED)
        self.assertEqual(state("search/K2/R6/Q+G+D/I1/lexical"),report.RELATED)
        self.assertEqual(state("search/K2/R3/D-G/I5/lexical"),"起点未接続")
        self.assertEqual(state("scope/-/-/subdivide2/-/-"),report.NONE)
        self.assertEqual(state("time/-/-/prefix/-/-"),report.MEASURED)
        self.assertEqual(state("diagnostic/-/-/history/-/-"),report.GRANTED)

    def test_terminal_is_not_success(self):
        for val,label in [({},report.NONE),({"planned":4},report.PENDING),({"planned":2,"ok":2},report.PARTIAL),
                          ({"running":2},report.PARTIAL),({"upstream_failed":4},report.BAD),
                          ({"truncated":3,"invalid":1},report.BAD),({"ok":4},report.RELATED)]:
            s = {"runs":{"box-requery-v2":{"by_condition":{"D":{"ok":570},"I6-Q":val}}}}
            self.assertEqual(report.tasks(s,"I6-Q")[0],label)
        x = {"outputs":{"R6-noD-Q":{"ok":1},"R6-noD-G":{"ok":1}},"paired":{"R6-noD":0}}
        self.assertEqual(report.output({"runs":{"trial":x}},["trial"],list(x["outputs"]))[0],report.BAD)
        self.assertIsNone(report.output({"runs":{"box-requery-v1":x}},["box-requery-v1"],list(x["outputs"])))

    def test_reference_limits(self):
        details = self.s["details"]
        self.assertEqual((details["max_original_ready"],details["dino_cutoffs"],details["vlm_cutoffs"]),(0,60,180))
        self.assertEqual((details["search3d-all-d-v1"],details["search3d-base-v1-failed"]),(7680,160))
        self.assertEqual((details["order"]["G/fields"],details["order"]["Q/fields"]),(6,2))
        self.assertEqual(self.s["temporal"]["counts"]["R2-low-K3"],570)
        self.assertEqual(self.s["temporal"]["counts"]["R2-D-K2_plus"],512)
        y = self.s["materials"]["inventory"]["ycb"]
        self.assertEqual((y["images"],y["masks"],y["objects"]),(24,240,120))

    def test_archive_replay_and_tampering(self):
        outputs = report.products(self.s)
        self.assertEqual(outputs,report.products(json.loads(outputs["snapshot.json"])))
        with TemporaryDirectory(dir=HERE) as tmp:
            folder = Path(tmp)/"archive"
            report.write(folder,outputs)
            report.replay(folder)
            with self.assertRaises(FileExistsError):
                report.write(folder,outputs)
            with (folder/"evidence.tsv").open("ab") as fp:
                fp.write(b"tamper")
            with self.assertRaises(ValueError):
                report.replay(folder)
            with self.assertRaises(ValueError):
                signals.checked_rows(folder/"evidence.tsv","0"*64)
        with self.assertRaises(ValueError):
            audit.destination("../escape")


if __name__=="__main__":
    unittest.main()
