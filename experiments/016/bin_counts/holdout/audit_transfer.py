"""Validate the saved transfer results independently of the aggregate table generator."""
import csv
import gzip
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import transfer_score as score
import cohort
from test_counts import independent_cardinality,Gallery


def records(name):
    data = gzip.decompress((score.REPORT/name).read_bytes())
    return [json.loads(row) for row in data.splitlines()]


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original_open = Path.open
        def guard(path,*args,**kw):
            if path in (score.COHORT,score.MAP,score.wisdom.ARCHIVE) or path.is_relative_to(score.REPORT):
                raise AssertionError("premature read: "+str(path))
            return original_open(path,*args,**kw)
        with patch.object(Path,"open",guard),patch.object(cohort.wisdom,"read_member",side_effect=AssertionError()):
            cfg,_,cls.entries,cls.lock = score.lock_decisions()
        cls.docs = score.references(cfg)
        cls.results = records("details.jsonl.gz")
        cls.photos = {(x["id"],x["condition"],x["policy"]):x for x in cls.results}

    def test_integrity(self):
        self.assertEqual((len(self.photos),len(self.results),len(self.entries)),(1080,1080,1080))
        self.assertEqual(records("references.jsonl.gz"),[self.docs[k] for k in sorted(self.docs)])
        receipt = score.read(score.REPORT/"receipt.json")
        self.assertEqual(receipt["decisions"],score.digest(self.lock))
        self.assertEqual(receipt["observed_instances"],sum(x["quantity"] for x in self.docs.values()))
        self.assertEqual(receipt["script"],score.sha(Path(score.__file__)))
        for k,checksum in receipt["files"].items():
            self.assertEqual(score.sha(score.REPORT/k),checksum)

    def test_positions(self):
        for choice,selected in self.entries:
            doc = self.docs[choice["id"]]
            row = self.photos[choice["id"],choice["condition"],choice["policy"]]
            self.assertEqual(row["selected_ids"],[n["id"] for n in selected["nodes"]])
            self.assertEqual(row["expected"],doc["quantity"])
            self.assertEqual(row["count"],len(selected["nodes"]))
            for threshold in (.3,.5,.7):
                count = independent_cardinality(doc["objects"],selected["nodes"],threshold)
                self.assertEqual(len(row["scores"][str(threshold)]["pairs"]),count)
                if threshold==.5:
                    self.assertEqual(row["supported_exact"],row["expected"]==row["count"]==count)

    def test_paired_summary(self):
        with (score.REPORT/"layouts.tsv").open(encoding="utf8") as f:
            cells = list(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(cells),27)
        scenes = {x["scene"] for x in self.docs.values()}
        self.assertEqual(len(scenes),20)
        for cell in cells:
            both = supported = worse = better = same = lost = 0
            for scene in scenes:
                ids = [k for k,v in self.docs.items() if v["scene"]==scene]
                self.assertEqual(len(ids),2)
                difference = []
                match = []
                loss = False
                for key in ids:
                    origin = self.photos[key,"R2-D","original"]
                    now = self.photos[key,cell["parent"],cell["policy"]]
                    n = self.docs[key]["quantity"]
                    difference.append(abs(now["count"]-n)-abs(origin["count"]-n))
                    match.append(now["count"]==len(now["scores"]["0.5"]["pairs"])==n)
                    loss |= bool(score.scores.hits(origin)-score.scores.hits(now))
                lost += loss
                both += all(self.photos[key,cell["parent"],cell["policy"]]["count"]==self.docs[key]["quantity"]
                            for key in ids)
                supported += all(match)
                better += sum(difference)<0
                worse += sum(difference)>0
                same += sum(difference)==0
            self.assertEqual([int(cell[k]) for k in ("both_exact","both_supported","any_position_loss_vs_D",
                            "mae_better_vs_D","mae_worse_vs_D","mae_equal_vs_D")],
                            [both,supported,lost,better,worse,same])

    def test_gallery(self):
        page = Gallery()
        page.feed((score.REPORT/"compare.html").read_text("utf8"))
        self.assertEqual(set(page.sections),set(self.docs))
        self.assertEqual(len(page.pics),80)
        for key,name in page.pics:
            self.assertEqual((score.REPORT/name).resolve(),score.ROOT/self.docs[key]["path"])
        self.assertEqual(page.rects["truth"]+page.rects["miss"],2*sum(d["quantity"] for d in self.docs.values()))
        self.assertEqual(page.rects["truth"],page.rects["match"])


if __name__=="__main__":
    unittest.main()
