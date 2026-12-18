import json
from pathlib import Path
import tempfile
import unittest

from schedule import COLUMNS, schedule, serialize
from survey import check_interval, forest, indexed, inspect, question_key


class SurveyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.forms = schedule()

    def run_forms(self):
        for key, rows in self.forms.items():
            (self.root/(key+".tsv")).write_bytes(serialize(COLUMNS[key], rows))
        return inspect(self.root)

    def test_blank_slots(self):
        results = self.run_forms()
        for split, n in (("development",8), ("independent",24)):
            data = results[split]
            self.assertEqual([data["planned_sites"],data["planned_visits"],data["planned_questions"]],
                             [n, n*3, n*10])
            self.assertFalse(data["manifest_visits"] or data["answerability_entered"] or data["two_review_entries"])

    def test_site_reuse(self):
        for x in self.forms["sites"][:2]:
            x["location_group"] = "site-A"
        with self.assertRaisesRegex(ValueError, "split overlap"):
            self.run_forms()

    def test_stock_reuse(self):
        for x in self.forms["sites"][:2]:
            self.forms["inventory"].append(dict(scene_id=x["scene_id"], session_id="T0", entity_id="a"))
        with self.assertRaisesRegex(ValueError, "split overlap"):
            self.run_forms()

    def test_repeated_source(self):
        for row in self.forms["sites"][:2]:
            folder = self.root/row["split"]
            folder.mkdir()
            clip = dict(scene_id=row["scene_id"],session_id="T0",clip_id="X",kind="video",sha256="3"*64)
            (folder/"sources.json").write_text(json.dumps(dict(split=row["split"], clips=[clip])))
        with self.assertRaisesRegex(ValueError, "split overlap"):
            self.run_forms()

    def test_repeated_wording(self):
        self.forms["questions"][0]["text"] = "A の箱"
        self.forms["questions"][10]["paraphrase"] = "Ａの箱"
        with self.assertRaisesRegex(ValueError, "split overlap"):
            self.run_forms()

    def test_inventory(self):
        self.assertEqual(forest({"i":"b", "b":"s", "s":""}), {"s":0,"b":1,"i":2})
        for wrong in ({"x":"x"}, {"x":"y","y":"x"}, {"x":"missing"}):
            with self.assertRaises(ValueError):
                forest(wrong)

    def test_absent(self):
        self.forms["questions"][9].update(author="a", at_ms="50", scope="q", text="q", paraphrase="p")
        self.forms["answers"][9].update(answerability="absent")
        with self.assertRaisesRegex(ValueError, "unverified absence"):
            self.run_forms()

    def test_old_time(self):
        cases = {"k":("s","T1",[40,50])}
        row = dict(start_ms=40,end_ms=50,scene_id="s",session_id="T1",clip_id="k")
        check_interval(row,cases)
        with self.assertRaisesRegex(ValueError,"decoded frame"):
            check_interval(dict(row,start_ms=41,end_ms=49),cases)
        with self.assertRaisesRegex(ValueError,"wrong clip"):
            check_interval(dict(row,session_id="T2"),cases)

    def test_inconsistent_review(self):
        self.forms["review_a"][0]["reviewer"]="p1"
        self.forms["review_b"][0]["reviewer"]="Ｐ１"
        with self.assertRaisesRegex(ValueError, "same reviewer"):
            self.run_forms()

    def test_cannot_mark_empty_as_adjudicated(self):
        self.forms["consensus"][0]["decision"]="unverified"
        with self.assertRaisesRegex(ValueError, "consensus before review"):
            self.run_forms()

    def test_unchanged_t1(self):
        sid=self.forms["sites"][0]["scene_id"]
        for t in ("T0","T1"):
            for key in ("external","small","object"):
                current = "external" if t == "T0" else "small"
                self.forms["inventory"].append(dict(scene_id=sid,session_id=t,entity_id=key,
                                                    parent=current if key=="object" else ""))
        self.assertEqual(self.run_forms()["development"]["changed_t1_ids_or_parents"],1)

    def test_no_lost_slots(self):
        self.forms["questions"].pop()
        with self.assertRaisesRegex(ValueError, "changed slot count"):
            self.run_forms()

    def test_zero_and_duplicates(self):
        self.assertEqual(len(indexed([dict(phase=0)],"phase")), 1)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            indexed([dict(phase=0),dict(phase=0)],"phase")


if __name__ == "__main__":
    unittest.main()
