"""Tests of saved tables. No live model, media, experiment log or queue is required."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import advance
from collect import HERE, tab
import progress02


class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = HERE/"reports/progress-02"
        cls.s = progress02.replay(cls.root)
        cls.ext = cls.s["extra"]

    def test_preserved_replay(self):
        with patch("evidence02.collect",side_effect=AssertionError("must not access live logs")):
            self.assertEqual(self.s,progress02.replay(self.root))
            advance.replay(HERE/"reports/progress-01")

    def test_independence_and_counts(self):
        rows = tab(self.root/"ledger.tsv")
        self.assertEqual([r["condition_id"] for r in rows],
                         [r["condition_id"] for r in tab(HERE/"reports/progress-01/ledger.tsv")])
        independent = [r for r in rows if r["split"]=="independent"]
        self.assertEqual(len(independent),231)
        self.assertTrue(all(r["判定"]=="独立実写不足" and r["開発参考"]=="-" for r in independent))
        self.assertEqual(len(tab(self.root/"actions.tsv")),27)
        self.assertEqual(len(tab(self.root/"requirements.tsv")),33)
        self.assertIn("G07",{r["ID"] for r in tab(self.root/"requirements.tsv")})
        evidence = self.ext["photos"]
        self.assertEqual(evidence["total"],52)
        self.assertEqual(sum(evidence["clips"].values()),33)
        self.assertEqual(evidence["rack_boxes"],299)
        self.assertEqual((evidence["derived"],evidence["provisional"]),(12,12))

    def test_i5_plan_is_not_an_answer(self):
        rows = [r for r in tab(self.root/"ledger.tsv")
                if r["split"]=="development" and r["index"]=="I5" and r["recognition"]!="R2"]
        self.assertEqual(len(rows),12)
        self.assertEqual(sum(r["判定"]=="起点未接続" for r in rows),4)
        self.assertEqual(sum(r["判定"]==advance.RELATED for r in rows),8)
        self.assertEqual(self.ext["bridge"]["requests"],18462)
        self.assertEqual(self.ext["bridge"]["distinct"],5430)

    def test_current_and_past_denominators(self):
        self.assertEqual(self.ext["render"]["sets"]["control/R2-D"],[8,7])
        self.assertEqual(self.ext["render"]["sets"]["control/R2-low"],[10,9])
        self.assertEqual(self.ext["render"]["sets"]["model/R2-D"],[0,0])
        self.assertEqual(self.ext["render"]["changes"],142)
        self.assertEqual(self.ext["text"]["changes"],dict(added=0,removed=0))
        self.assertEqual(self.ext["book"]["word1"]["cut/all"],7)
        self.assertEqual(self.ext["book"]["word1"]["en3/all/keep"],4)
        self.assertEqual(self.ext["rack"]["results"]["gpu"]["single/R2-low"]["standard"],13)
        self.assertEqual(self.ext["rack"]["results"]["gpu"]["single/R2-low"]["geometry"],42)

    def test_ledger_states(self):
        for r in tab(self.root/"runs.tsv"):
            self.assertEqual(int(r["登録"]),sum(int(r[k]) for k in ("未開始","開始後未終端","終端")))
            self.assertEqual(int(r["終端"]),int(r["正常"])+int(r["他の終端"]))
            self.assertEqual(len(self.ext["live"]["active"].get(r["run"],[])),int(r["開始後未終端"]))
        for row in tab(self.root/"arms.tsv"):
            if row["run"]=="household-common-v1" and row["条件"] in self.ext["live"]["generated"]:
                key = self.ext["live"]["generated"][row["条件"]]
                self.assertEqual(key.get("checked",0),int(row["終端"]))
                self.assertLessEqual(key.get("nonempty",0),int(row["台帳正常"]))

    def test_reject_overwrite_and_changed_output(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            out = Path(tmp)/"copy"
            blobs = progress02.products(self.s)
            advance.write(out,blobs)
            with self.assertRaises(FileExistsError):
                advance.write(out,blobs)
            (out/"arms.tsv").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError,"replay failed"):
                progress02.replay(out)


if __name__=="__main__":
    unittest.main()
