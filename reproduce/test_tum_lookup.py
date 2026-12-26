"""CPU and file-integrity checks for the TUM pilot crosswalk."""
from pathlib import Path
import tempfile
import unittest

import restore
import tum_cost
import tum_lookup as lu


class TUMPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior, cls.domain = lu.load(lu.SUITES["prior"],"prior")
        cls.methods = lu.summarize(cls.prior)

    def test_prior(self):
        self.assertEqual((len(self.prior),len(self.methods)),(11520,192))
        self.assertEqual([len(s) for s in self.domain],[6,60])
        for level in ("I2","I4"):
            for method in lu.RANKERS:
                selected=[x for x in self.methods if x["ranker"]==method and x["level"]==level]
                self.assertEqual(len(selected),24)
                self.assertEqual(sum(x["returned"] for x in selected),171 if method=="lexical" else 880)
                self.assertEqual(sum(x["comparable"] for x in selected),171)
                self.assertEqual(sum(x["ranked_without_lexical"] for x in selected),
                                 0 if method=="lexical" else 709)
                self.assertTrue(all(x["intent"]==("find" if level=="I2" else "last") for x in selected))

    def test_ordered(self):
        for r in self.prior:
            if r["observation"]!="ok" or r["pool"]==0:
                self.assertEqual(r["returned"],0)
            if r["ranker"]=="lexical" and r["returned"]:
                self.assertEqual(r["lexical_first_rank"],1)
            if r["level"]=="I2":
                self.assertEqual(r["has_parent"],"-")
            self.assertLessEqual(r["seen_ms"],r["query_ms"])

    def test_scope(self):
        with self.assertRaises(ValueError):
            lu.summarize(self.prior[1:])
        with self.assertRaises(ValueError):
            lu.summarize(self.prior+[self.prior[0]])
        damaged=self.prior.copy()
        damaged[0]=dict(self.prior[0],frame="other")
        with self.assertRaises(ValueError):
            lu.summarize(damaged)

    def test_tables(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            groups={"one.tsv":lu.tsv(self.methods),"two.tsv.gz":lu.tsv(self.prior[:15])}
            lu.write_or_verify(d,groups,True)
            lu.write_or_verify(d,groups,False)
            (d/"one.tsv").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                lu.write_or_verify(d,groups,True)
            self.assertEqual((d/"one.tsv").read_bytes(),b"changed")

    def test_duplicate_input_is_not_assumed_equal(self):
        q={"same":("photo","q","aaa",1),"other":("photo","g","bbb",2)}
        g={"same":("photo","g","ccc",1.5)}
        matched,=tum_cost.common(q,g)
        self.assertEqual(matched["same_raw"],0)
        g["same"]=("different","g","aaa",1)
        with self.assertRaises(ValueError):
            list(tum_cost.common(q,g))

    def test_destination(self):
        prefix="experiments/016/stage_lookup/.local/runs/tum-staged-g-v2-search/"
        raw="raw/b4/b4"+"a"*30+"/"
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            for name in ["manifest.json","attempts.jsonl","load.jsonl",raw+"embeddings.npy"]:
                self.assertEqual(restore.destination(root,prefix+name),root/prefix/name)
            for path in (prefix+"other.json",prefix+raw+"script.py",prefix+raw+"file.txt",
                         prefix.replace("-g-","-x-")+"tasks.jsonl",
                         prefix+raw.replace("raw/b4","raw/cc")+"input.json"):
                with self.assertRaises(ValueError):
                    restore.destination(root,path)


if __name__=="__main__":
    unittest.main()
