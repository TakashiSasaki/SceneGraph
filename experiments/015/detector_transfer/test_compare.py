import csv
import unittest
import compare as c


class Transfer(unittest.TestCase):
    def test_non_unique_match(self):
        same = [0, 0, 1, 1]
        a = c.join_box([(1, same, "1"), (2, same, "0")], same)
        self.assertEqual((a["occluded"], a["same_class"]), ("unknown", "unknown"))

    def test_rounding(self):
        a = c.join_box([(5, [0, 0, 1, .97], "1"), (8, [0, 0, .1, .1], "0")], [0, 0, 1, 1])
        self.assertEqual((a["occluded"], a["occluded_strict"], a["same_class"]), ("1", "unknown", "multiple"))
        self.assertEqual(a["source_line"], 5)

    def test_missing_boxes(self):
        self.assertEqual(c.join_box([], [0, 0, 1, 1])["same_class"], "unknown")

    def test_duplicate_image(self):
        with self.assertRaises(ValueError):
            c.index([dict(id="1"), dict(id="1")])

    @classmethod
    def setUpClass(cls):
        results = c.build(True)
        cls.tables = {k: list(csv.DictReader(x.decode().splitlines(), delimiter="\t"))
                      for k, x in results.items() if k.endswith(".tsv")}

    def test_totals(self):
        cells = self.tables["endpoints.tsv"]
        rows = self.tables["comparisons.tsv"]
        self.assertEqual(len(rows), len(c.VARIANTS))
        for r in rows:
            for dim in c.META:
                selected = [x for x in cells if x["dimension"] == dim and x["variant"] == r["variant"]]
                self.assertEqual(sum(int(x["targets"]) for x in selected), 16)
                self.assertEqual(sum(int(x["found"]) for x in selected), int(r["endpoints"]))
                self.assertTrue(all(int(x["found"])-int(x["prior"]) == int(x["gain"])-int(x["loss"])
                                    for x in selected))

    def test_prior_examples(self):
        rows = {r["variant"]:r for r in self.tables["comparisons.tsv"]}
        self.assertEqual([int(rows[k]["both"]) for k in ["D00", "D02-no-article", "D05-suppress"]], [5,7,5])
        self.assertEqual([int(rows[k]["pairs"]) for k in ["D00", "D02-no-article", "D05-suppress"]], [430,250,130])
        self.assertEqual(int(rows["D07-tiles"]["failed"]), 2)
        self.assertEqual(int(rows["D02-no-article"]["cap_loss"]), 1)
        self.assertEqual(len(self.tables["annotations.tsv"]), 16)

    def test_distinct_metric(self):
        r = self.tables["repeat_and_phrase.tsv"][0]
        self.assertEqual((int(r["target_in_subset"]), int(r["target_crops"]), int(r["hit"])), (0,9,0))


if __name__ == "__main__":
    unittest.main()
