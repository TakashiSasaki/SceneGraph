import gzip
import json
import unittest

from common import HERE, load, normalize, questions, rows, sha
from rank import BRANCHES, overlap, rank
from score import count_matches, grade


def detection(key, x=0, tag="native", conf=40):
    return dict(image=key, raw="2", bbox=[x,0,x+.2,.5], conf=conf, index=0, **{"pass":tag})


class Books(unittest.TestCase):
    def test_digits_cannot_match_inside_number(self):
        self.assertNotEqual(normalize("12"), normalize("2"))
        self.assertEqual(normalize("２,"), "2")
        self.assertEqual(normalize("AnGELS"), "angels")

    def test_same_word_in_two_positions_not_collapsed(self):
        words = [detection("b"), detection("b",.4), detection("b",0,"large",55), detection("a")]
        got = rank(words, "2", BRANCHES["all"])
        self.assertEqual([r["image"] for r in got], ["b","a","b"])
        self.assertEqual(got[0]["pass"],"large")

    def test_word_not_photo_or_substring(self):
        gt = detection("a")
        self.assertFalse(grade([detection("b")],gt)["word1"])
        result = grade([detection("a",.6),detection("a")],gt)
        self.assertTrue(result["image1"] and result["word3"] and not result["word1"])
        self.assertEqual(grade([],gt)["outcome"],"no_candidate")

    def test_inclusive_half_iou(self):
        self.assertEqual(overlap([0,0,.5,.5],[0,0,.25,.5]),.5)
        self.assertTrue(grade([dict(image="a",bbox=[0,0,.1,.5])],detection("a"))["word1"])
        self.assertFalse(grade([dict(image="a",bbox=[0,0,.0999,.5])],detection("a"))["word1"])

    def test_bipartite_reassigns_instead_of_double_counting(self):
        gt = [dict(token="2",bbox=[0,0,1,1]),dict(token="2",bbox=[0,0,.5,1])]
        words = [dict(raw="2",bbox=[0,0,.5,1]),dict(raw="2",bbox=[.5,0,1,1])]
        self.assertEqual(count_matches(gt, words, True),2)
        self.assertEqual(count_matches(gt, words[:1], True),1)
        words[0]["raw"]="1"
        self.assertEqual(count_matches(gt,words,True),1)
        self.assertEqual(count_matches(gt,words,False),2)

    def test_manifest_and_questions_are_separate(self):
        self.assertEqual(len(rows(HERE/"inputs.jsonl")),8)
        for row in rows(HERE/"inputs.jsonl"):
            self.assertEqual(set(row),{"id","path","sha256","size","rgb_sha256"})
        self.assertEqual(len(questions()),24)
        self.assertEqual(set(questions()), {r["id"] for r in rows(HERE/"truth.jsonl")})

    def test_frozen_outputs(self):
        for name,h in load(HERE/"frozen.json").items():
            self.assertEqual(sha(HERE/name),h)
        words = json.loads(gzip.decompress((HERE/"ocr.json.gz").read_bytes()))["words"]
        self.assertEqual(len(rows(HERE/"ranks.jsonl")),96)
        self.assertTrue(all(set(w)=={"pass","image","raw","conf","index","bbox"} for w in words))


if __name__ == "__main__":
    unittest.main()
