import json
import unittest
from collections import Counter
from unittest.mock import patch

from assets05 import Sources, sha
from audit05 import counters, create, OUT, verify
from evidence05 import ledger, prefix, registration, results, tasks


def event(seq, **kwargs):
    return json.dumps(dict({"run_id": "sample", "task_id": "u", "stage": "record",
                            "config_sha256": "cfg", "state": "planned", "utc": "first",
                            "event_seq": seq}, **kwargs)).encode() + b"\n"


class Snapshot(unittest.TestCase):
    def test_tail_in_progress(self):
        data = event(1) + event(2, state="running")
        a = prefix(data + b'{"event_se', "sample", "cfg")
        self.assertEqual((a["events"], a["tasks"], a["records_ok"], a["sha256"]), (2, 1, 0, sha(data)))
        self.assertEqual(json.loads(a["outcomes"]), {"running": 1})
        b = prefix(data + event(3, state="finished", outcome="truncated"), "sample", "cfg")
        self.assertEqual(b["records_ok"], 0)

    def test_duplicate_sequence_or_wrong_config(self):
        for data in (event(1) + event(1), event(1, config_sha256="other"), event(1, run_id="other")):
            with self.assertRaises(ValueError):
                prefix(data, "sample", "cfg")

    def test_absent_then_started(self):
        with patch("pathlib.Path.is_file", return_value=False):
            a = tasks(Sources(), "sample")
        with patch("pathlib.Path.is_file", side_effect=AssertionError):
            self.assertEqual(tasks(Sources(), "sample", a), a)

    def test_counters_preserve_splits(self):
        src = Sources()
        info, paths, *plan = registration(src)
        self.assertEqual((len(paths), len(set(paths))), (128, 128))
        self.assertEqual(sum(sum(v.values()) for v in info["actions"].values()), 1224)
        rows = ledger(src, plan, [])
        count = counters(rows)
        self.assertEqual(count["current"]["登録のみ"], 30)
        self.assertEqual(count["previous"]["当該試験未確認"], 68)
        self.assertEqual(count["current"]["当該試験未確認"], 42)
        attempts = [dict(folder=folder, events=1) for folder in paths if folder.endswith("-k2-G")]
        changed = ledger(src, plan, attempts)
        self.assertEqual(counters(changed)["current"]["一部試行"], 2)
        self.assertEqual(Counter(r["判定05"] for r in changed if r["split"] == "independent"),
                         {"独立実写不足": 231})
        changed[-1]["判定05"] = "登録のみ"
        with self.assertRaises(ValueError):
            counters(changed)

    def test_main_metric_is_one_second(self):
        values = results(Sources())
        self.assertEqual([(values["perception"][k]["second_1"], values["perception"][k]["exact_1"])
                          for k in ("grouped-30", "five-30", "single-30")], [(6, 5), (27, 27), (29, 29)])
        self.assertEqual(values["transfer"]["scores"]["guard+T"]["loss"], 7)
        self.assertEqual(values["deadline"]["changed"], 15)

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            create(OUT.parent)

    def test_terminal_records_include_incomplete(self):
        facts = verify()
        pair = [r for r in facts["journals"] if r["events"] and r["folder"].startswith("frame_stage/")]
        self.assertEqual(len(pair), 2)
        for r in pair:
            outcome = "ok" if r["folder"].endswith("-Q") else "incomplete"
            self.assertEqual(json.loads(r["stages"])["record/" + outcome], 2)
            stream = (OUT.parents[2] / r["folder"] / "tasks.jsonl")
            with stream.open("rb") as journal:
                events = [json.loads(x) for x in journal.read(r["prefix_bytes"]).splitlines()]
            done = [x for x in events if x["stage"] == "record" and x["state"] == "finished"]
            self.assertEqual({x["unit_id"] for x in done}, {"ego_7115c084e3af_00000000"})
            self.assertEqual({x["condition_id"].split("-")[-1] for x in done}, {"global", "local"})


if __name__ == "__main__":
    unittest.main()
