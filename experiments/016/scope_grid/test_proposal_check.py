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

    def test_projection_does_not_replace_the_original(self):
        frame = pc.FRAME_IDS[0]
        self.assertNotEqual(pc.name("G", "r5", frame), pc.name("G", "r5", frame, 30))
        with self.assertRaisesRegex(ValueError, "only R5"):
            pc.snapshot("G", "r1", [frame], False, 30)
        high = pc.snapshot("G", "r5", [frame], False, 30)
        with self.assertRaisesRegex(ValueError, "wrong evidence"):
            pc.compare("G", "r5", high, 20)
        with self.assertRaisesRegex(ValueError, "wrong evidence"):
            pc.compare("Q", "r5", high, 30)

    def test_can_at_right_edge(self):
        frame = pc.FRAME_IDS[-1]
        probes = {}
        for threshold in (20, 30):
            sample = pc.snapshot("G", "r5", [frame], False, threshold)
            pc.compare("G", "r5", sample, threshold)
            pool = sample[frame]["runs"][2]["record"]["result"]
            ref = sample[frame]["reference"]
            self.assertEqual(pc.s.sha(pc.HERE/"views"/(frame+".png")), ref["sha256"])
            self.assertEqual(ref["nodes"]["s0"]["rect"], [940, 356, 960, 404])
            rect = ref["nodes"]["s0"]["bbox"]
            candidates = [n for n in pool["nodes"] if pc.metric.iou(n["bbox"], rect) >= .5
                          and pc.metric.category(n) == "can"]
            self.assertEqual(len(candidates), int(threshold == 20))
            _, ids = pc.evaluate(ref, pool)
            probes[threshold] = ids["s0"]
            found = next(n for n in pool["nodes"] if n["id"] == ids["s0"]["box"])
            self.assertEqual(found["label"], "overflow hole")
            self.assertAlmostEqual(found["score"], .34961915)
            if candidates:
                self.assertEqual(candidates[0]["label"], "tin")
                self.assertAlmostEqual(candidates[0]["score"], .22569667)
        self.assertEqual(probes[20]["typed"], "n21336")
        self.assertIsNone(probes[30]["typed"])

    def test_fewer_calls_and_one_lost_match(self):
        frame = pc.FRAME_IDS[-1]
        high = pc.snapshot("G", "r5", [frame], False, 30)
        rows = pc.threshold_changes("G", [frame], high)
        self.assertEqual([r["typed_lost"] for r in rows], ["-", "-", "s0"])
        self.assertEqual([r["box_lost"] for r in rows], ["s0", "-", "-"])
        self.assertTrue(all(r["first_calls_30"] < r["first_calls_20"] for r in rows))
        self.assertEqual(rows[0]["first_calls_30"], 128)

    def test_different_stage(self):
        sample = pc.snapshot("Q", "r1", pc.FRAME_IDS[:1], False)
        with self.assertRaisesRegex(ValueError, "wrong evidence"):
            pc.compare("Q", "r5", sample)


if __name__ == "__main__":
    unittest.main()
