import unittest
from unittest.mock import patch

import evidence as ev


class DevelopmentEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.tables = ev.generate("dev8-v1")

    def test_actions_and_actual_gains(self):
        doc = self.doc
        self.assertEqual(len(doc["data"]), 8)
        self.assertEqual(len(doc["methods"]), 36)
        for r in self.tables["table"]:
            cells = [x["cells"][r["condition_id"]] for x in doc["data"]]
            self.assertEqual(sum(v["hit"] for v in cells), r["hit"])
            self.assertEqual(sum(len(v["edges"]) for v in cells), r["edges"])
            self.assertEqual(sum(v["selected"] for v in cells), r["selected_hits"])
        for p in self.tables["primary"]:
            for x in p["images"]:
                cells = next(r["cells"] for r in doc["data"] if r["id"] == x["id"])
                d = cells[p["other"]]["hit"] - cells[p["base"]]["hit"]
                self.assertEqual(d, int(x["change"].startswith("gain_")) - int(x["change"].startswith("lost_")))

    def test_target_pair_trail(self):
        for item in self.doc["data"]:
            for k, c in item["cells"].items():
                self.assertIn("graph/"+k+"/"+item["id"], c["links"])
                if c["both"] and k in ("A-OQ-PQ", "A-OG-PG", "A-D-PG", "A-D-PQ"):
                    pairs = [t for t in c["links"] if t.startswith("link/") and "/P/" in t]
                    self.assertTrue(pairs)
                    for tid in pairs:
                        attempts = self.doc["refs"][tid]
                        self.assertTrue(attempts)
                        self.assertIn("crop.jpg", self.doc["files"][attempts[0]]["paths"])

    def test_reject_modified_artifact(self):
        s, _, _, _, stream = ev.get_run("dev8-v1")
        tid = next(t for t, attempts in self.doc["refs"].items() if attempts)
        with patch.object(ev, "sha", return_value="invalid"):
            with self.assertRaisesRegex(ValueError, "changed evidence"):
                ev.files(s, stream, {tid})


if __name__ == "__main__":
    unittest.main()
