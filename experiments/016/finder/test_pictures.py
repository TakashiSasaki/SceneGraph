"""Read-only checks of predicted evidence. No model, image processing, reference text or masks."""
from collections import Counter, defaultdict
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

_FILE = Path(__file__).with_name("pictures.py")
_SPEC = importlib.util.spec_from_file_location("finder_pictures",_FILE)
pics = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pics)


class PictureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = list(pics.rows())
        cls.books = [r for r in cls.results if r["family"]=="本棚"]
        cls.bins = [r for r in cls.results if r["family"]=="箱の個数"]

    def test_contract(self):
        self.assertEqual(len(self.results),1894)
        self.assertEqual(len({r["path"] for r in self.results}),48)
        fields = {"family","model","clip","frame","t","label","words","path","sha256","boxes","route","note","evidence"}
        for row in self.results:
            self.assertEqual(set(row),fields|({"count"} if row["family"]=="箱の個数" else set()))
            self.assertTrue(row["label"] and row["words"] and all(isinstance(w,str) for w in row["words"]))
            self.assertIsNone(row["t"])
            self.assertEqual(row["route"],[])
            for key in ("path","evidence"):
                self.assertNotIn("\\",row[key])
                self.assertFalse(Path(row[key]).is_absolute())
                self.assertNotIn("..",Path(row[key]).parts)
            for left,top,right,bottom in row["boxes"]:
                self.assertTrue(0<=left<right<=1 and 0<=top<bottom<=1)

    def test_letters_and_volumes(self):
        self.assertEqual((len(self.books),len({r["frame"] for r in self.books})),(1814,8))
        targets = {"MEMORY":"left[15]","SURVIVOR":"left[10]","AMORPHIS":"left[133]","Potter":"large[11]"}
        for word,source in targets.items():
            row, = [r for r in self.books if word.casefold() in r["words"]]
            self.assertEqual(row["label"],word)
            self.assertTrue(row["note"].startswith(source))
            self.assertEqual(len(row["boxes"]),1)
        volume = [r for r in self.books if "第2巻" in r["words"]]
        self.assertEqual(len(volume),31)
        for r in volume:
            self.assertIn("2巻",r["words"])
            self.assertEqual(pics._term(r["label"]),"2")
            self.assertIn("要確認",r["note"])

    def test_existing_ocr_ranking(self):
        # Compare against saved prediction rankings using the first predicted term, never a target.
        frozen = json.loads(pics._bytes(pics._BOOKS/"frozen.json",pics._OCR_LOCK))
        saved = pics._jsonl(pics._BOOKS/"ranks.jsonl",frozen["ranks.jsonl"])
        matched = 0
        for result in saved:
            if result["method"]!="all" or not result["ranked"]:
                continue
            matched += 1
            key = pics._term(result["ranked"][0]["raw"])
            actual = [(r["frame"],r["label"],r["boxes"][0]) for r in self.books if pics._term(r["label"])==key]
            self.assertEqual(actual,[(w["image"],w["raw"],w["bbox"]) for w in result["ranked"]])
        self.assertEqual(matched,10)

    def test_no_duplicate_across_photos(self):
        sample = {"image":"a","raw":"Vol.","pass":"native","index":0,"conf":80,"bbox":[0,0,.50,.50]}
        higher = dict(sample,raw="ＶＯＬ",conf=90,index=1)
        second = dict(sample,index=2,bbox=[.5,.5,1,1])
        other = dict(sample,image="b")
        values = list(pics._recognized([sample,higher,second,other]))
        self.assertEqual([w for w,_,_ in values],[higher,second,other])

    def test_separate_cameras_and_counts(self):
        self.assertEqual(len(self.bins),80)
        grouped = defaultdict(list)
        for r in self.bins:
            grouped[r["clip"]].append(r)
            self.assertEqual(len(r["boxes"]),r["count"])
            self.assertIn(str(r["count"])+"個",r["words"])
        self.assertEqual(len(grouped),40)
        self.assertEqual(len({r["frame"] for r in self.bins}),40)
        self.assertTrue(all(n==2 for n in Counter(k.split()[0] for k in grouped).values()))
        for before,after in grouped.values():
            self.assertEqual(before["sha256"],after["sha256"])
            self.assertIn("抑制前",before["words"])
            self.assertIn("抑制後",after["words"])
            self.assertTrue(all(b in before["boxes"] for b in after["boxes"]))
        self.assertEqual([sum(g[i]["count"] for g in grouped.values()) for i in (0,1)],[342,136])
        a,b = grouped["配置371 高解像度"],grouped["配置371 低解像度"]
        self.assertEqual([r["count"] for r in a+b],[9,2,8,2])
        self.assertNotEqual(a[0]["sha256"],b[0]["sha256"])

    def test_no_annotations_or_writes(self):
        before = list(sys.path)
        read = Path.read_bytes
        def guarded(path):
            self.assertNotIn(path.name,{"questions.tsv","words.jsonl","truth.jsonl","scores.jsonl","ranks.jsonl"})
            self.assertNotIn("reports-v1",path.parts)
            if path.suffix in (".jpg",".png"):
                self.assertIn(path.parent.name,{"books016","rgb"})
            return read(path)
        with patch.object(Path,"read_bytes",guarded),patch.object(Path,"write_bytes",side_effect=AssertionError("write")):
            self.assertEqual(list(pics.rows()),self.results)
        self.assertEqual(before,sys.path)

    def test_reject_tampering(self):
        read = Path.read_bytes
        for target in ("ocr.json.gz","inputs.jsonl","mapping.jsonl","decisions.jsonl","predictions.jsonl",
                       Path(self.bins[-1]["path"]).name):
            def modified(path):
                return read(path)+(b" " if path.name==target else b"")
            with self.subTest(target=target), patch.object(Path,"read_bytes",modified):
                with self.assertRaisesRegex(ValueError,"ハッシュ不一致"):
                    next(pics.rows())


if __name__=="__main__":
    unittest.main()
