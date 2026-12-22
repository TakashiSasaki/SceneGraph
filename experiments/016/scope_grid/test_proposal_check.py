"""No media or inference required."""
from copy import deepcopy
import sys
import unittest
import proposal_check as pc


class ProposalTest(unittest.TestCase):
    def test_replay_does_not_import_ocr(self):
        self.assertNotIn("tesserocr", sys.modules)
        self.assertNotIn("ocr", sys.modules)

    def test_counts(self):
        sample = pc.snapshot("G", "r1", pc.FRAME_IDS[:1], False)
        results = pc.compare("G", "r1", sample)
        self.assertEqual([r["candidates"] for r in results], [69, 137, 243])
        self.assertEqual([r["item_box"] for r in results], [0, 1, 3])
        self.assertEqual([r["item_typed"] for r in results], [0, 0, 1])
        self.assertEqual([r["item_typed_both"] for r in results], [0, 0, 0])

    def test_preserve_bytes(self):
        sample = pc.snapshot("G", "r1", pc.FRAME_IDS[:1], False)
        first = pc.FRAME_IDS[0]
        for key in ("task", "image", "run", "config", "output"):
            changed = deepcopy(sample)
            changed[first]["runs"][0][key] += "a"
            with self.assertRaisesRegex(ValueError, "wrong evidence"):
                pc.compare("G", "r1", changed)
        sample[first]["runs"][0]["record"]["result"]["nodes"].pop()
        with self.assertRaisesRegex(ValueError, "wrong evidence"):
            pc.compare("G", "r1", sample)

    def test_changed_reference(self):
        sample = pc.snapshot("G", "r1", pc.FRAME_IDS[:1], False)
        sample[pc.FRAME_IDS[0]]["reference"]["nodes"]["focus"]["parent"] = "wrong"
        with self.assertRaisesRegex(ValueError, "changed reference"):
            pc.compare("G", "r1", sample)

    def test_different_stage(self):
        sample = pc.snapshot("Q", "r1", pc.FRAME_IDS[:1], False)
        with self.assertRaisesRegex(ValueError, "wrong evidence"):
            pc.compare("Q", "r5", sample)


if __name__ == "__main__":
    unittest.main()
