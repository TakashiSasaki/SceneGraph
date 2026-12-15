"""Read-only checks of the original, unscored household decisions."""
from collections import Counter
import hashlib
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("finder_products", Path(__file__).with_name("products.py"))
products = importlib.util.module_from_spec(spec)
spec.loader.exec_module(products)


class Voting(unittest.TestCase):
    def test_majority_excludes_non_answers(self):
        names = {"banana", "marker"}
        vote = products._majority
        self.assertEqual(vote(("marker", "marker", None), names), ("marker", "2票一致"))
        self.assertEqual(vote(("banana", "marker", "uncertain"), names), (None, "票割れ"))
        for invalid in ("other", "uncertain", None):
            self.assertEqual(vote(("marker", invalid, invalid), names), (None, "有効票不足"))

    def test_tied_similarities_abstain(self):
        item = dict(frame="f", node="n", bbox=[0, 0, 1, 1], source="s", image="i")
        regions = [dict(fid="f", key="n", bbox=item["bbox"], ref="s", image_sha256="i",
                        condition="oneproduct/R2-D")]
        photo = dict(index=0, name=None, similarities=[0.2] * 21)
        scores = {0: dict.fromkeys(range(1, 22), 0.2)}
        self.assertIsNone(products._visual_vote(item, photo, regions, scores, list(range(21))))

    def test_reject_changed_evidence_before_first_row(self):
        with patch.object(products, "EVIDENCE", Path(__file__)):
            with self.assertRaisesRegex(ValueError, "記録が一致"):
                next(products.rows())


class HouseholdSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = list(products.rows())

    def test_all_proposals_retained(self):
        self.assertEqual(len(self.items), 150)
        self.assertEqual(len({i["note"].split()[0] for i in self.items}), 150)
        self.assertEqual(len({i["frame"] for i in self.items}), 24)
        self.assertEqual(Counter(i["clip"] for i in self.items), {"y049": 48, "y050": 49, "y059": 53})
        self.assertEqual(sum("Gemmaは打ち切り" in i["note"] for i in self.items), 26)
        self.assertEqual(Counter(i["note"].split()[1].split("。")[0] for i in self.items),
                         {"3票一致": 77, "2票一致": 43, "票割れ": 28, "有効票不足": 2})

    def test_public_interface(self):
        paths = {}
        for i in self.items:
            self.assertEqual(set(i), set("family model clip frame t label words path sha256 boxes route note evidence".split()))
            self.assertEqual(i["family"], "日用品")
            self.assertEqual(i["route"], [])
            self.assertEqual(i["clip"], i["frame"].split(":")[0])
            self.assertIs(type(i["t"]), int)
            self.assertGreaterEqual(i["t"], 0)
            self.assertEqual(len(i["boxes"]), 1)
            x0, y0, x1, y1 = i["boxes"][0]
            self.assertTrue(0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1)
            for key in ("path", "evidence"):
                self.assertNotIn("\\", i[key])
                path = Path(i[key])
                self.assertFalse(path.is_absolute())
                self.assertTrue((products.ROOT / path).is_file())
            if i["path"] not in paths:
                paths[i["path"]] = hashlib.sha256((products.ROOT / i["path"]).read_bytes()).hexdigest()
            self.assertEqual(i["sha256"], paths[i["path"]])

    def test_bilingual_aliases_and_no_guesses_for_holds(self):
        labels = set()
        for i in self.items:
            words = i["words"]
            if i["label"] == products.HOLD:
                self.assertIn(words, [["保留", "未確定", "票割れ"], ["保留", "未確定", "有効票不足"]])
            else:
                labels.add(i["label"])
                self.assertEqual(words[0], i["label"])
                self.assertTrue(any(w.isascii() for w in words))
        self.assertEqual(len(labels), 11)

        def find(term):
            return [i for i in self.items if term in i["words"]]

        self.assertEqual(len(find("保留")), 30)
        self.assertEqual(find("保留"), find("未確定"))
        sugar = find("砂糖")
        self.assertEqual(len(sugar), 6)
        self.assertEqual(sugar, find("sugar box"))
        self.assertEqual(sugar, find("シュガー"))
        self.assertIn(("y049:00000300", 9967), {(i["frame"], i["t"]) for i in sugar})


if __name__ == "__main__":
    unittest.main()
