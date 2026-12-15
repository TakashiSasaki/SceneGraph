"""Regression tests for the third immutable snapshot. No model, media, dispatcher or GPU required."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import advance
import collect03
import progress02
import progress03
from collect import HERE,EXP,tab


class TestSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=HERE/"reports/progress-03"
        cls.snap=progress03.replay(cls.root)
        cls.data=tab(cls.root/"ledger.tsv")
        cls.added=cls.snap["added"]

    def test_replay_saved_only(self):
        original=Path.open
        def guard(p,*args,**kwargs):
            if not (p.is_relative_to(HERE) or p.resolve()==EXP/"conditions.tsv"):
                raise AssertionError("live read "+str(p))
            return original(p,*args,**kwargs)
        with patch.object(collect03,"record",side_effect=AssertionError("new capture")),patch.object(Path,"open",guard):
            self.assertEqual(self.snap,progress03.replay(self.root))
            progress02.replay(HERE/"reports/progress-02")
            advance.replay(HERE/"reports/progress-01")

    def test_media(self):
        counts=Counter()
        sources={r["path"] for r in tab(self.root/"files.tsv")}
        for row in tab(self.root/"materials.tsv"):
            counts[row["単位"]]+=int(row["件数"])
            self.assertTrue(set(row["照合表"].split(","))<=sources)
        self.assertEqual(counts,{"単独実写":122,"実写収録":33,"合成":486})
        b=self.added["bin"]["images"]
        self.assertEqual(b["groups"],[38,8,6,24,6,40])
        self.assertEqual(b["objects"],dict(wisdom=159,armbench=46,transfer=186))
        self.assertEqual((b["previous"],b["new"]),(12,20))
        f=self.added["frames"]
        self.assertEqual(f["keys"]["K2"],f["keys"]["K4"])
        self.assertEqual(f["keys"]["K3"],dict(n=16862,stored=2610,stream=14252))
        self.assertEqual(f["moved"],2082)

    def test_unchanged_scope(self):
        prior=tab(HERE/"reports/progress-02/ledger.tsv")
        self.assertEqual([r["condition_id"] for r in prior],[r["condition_id"] for r in self.data])
        self.assertEqual([r["判定"] for r in prior],[r["前版判定"] for r in self.data])
        held=[r for r in self.data if r["split"]=="independent"]
        self.assertEqual(len(held),231)
        self.assertTrue(all(r["判定"]=="独立実写不足" and r["開発参考"]==r["追加対応"]=="-" for r in held))
        changed=[r for r in self.data if r["前版判定"]!=r["判定"]]
        self.assertTrue(all(r["判定"]==advance.RELATED and r["前版判定"]==advance.NONE for r in changed))
        self.assertEqual(Counter(r["追加対応"] for r in changed),{"日用品順位":12,"倉庫分割":1})
        self.assertEqual(sum(r["判定"]==advance.MEASURED for r in self.data),72)
        self.assertEqual(len(tab(self.root/"requirements.tsv")),33)
        self.assertEqual(len(tab(self.root/"actions.tsv")),27)

    def test_exact_evidence(self):
        links=tab(self.root/"changes.tsv")
        index={r["condition_id"]:r for r in self.data}
        proofs={r["ID"]:r for r in tab(self.root/"evidence.tsv")}
        self.assertEqual((len(links),len({v["condition_id"] for v in links})),(37,32))
        for v in links:
            original=index[v["condition_id"]]
            self.assertIn(v["追加証拠"],original["追加対応"].split(","))
            self.assertEqual(v["台帳"],proofs[v["追加証拠"]]["台帳"])
            self.assertNotIn("bin-wisdom-transfer-v1",v["台帳"])
        fake=deepcopy(self.snap)
        fake["added"]["support"]["rank_keys"].pop("common/R1-Q/I2/siglip/0")
        with self.assertRaisesRegex(ValueError,"rank assessment missing"):
            progress03.products(fake)

    def test_stopped_run_and_partial_exports(self):
        jobs=self.snap["runs"]
        self.assertEqual(len(jobs),71)
        first=jobs["bin-wisdom-transfer-v1"]
        self.assertEqual((first["starts"],first["attempts_open"],first["success"]),(32,1,0))
        self.assertEqual(first["outcomes"]["upstream_failed"],18)
        self.assertNotIn("bin-wisdom-transfer-v1",self.snap["extra"]["live"]["active"])
        second=jobs["bin-wisdom-transfer-v2"]
        self.assertEqual((second["logical"],second["terminal"],second["success"],second["exported"]),(320,320,320,120))
        self.assertNotIn("bin-graphs-v1",jobs)
        self.assertEqual(sum(self.added["bin"]["graph"].values()),390)
        for row in tab(self.root/"runs.tsv"):
            self.assertEqual(int(row["登録"]),sum(int(row[k]) for k in ("未開始","開始後未終端","終端")))
            self.assertEqual(int(row["終端"]),int(row["正常"])+int(row["他の終端"]))
            self.assertNotIn("予測表予定",row)
        self.assertEqual(jobs["i5-tum-q03-v1"]["success"],2)
        self.assertEqual(sum(arm.get("ok",0) for k,arm in jobs["i5-tum-q03-v1"]["by_condition"].items()
                             if k.startswith("I5-")),0)

    def test_units_and_scores(self):
        bins=self.added["bin"]
        full=bins["stats"]["transfer/R2-D/full"]
        self.assertEqual((full["count_exact"],full["supported_exact"],bins["both"]),(10,4,1))
        self.assertEqual((full["matched50"],full["matched70"]),(102,98))
        self.assertEqual(bins["stats"]["armbench/R2-D/full"]["supported_exact"],6)
        h=self.added["support"]
        self.assertEqual(h["counts"],{"matched":107,"unassigned":43,"missed":13})
        self.assertEqual(h["classes"]["Q-crop"],94)
        self.assertEqual(h["ordered"],{"pair_cited":6,"chain_covered":0,"last_cited":15})
        self.assertEqual(h["limit"]["extend"]["correct"],13)
        self.assertEqual(h["limit"]["extend"]["unmatched_returned"],5)
        self.assertEqual(h["warehouse"]["all-name"],72)
        self.assertEqual(h["rankings"],7056)

    def test_write_once_and_tampering(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            out=Path(tmp)/"sample"
            files=progress03.products(self.snap)
            advance.write(out,files)
            with self.assertRaises(FileExistsError):
                advance.write(out,files)
            (out/"changes.tsv").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError,"replay failed"):
                progress03.replay(out)


if __name__=="__main__":
    unittest.main()
