import unittest

from proposal_check import FRAME_IDS, snapshot, compare
from word_check import assess, examine


class TestWords(unittest.TestCase):
    def test_gemma_and_different_views(self):
        rows = examine("G", 2)
        self.assertEqual([r["initial"] for r in rows if r["depth"] == 2], [780, 8711])
        self.assertEqual([r["eligible"] for r in rows], [0, 0, 0, 1, 1, 1])
        self.assertEqual(rows[-1]["relevant"], 6)
        self.assertEqual(rows[-1]["recognized"], 19)

    def test_bound_on_all_qwen_pools(self):
        vocab = examine("Q", 6)
        images = compare("Q", "r5", snapshot("Q", "r5", FRAME_IDS, False))
        for row, observed in zip(vocab, images, strict=True):
            self.assertEqual((row["frame"], row["depth"]), (observed["frame"], observed["depth"]))
            self.assertLessEqual(observed["item_typed"], row["eligible"])
            self.assertLessEqual(observed["item_typed_both"], row["with_parent"])
        self.assertEqual(sum(r["initial"] for r in vocab if r["depth"] == 2), 20085)

    def test_missing_parent_and_duplicate(self):
        ref = {"nodes": {"p":{"category":"box","role":"container"},
                         "i":{"category":"bottle","role":"item","parent":"p"}}}
        sample = dict(names=["bottle"], rects=[[0,0,8,8]], incomplete=[])
        values = assess(ref, sample)
        self.assertEqual((values["eligible"],values["with_parent"]), (1, 0))
        self.assertEqual(assess(ref,dict(sample,names=["bottle","container"]))["with_parent"], 1)
        with self.assertRaisesRegex(ValueError,"duplicated"):
            assess(ref, dict(sample, names=["box"]*2))


if __name__ == "__main__":
    unittest.main()
