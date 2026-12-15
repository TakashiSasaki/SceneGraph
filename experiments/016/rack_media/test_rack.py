"""Local verification only, no network or model initialization."""
from collections import Counter
from html.parser import HTMLParser
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import unittest
import zipfile

import acquire as a
import prepare as p
import probes
import gallery


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = Counter()
        self.inputs = set()
        self.labels = set()
        self.srcs = []

    def handle_starttag(self,tag,attrs):
        self.tags[tag] += 1
        data = dict(attrs)
        if tag=="input":
            self.inputs.add(data["id"])
        if tag=="label":
            self.labels.add(data["for"])
        if tag=="img":
            self.srcs.append((a.HERE/data["src"]).resolve())


class RackTest(unittest.TestCase):
    def test_package_without_network(self):
        with patch.object(a.requests,"get",side_effect=AssertionError("unexpected download")):
            p.verify(p.outputs())
            p.verify(probes.build())
            p.verify({"gallery.html":gallery.document()})

    def test_inputs_do_not_contain_truth(self):
        inputs = p.rows(a.HERE/"inputs.jsonl")
        labels = p.rows(a.HERE/"truth.jsonl")
        credits = p.rows(a.HERE/"credits.jsonl")
        self.assertEqual(len({r["split_group"] for r in credits}),3)
        self.assertEqual(len({r["capture_directory"] for r in credits}),6)
        for src,truth,ref in zip(inputs,labels,credits,strict=True):
            self.assertEqual(set(src),{"id","path","frame_id","clip_id","t_ms","time_s","sha256"})
            self.assertEqual(src["t_ms"],0)
            self.assertEqual((a.ROOT/src["path"]).resolve().parent,a.CACHE/"rgb")
            self.assertEqual(src["sha256"],ref["original_sha256"])
            self.assertEqual(src["frame_id"],truth["frame_id"])
            self.assertFalse(truth["physical_inventory"] or truth["official_relations"])
            for obj in truth["objects"]:
                x,y,w,h = obj["xywh"]
                left,top,right,bottom = obj["bbox"]
                self.assertAlmostEqual(left*truth["width"],x)
                self.assertAlmostEqual(top*truth["height"],y)
                self.assertAlmostEqual(right*truth["width"],x+w)
                self.assertAlmostEqual(bottom*truth["height"],y+h)

    def test_source_and_answers(self):
        q = p.rows(a.HERE/"questions.jsonl")
        self.assertEqual(len({r["query_id"] for r in q}),24)
        self.assertTrue(all(set(r)=={"query_id","text","frame_id","alternate"} for r in q))
        official = p.rows(a.HERE/"derived.jsonl")
        self.assertEqual([r["count"] for r in official if r["compare"]=="count"],[13,21,3,3,6,25])
        visual = p.rows(a.HERE/"review.jsonl")
        self.assertEqual(len(visual),12)
        self.assertFalse({r["query_id"] for r in official}&{r["query_id"] for r in visual})
        self.assertTrue(all(not r["physical_truth"] and r["needs_review"] for r in visual))
        self.assertEqual(sum("proposed_pallet" in r for r in visual),6)

    def test_gallery(self):
        doc = Document()
        doc.feed((a.HERE/"gallery.html").read_text(encoding="utf8"))
        self.assertEqual(doc.tags["section"],6)
        self.assertEqual(doc.tags["svg"],6)
        self.assertEqual(doc.inputs,doc.labels)
        self.assertEqual(len(doc.inputs),18)
        self.assertEqual(len(set(doc.srcs)),6)
        self.assertTrue(all(p.is_file() for p in doc.srcs))
        self.assertEqual(doc.tags["rect"]-doc.tags["text"],299)

    def test_invalid_boxes_and_source_changes(self):
        with zipfile.ZipFile(a.CACHE/"directory.bin") as z:
            ref = p.rows(a.HERE/"credits.jsonl")[0]
            entry = z.getinfo(ref["member"])
            raw = (a.CACHE/"members/rack01.bin").read_bytes()
            with self.assertRaises(ValueError):
                a.extract(b"X"+raw[1:],entry)
        with TemporaryDirectory(dir=a.HERE) as d:
            path = Path(d)/"demo"
            a.save_once(path,b"before")
            with self.assertRaises(ValueError):
                a.save_once(path,b"after")
            self.assertEqual(path.read_bytes(),b"before")
        minimal = {"image":dict(width=5,height=5,id=9),"id":"rack01","sha256":"x","path":"x",
                   "annotations":[dict(id=0,bbox=[1,1,6,2],isbbox=True,iscrowd=False,image_id=9)]}
        with self.assertRaisesRegex(ValueError,"invalid pixel box"):
            p.convert(minimal)


if __name__=="__main__":
    unittest.main()
