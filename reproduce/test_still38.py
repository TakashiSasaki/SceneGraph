"""File-level, pairing and scoring invariants for the public photo comparison."""
from collections import Counter
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import still38 as s
import still_view as view


class Scores(unittest.TestCase):
    def test_rank_interval(self):
        top=[dict(entity_id=x,score=y) for x,y in (("n1",[2]),("n10",[1]),("n2",[1]),("n3",[1]),("n4",[0]))]
        for flags in ([1,0,0,0,0],[0,0,1,1,1],[0,0,1,0,1],[0,0,0,0,1],[0]*5):
            observed=s.rank_bounds(top,flags)
            actual=[next((i for i,v in enumerate((flags[0],*order,flags[-1]),1) if v),"-")
                    for order in permutations(flags[1:4])]
            self.assertEqual((observed["earliest"],observed["latest"]),(min(actual),max(actual)))
        self.assertEqual(s.rank_bounds([],[])["first"],"-")
        self.assertEqual(s.rank_bounds(top,[.49,0,.5,.2,0])["first"],3)
        with self.assertRaises(ValueError):
            s.rank_bounds(top[::-1],[0]*5)
        with self.assertRaises(ValueError):
            s.rank_bounds(top[:-1],[0]*5)

    def test_direction_and_pairing(self):
        start=[dict(photo="p",unit=i,ok=x)for i,x in enumerate([1,1,1,0,0])]
        other=[dict(photo="p",unit=i,ok=x)for i,x in enumerate([0,1,0,0,1])]
        def diff(a,b):
            return list(s.comparison("a","b",a,b,["unit"],[("ok","ok")]))
        self.assertEqual(diff(start,other[::-1]),[dict(left="a",right="b",metric="ok",n=5,
                        both=1,left_only=2,right_only=1,neither=1,delta=-1)])
        for bad in (other[:-1],other+[other[0]],[dict(x,photo="q")for x in other]):
            with self.assertRaises(ValueError):
                diff(start,bad)
        with self.assertRaises(ValueError):
            diff(start,[dict(x,ok="-")for x in other])

    def test_changed_inputs(self):
        base=[r for r in s.rows(s.DATA/"detectors/predictions.jsonl.gz")if r["condition"]=="R2-D"]
        self.assertEqual(len(s.validate(base,["R2-D"])),38)
        for records in (base[:-1],base+[base[-1]],[dict(base[0],sha256="0"*64),*base[1:]]):
            with self.assertRaises(ValueError):
                s.validate(records,["R2-D"])
        with TemporaryDirectory() as name:
            path=Path(name)/"tmp.jsonl"
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                list(s.rows(path))

    def test_queries_and_boxes(self):
        gold=s.read(s.GOLD)
        self.assertEqual(len(s.photos()),38)
        self.assertEqual(len(gold["boxes"]),626)
        self.assertEqual(len({r["name"]for r in gold["boxes"]}),63)
        self.assertEqual(len({next(iter(r["boxes"]))for r in gold["boxes"]}),30)
        self.assertEqual(len(s.dino_pairs()),55)
        q=view.table(s.DATA/"detectors","queries.tsv.gz")
        self.assertEqual(len(q),4180)
        for name,target,photos in (("positive",42,27),("absent",12,9),("unchecked",326,38)):
            chosen=[r for r in q if r["case"]==name]
            self.assertEqual(len({r["question"]for r in chosen}),target)
            self.assertEqual(len({r["photo"]for r in chosen}),photos)
            self.assertTrue(all((r["hit1"]=="-")==(name!="positive")for r in chosen))

    def test_example(self):
        n=s.DATA/"detectors"
        changes=[r for r in view.table(n,"changes.tsv") if r["right"]=="R2-full-tile"]
        self.assertEqual(Counter(r["top1_delta"]for r in changes),{"-1":6,"0":35,"1":1})
        for r in changes:
            if r["top1_delta"]=="-1":
                self.assertNotEqual(r["left_top_in_right"],"-")
                self.assertLessEqual(int(r["left_top_in_right"]),int(r["right_first_tie"]))
                self.assertEqual(r["right_numeric_hit"],"1")
        book,=[r for r in changes if r["question"]=="still_caa59ce4f210e906-q01"]
        self.assertEqual([book[k]for k in ("left_hit","right_hit","right_candidates","right_confidence_hit")],
                         ["1","26","27","9"])
        ranked=view.table(n,"order.tsv")
        for row,scores in zip(ranked,view.table(n,"ties.tsv"),strict=True):
            self.assertEqual(row["condition"],scores["condition"])
            for k in "13":
                self.assertEqual(row["original"+k],scores["at"+k+"_first"])
                for z in ("numeric","confidence"):
                    key=z+k
                    self.assertEqual(int(row[key]),int(row["original"+k])+int(row[key+"_gain"])-int(row[key+"_loss"]))
                    self.assertLessEqual(int(scores["at"+k+"_latest"]),int(row[key]))
                    self.assertGreaterEqual(int(scores["at"+k+"_earliest"]),int(row[key]))

    def test_requests(self):
        n=s.DATA/"detectors"
        runs=view.table(n,"calls.tsv.gz")
        self.assertEqual(Counter(r["run"]for r in runs),{"public-v1":190,"public-single-v1":1900,"public-tile-v1":950})
        self.assertEqual(len(set(r["request"]for r in runs)),2850)
        self.assertEqual(len(set(r["attempt"]for r in runs)),3040)
        rep=view.table(n,"repeated.tsv")
        self.assertEqual(Counter(r["same_arrays"]for r in rep),{"1":190})

    def test_view(self):
        data=view.media(False)
        self.assertEqual(len(data["pictures"]),38)
        self.assertTrue(all("data" not in v for v in data["pictures"].values()))
        view.load_group(data,s.DATA/"detectors",[k for group in s.CONDITIONS.values()for k in group])
        self.assertEqual(len(data["summary"]),11)
        self.assertEqual(len(data["queries"]),380)
        with self.assertRaises(ValueError):
            view.load_group(data,s.DATA/"detectors",["R2-D"])


if __name__=="__main__":
    unittest.main()
