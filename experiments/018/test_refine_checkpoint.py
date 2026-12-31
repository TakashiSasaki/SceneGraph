"""Offline tamper tests against a complete, read-only fragment of the saved prefix."""
import gzip
import io
import json
import unittest
import zipfile

import refine_checkpoint as ref


def first_frame():
    file, = ref.FOLDER.glob("verifyQ-0001-*.jsonl.gz")
    with gzip.open(file, "rb") as f:
        h, *entries = [json.loads(next(f)) for _ in range(5)]
    h["through"] = 1
    h["end"] = entries[-1]["task"]["utc"]
    name = "R2-D/"+entries[0]["task"]["unit_id"]
    h["detector_attempts"] = {name:h["detector_attempts"][name]}
    return [h, *entries]


def verify(rows):
    return ref.verify(b"\n".join(map(ref.pack, rows))+b"\n")


class Check(unittest.TestCase):
    def test_intervals(self):
        h = first_frame()[0]
        h2 = dict(h,first=2,through=3,end="2027-01-01T00:00:00+00:00")
        ref.extend(None,h)
        ref.extend(h,h2)
        for row in (h,dict(h2,first=3),dict(h2,server="Q-000000000000"),dict(h2,end=h["end"])):
            with self.assertRaises(ValueError):
                ref.extend(h,row)
    def test_dependencies(self):
        rows = first_frame()
        _, counts = verify(rows)
        self.assertEqual(sum(c["calls"]+c["upstream_failed"]+c["no_candidates"] for c in counts.values()), 4)
        rows[1]["events"]["end"]["parent_attempt_ids"][0] = "0"*32
        with self.assertRaisesRegex(ValueError, "attempt mismatch"):
            verify(rows)

    def test_altered_input(self):
        rows = first_frame()
        rows[1]["artifacts"][0]["text"] += " "
        with self.assertRaisesRegex(ValueError, "artifact mismatch"):
            verify(rows)

    def test_failed_dependency(self):
        rows = first_frame()
        entry = next(e for e in rows[1:] if e["task"]["state"] == "upstream_failed")
        entry["task"]["state"] = "finished"
        with self.assertRaisesRegex(ValueError, "wrong failed dependency"):
            verify(rows)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            verify(first_frame()[:-1])

    def test_time_order(self):
        rows = first_frame()
        rows[1]["events"]["end"]["utc"] = rows[0]["start"]
        with self.assertRaisesRegex(ValueError, "attempt timing"):
            verify(rows)

    def test_dino(self):
        rows = first_frame()
        detector, = rows[0]["detector_attempts"]
        rows[0]["detector_attempts"][detector] = "0"*32
        with self.assertRaisesRegex(ValueError, "DINO source mismatch"):
            verify(rows)

    def test_input_states(self):
        d = "R2-D/a"
        q = "R1-Q/a"
        parents = {d: ("id", "ok", 0), q: ("id", "invalid", None)}
        self.assertEqual(ref.category(parents, [d]), "no_candidates")
        self.assertEqual(ref.category(parents, [q,d]), "upstream_failed")
        parents[d] = ("id", "ok", 1)
        self.assertEqual(ref.category(parents, [d]), "eligible")
        self.assertEqual(ref.category(parents, [q,d]), "upstream_failed")

    def test_compare_skipped_row_to_archive(self):
        h, *records = first_frame()
        raw = b"\n".join(map(ref.pack,[h,*records]))+b"\n"
        for omit in (False, True):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as z:
                def journal(name, items):
                    z.writestr(name+".jsonl", b"".join(ref.pack(i)+b"\n" for i in items))
                z.writestr("summary.json", ref.pack(dict(first_open=None)))
                z.writestr("servers/"+h["server"]+"/ready.json", ref.pack(h["ready"]))
                journal("checks", [dict(utc=h["start"], stage=h["stage"], event="start")])
                journal("tasks", [r["task"] for r in records])
                journal("attempts", [a for r in records for a in r["events"].values()])
                journal("artifacts", [a["metadata"] for r in records for a in r["artifacts"]])
                journal("predictions", [r["prediction"] for r in records if r["events"] or not omit])
            with zipfile.ZipFile(data) as z:
                if omit:
                    with self.assertRaisesRegex(ValueError, "final predictions differ"):
                        ref.compare_final(raw, z)
                else:
                    ref.compare_final(raw, z)


if __name__ == "__main__":
    unittest.main()
