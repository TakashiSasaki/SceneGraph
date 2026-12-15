import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import archive_current as archive
from compare import (REPORTS, cells, contrast, crop_summary, crops, publish, summarize)


def example(k, code="unknown"):
    return dict(label=k, state=code, direct=code, line=2, negative_lines=[], positive_lines=[])


def fake(status="ok", nodes=None):
    return dict(task="D00/photo", status=status, data={"nodes": nodes or []} if status == "ok" else None)


class Cases(unittest.TestCase):
    def setUp(self):
        self.refs = {("a", k): example(k) for k in archive.CLASSES}
        self.refs["a", "person"] = example("person", "absent")
        self.refs["a", "hat"] = example("hat", "presence_evidence")

    def test_forbid_non_development_run_before_loading(self):
        for name in ["dev40-v2", "../dev8-v1", "anything"]:
            with self.assertRaisesRegex(ValueError, "development only"):
                archive.snapshot(name)

    def test_negative_subclass_cannot_imply_parent_absence(self):
        row = dict(human_labels=[dict(line=2, description="Woman", confidence=0)],
                   box_lines=[], vrd_lines=[], selected=[], negative_lines=[], positive_lines=[], state="unknown")
        self.assertEqual(("unknown", "unknown"), archive.classify("person", row))
        row["human_labels"].append(dict(line=7, description="Man", confidence=1))
        row.update(positive_lines=[7], state="presence_evidence")
        self.assertEqual(("presence_evidence", "unknown"), archive.classify("person", row))

    def test_positive_veto_and_conflict_separate(self):
        row = dict(human_labels=[dict(line=5, description="Person", confidence=0)],
                   box_lines=[30], vrd_lines=[], selected=[], negative_lines=[5], positive_lines=[], state="conflict")
        self.assertEqual(("conflict", "absent"), archive.classify("person", row))
        row["state"] = "absent"
        with self.assertRaisesRegex(ValueError, "assignment"):
            archive.classify("person", row)

    def test_pair_unknown_not_a_false_positive(self):
        a = list(cells("a", "D00", fake(), self.refs))
        candidates = [dict(id=str(i), label=k) for i, k in enumerate(["person", "person", "cup", "hat"])]
        b = list(cells("a", "OQ", fake(nodes=candidates), self.refs))
        s = summarize("OQ", b)
        self.assertEqual((s["emitted_absent"], s["nodes_absent"], s["absent_images"]), (1, 2, 1))
        self.assertEqual((s["emitted_unknown"], s["emitted_presence_evidence"]), (1, 1))
        paired = {x["state"]: x for x in contrast(a, b)}
        self.assertEqual((paired["absent"]["new"], paired["absent"]["boxes_after"]), (1, 2))
        self.assertEqual(paired["unknown"]["new"], 1)

    def test_failed_is_missing_never_silence(self):
        a = list(cells("a", "D00", fake(), self.refs))
        b = list(cells("a", "OQ", fake("invalid"), self.refs))
        self.assertEqual(summarize("D00", a)["empty"], 1)
        self.assertEqual(summarize("OQ", b)["empty"], 0)
        self.assertEqual(summarize("OQ", b)["eligible_absent"], 0)
        self.assertIsNone(b[0]["count"])
        self.assertEqual(sum(x["unpaired"] for x in contrast(a, b)), 10)
        self.assertEqual(sum(x["gone"] for x in contrast(a, b)), 0)
        with self.assertRaisesRegex(ValueError, "pairing"):
            list(contrast(a, b[::-1]))

    def test_d08_is_a_conditional_observation(self):
        seeds = [dict(id="n"+str(i), label="cup") for i in range(2)]
        entries = [dict(original=n, selection=dict(status="ok", nodes=[n]), rect=[2, 3, 4, 5],
                        comparisons=[dict(iou=v)]) for n, v in zip(seeds, (.5, .49))]
        tasks = dict(D00=fake(nodes=seeds), D08=dict(task="D08/a", status="ok", data=dict(details=entries)))
        data = crops("a", tasks, self.refs)
        s = next(x for x in crop_summary(data) if x["state"] == "unknown")
        self.assertEqual((s["seeds"], s["unique_image_classes"], s["repeated"]), (2, 1, 1))
        tasks["D08"] = fake("invalid")
        self.assertIsNone(crops("a", tasks, self.refs)[0]["repeated"])
        tasks["D00"] = fake("upstream_failed")
        self.assertEqual(crops("a", tasks, self.refs), [])

    def test_pending_includes_unplanned_and_running(self):
        obj = SimpleNamespace(status=lambda t, _: {"D00/a": "unplanned", "Q/joint/a": "running"}.get(t, "ok"))
        self.assertEqual(archive.pending(obj, [dict(id="a")]), {"D00/unplanned": 1, "JQ/running": 1})

    def test_corrupt_archive_rejected(self):
        with TemporaryDirectory(dir=archive.HERE) as tmp:
            p = Path(tmp)
            (p/"response.bin").write_bytes(b"bad")
            event = dict(task_id="t", selected_attempt_id="a", output_artifact_ids=["f"])
            art = dict(task_id="t", attempt_id="a", size=3, sha256=archive.digest(b"old"), path="response.bin")
            obj = SimpleNamespace(tasks={"t": event}, artifacts={"f": art}, folder=p)
            with self.assertRaisesRegex(ValueError, "artifact changed"):
                archive.verified_files(obj, "t")
            art["path"] = "../forbidden"
            with self.assertRaisesRegex(ValueError, "ownership"):
                archive.verified_files(obj, "t")

    def test_no_overwrite(self):
        with TemporaryDirectory(dir=archive.HERE) as tmp:
            folder = Path(tmp)/"report"
            publish(folder, {"table.tsv": b"first"}, True)
            with self.assertRaisesRegex(ValueError, "report drift"):
                publish(folder, {"table.tsv": b"second"}, True)
            self.assertEqual((folder/"table.tsv").read_bytes(), b"first")


class SavedDevelopment(unittest.TestCase):
    def test_saved_states(self):
        archive.pinned()
        refs = archive.references(list(archive.stream_rows(archive.DEV / "dev8.jsonl")))
        self.assertEqual(len(refs), 80)
        self.assertEqual(sum(x["state"] == "absent" for x in refs.values()), 1)
        self.assertEqual(sum(x["state"] == "presence_evidence" for x in refs.values()), 17)
        self.assertEqual(sum(x["direct"] == "presence_evidence" for x in refs.values()), 11)

    def test_saved_artifacts_and_denominators(self):
        folder = REPORTS / "dev8-v1"
        receipt = json.loads((folder/"receipt.json").read_bytes())
        self.assertEqual(receipt["dev8_nodes_checked"], 1692)
        self.assertEqual(receipt["rows"]["cells.jsonl.gz"], 8*27*10)
        for f, expected in receipt["decoded_sha256"].items():
            raw = (folder/f).read_bytes()
            self.assertEqual(archive.digest(gzip.decompress(raw) if f.endswith(".gz") else raw), expected)
        with (folder/"summary.tsv").open(encoding="utf8") as stream:
            summary = {x["method"]: x for x in csv.DictReader(stream, delimiter="\t")}
        self.assertEqual(set(summary), set(archive.METHODS))
        self.assertNotIn("D08", summary)
        self.assertEqual(summary["D07-tiles"]["failed"], "2")
        self.assertEqual(summary["D07-tiles"]["eligible_unknown"], "46")
        self.assertEqual([k for k, x in summary.items() if int(x["emitted_absent"])], ["D03-020"])


if __name__ == "__main__":
    unittest.main()
