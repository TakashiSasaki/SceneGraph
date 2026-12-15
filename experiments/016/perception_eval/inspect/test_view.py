"""Use synthetic predictions only. The 25 real videos and stills are read-only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import gzip
import json
import subprocess
import unittest

import build as b
import test_scoring as t


def tiny():
    ref, times = t.fixture()
    pred = t.blank(times)
    t.fill(pred, t.A, 0, [t.node("n1", "book", t.SMALL)])
    t.fill(pred, t.A, 30, [t.node("n2", "bag", t.BIG)])
    t.simultaneous(pred, t.B, 30)
    t.fill(pred, t.C, 0, [t.node("item", "book", t.SMALL)])
    t.fill(pred, t.C, 30, [t.node("n3", "book", t.SMALL),
           t.node("n4", "bag", t.BIG), t.node("n5", "</summary><script>bad", t.BIG)], [t.edge("n4", "n3")])
    for f in [0, 30]:
        t.fill(pred, t.D, f, status="upstream_failed")
    images = {i:dict(src=f"still{i}.jpg", w=640, h=480, sampled=i in b.sc.grid(63))
              for i in (0, 15, 30, 45, 60, 62)}
    clips = {t.V:dict(src="v.mp4", images=images, times=list(times[t.V].values()))}
    return b.project(pred, [ref], times, clips)


class ViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        refs, times, clips, inputs = b.media()
        cls.refs = refs
        cls.pred, cls.inputs = t.blank(times), inputs
        cls.view = b.project(cls.pred, refs, times, clips)

    def test_same_frame_and_failure(self):
        view = tiny()
        a, _, c, d = view["events"]
        self.assertEqual([a["arms"][k]["state"] for k in b.CONDITIONS], ["split","both","both","failed"])
        self.assertEqual(a["arms"][t.B]["forward"], [30])
        self.assertEqual(a["arms"][t.C]["reverse"], [30])
        self.assertEqual(c["arms"][t.A]["state"], "unsampled")
        self.assertEqual(d["arms"][t.A]["state"], "unlabelled")
        self.assertEqual(view["clips"][t.V]["images"][30]["arms"][t.B]["matches"][4]["assigned_iou"], 1.)

    def test_partial_matches_require_joint_annotations(self):
        row = dict(sampled=True, joint=True, both=False)
        unlabelled = dict(joint_ok=False, left_node="a", right_node=None)
        left = dict(unlabelled, joint_ok=True)
        right = dict(joint_ok=True, left_node=None, right_node="b")
        self.assertEqual(b.status(row, [unlabelled, right]), "right")
        self.assertEqual(b.status(row, [left]), "left")
        self.assertEqual(b.status(row, [left, right]), "split")

    def test_public_grid_and_local_links(self):
        self.assertEqual(b.validate(self.view), dict.fromkeys(b.CONDITIONS, 0))
        for v in self.view["clips"].values():
            self.assertTrue((b.HERE/v["src"]).is_file())
            for shot in v["images"].values():
                self.assertTrue((b.HERE/shot["src"]).is_file())
                self.assertEqual(set(shot["arms"]), set(b.CONDITIONS) if shot["sampled"] else set())
        no = {(e["clip"],e["action"]) for e in self.view["events"] if not e["arms"][t.A]["joint"]}
        self.assertEqual(no, {("video_3680", 2), ("video_9872", 8)})
        self.assertEqual(len(self.view["clips"]["video_2629"]["times"]), 399)

    def test_fixture_receipt_and_tamper(self):
        cfg = b.read(b.EVAL/"registration/config.json")
        with TemporaryDirectory(dir=b.HERE) as tmp, patch.object(b, "EVAL", Path(tmp)):
            area = b.EVAL/"predictions"
            area.mkdir()
            (b.EVAL/"registration").mkdir()
            (b.EVAL/"registration/config.json").write_bytes(b.packed(cfg))
            blobs = {"candidates.jsonl.gz":gzip.compress(b"\n".join(map(b.packed, self.pred))),
                     "attempts.jsonl.gz":gzip.compress(b"")}
            for name, raw in blobs.items():
                (area/name).write_bytes(raw)
            report = dict(job=b.digest(cfg), outputs={"ok":len(self.pred)},
                          hashes={k:b.digest(v) for k,v in blobs.items()})
            (area/"receipt.json").write_bytes(b.packed(report))
            self.assertEqual(b.predictions(self.inputs)[0], self.pred)
            (area/"attempts.jsonl.gz").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "changed detector"):
                b.predictions(self.inputs)

    def test_serialization(self):
        files = b.outputs(tiny(), dict(job="fixture", hashes={}))
        code = files["evidence.js"]
        self.assertNotIn(b"<script>", code)
        self.assertEqual(json.loads(files["proof.json"])["evidence"], b.digest(code))
        self.assertEqual(code, b.outputs(tiny(), dict(job="fixture", hashes={}))["evidence.js"])

    def test_location_receipt(self):
        files = b.sc.tables(self.pred, self.refs)
        root = b.EVAL
        report = dict(job="fixture", hashes={"candidates.jsonl.gz":"fixture"})
        with TemporaryDirectory(dir=b.HERE) as tmp, patch.object(b,"EVAL",Path(tmp)):
            self.assertFalse(b.compare_assessment(self.pred, self.refs, report))
            code = {}
            for name in ("scoring.py", "location.py", "assess.py"):
                (b.EVAL/name).write_bytes((root/name).read_bytes())
                code[name] = b.sha(root/name)
            folder = b.EVAL/"assessment/detector"
            folder.mkdir(parents=True)
            for name, data in files.items():
                (folder/name).write_bytes(data)
            receipt = dict(study="fixture", sources=report["hashes"], reference=b.sha(b.REFERENCE),
                           code=code, hashes={k:b.digest(v) for k,v in files.items()})
            (folder/"receipt.json").write_bytes(b.packed(receipt))
            self.assertTrue(b.compare_assessment(self.pred, self.refs, report))
            (folder/"events.tsv").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "different assessment"):
                b.compare_assessment(self.pred, self.refs, report)

    def test_node(self):
        data = b.packed(dict(tiny=tiny(), grid=self.view))
        subprocess.run(["node", str(b.HERE/"test_ui.js")], input=data, check=True, cwd=b.HERE)


if __name__ == "__main__":
    unittest.main()
