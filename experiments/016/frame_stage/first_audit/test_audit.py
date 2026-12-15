import csv
import unittest
from unittest.mock import patch

import audit
from loops import first_label, repeated_end


def table(name):
    with (audit.OUT / (name + ".tsv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


class Check(unittest.TestCase):
    def test_repetition_detects_suffix_and_partial_cycle(self):
        row = repeated_end("shelf/panel/table/panel/table/panel/table/panel")
        self.assertEqual([row[k] for k in ("word_start", "period", "cycles", "extra")], [1, 2, 3, 1])
        self.assertTrue(row["exact"])
        self.assertFalse(repeated_end("object_1_box_object_2_box_object_3_box")["exact"])
        self.assertEqual(repeated_end("box bin box bin")["cycles"], 0)

    def test_does_not_repair(self):
        sample = '{"more":false,"nodes":[{"bbox":[0,1,2,3],"color":"x","kind":"item","label":"a b'
        i, label, details = first_label(sample)
        self.assertEqual(sample[i:], label)
        self.assertFalse(details["more"])
        for value in (sample.replace("label", "text"), sample + '"}]}', sample.replace("[{", "[{}, {")):
            with self.assertRaises(ValueError):
                first_label(value)

    def test_limit_future_events(self):
        selected = object.__new__(audit.First)
        selected.folder, selected.name = audit.HERE, "study"
        case = dict(run_id="study", task_id="abc/" + audit.ID)
        with patch.object(audit, "lines", return_value=[case, dict(task_id="next/other")]):
            self.assertEqual(list(selected.rows("tasks")), [case])

    def test_every_request_and_subtotal(self):
        self.assertEqual(audit.verify(), 9)
        summary = audit.read(audit.OUT / "summary.json")
        for m, tasks, calls in (("Q", 16, 7), ("G", 44, 35)):
            steps = [r for r in table("steps") if r["model"] == m]
            self.assertEqual(len({r["key"] for r in steps}), tasks)
            self.assertEqual(sum(r["response_sha"] != "-" for r in steps), calls)
            for field in ("http", "completion", "prompt", "http_s", "artifacts_bytes"):
                subs = [r for r in table("timing") if r["model"] == m and r["step"] == "subtotal"]
                self.assertAlmostEqual(sum(float(r[field]) for r in subs), summary[m]["total"][field], places=5)

    def test_field_and_downstream(self):
        cases = [r for r in table("labels") if r["outcome"] == "truncated"]
        self.assertEqual([(r["path"], int(r["cycles"]), r["exact"]) for r in cases],
                         [("nodes[0].label", n, "true") for n in (191, 366, 807)])
        started = [r for r in table("steps") if r["model"] == "G" and r["longest_occurrences"] != "-" and int(r["longest_occurrences"]) > 0]
        self.assertEqual((len(started), sum(int(r["longest_occurrences"]) for r in started)), (8, 12))

    def test_projection_is_not_success(self):
        review = [r for r in table("graphs") if r["model"] == "G" and r["stage"] == "review"]
        self.assertEqual([(r["merged_nodes"], r["exported_nodes"], r["record"]) for r in review],
                         [("0", "0", "incomplete"), ("12", "0", "incomplete")])
        self.assertEqual([r["missing_endpoint"] for r in review], ["31", "19"])
        summary = audit.read(audit.OUT / "summary.json")
        self.assertEqual([x["task"].split("/")[1] for x in summary["G"]["pool"]["incomplete"]],
                         ["0.2.0", "0.3.2"])


if __name__ == "__main__":
    unittest.main()
