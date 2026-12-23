"""Check that context rejections, cuts and failed first-pass groups stay in the denominator."""
import gzip
import json
import unittest

import review_budget as b


class ReviewBudget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(map(json.loads, gzip.decompress((b.FOLDER/"reviews.jsonl.gz").read_bytes()).splitlines()))

    def test_complete(self):
        b.check_roster(self.rows)
        self.assertEqual(b.table(b.stats(self.rows)),(b.FOLDER/"reviews.tsv").read_bytes())
        self.assertEqual(len(self.rows),916)
        for data in [self.rows[1:], self.rows+[self.rows[0]],
                     [dict(self.rows[0],model="X")]+self.rows[1:]]:
            with self.assertRaises(ValueError):
                b.check_roster(data)

    def test_limits_do_not_coincide(self):
        for m, expected in [("G",22),("Q",13)]:
            data = [r for r in self.rows if r["model"] == m]
            hits = [(r, s) for r in data for s in b.STAGES if r[s+"_status"] == "truncated"]
            self.assertEqual(len(hits),expected)
            for r,s in hits:
                generated = r[s+"_generated"]
                self.assertEqual(r[s+"_prompt"] + generated == 8192, m=="G")
                self.assertEqual(generated==4096, m=="Q")
                self.assertEqual(r["candidate_max"]>96,m=="G")

    def test_rejected_not_zero(self):
        record, = [r for r in self.rows if r["review_status"]=="http_error"]
        self.assertIsNone(record["review_generated"])
        self.assertEqual(record["review_prompt"],8416)
        self.assertEqual(record["relationships_status"],"truncated")
        self.assertEqual(record["review_attempt"],json.loads((b.FOLDER/"event.json").read_bytes())["attempt"])
        with self.assertRaises(ValueError):
            b.check_roster([dict(r,review_generated=0) if r==record else r for r in self.rows])

    def test_different_denominators(self):
        for model, expected_gain, expected_loss in (("Q",51,0),("G",107,11)):
            data = [r for r in self.rows if r["model"]==model]
            self.assertEqual(sum(r["review_status"]=="ok" and r["relationships_status"]!="ok" for r in data),
                             expected_gain)
            self.assertEqual(sum(r["review_status"]!="ok" and r["relationships_status"]=="ok" for r in data),
                             expected_loss)


if __name__ == "__main__":
    unittest.main()
