"""Small mutation checks for the TUM archive, without a live model."""
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import tum_closeout as c


class Closeout(unittest.TestCase):
    def test_dispatch(self):
        data = gzip.decompress((c.CLOSED / "dispatch.json.gz").read_bytes())
        events = c.dispatch(data)
        self.assertEqual([e["event"] for e in events], ["start", "error", "start", "done", "paused"])
        doc = json.loads(data)
        with self.assertRaises(ValueError):
            c.dispatch(c.packed(dict(doc, log=doc["log"] + "extra")))
        for bad in (events[:-1], [*events[:-1], dict(events[-1], key="0" * 64)],
                    [*events[:-2], dict(events[-2], exit=1), events[-1]]):
            text = "\n".join(json.dumps(e) for e in bad)
            with self.assertRaises(ValueError):
                c.dispatch(c.packed(dict(doc, events=text, events_sha256=c.sha(text.encode()))))

    def test_clock_and_timer(self):
        chosen = next(r for r in c.tsv(c.CLOSED / "clock-steps.tsv") if r["task"].endswith("cabinet_00000239"))
        key, aid = chosen["task"], chosen["attempt"]
        timer = next(r for r in c.tsv(c.TUM / "Q/freiburg3_cabinet/timing.tsv") if r["task"] == key)
        start, end = timer["start"], timer["end"]
        self.assertGreater(c.stamp(start), c.stamp(end))
        duration = float(timer["seconds"])
        self.assertAlmostEqual(duration, 2.3285094)
        c.verify_interval({(aid,): chosen}, key, aid, start, end, duration)
        with self.assertRaises((ValueError, AssertionError, RuntimeError)):
            c.verify_interval({}, key, aid, start, end, duration)
        row = next(r for r in c.tsv(c.TUM / "Q/freiburg3_cabinet/tasks.tsv") if r["task"] == key)
        event = dict(utc=end, duration_s=duration, outcome=row["outcome"], attempt_id=aid,
                     request_sha256=timer["request"])
        c.check_timing(row, timer, start, event, timer["config"])
        for field in ("config", "request", "attempt", "end", "start", "seconds"):
            with self.assertRaises(ValueError):
                c.check_timing(row, dict(timer, **{field: "0"}), start, event, timer["config"])

    def test_content_addressed_files(self):
        name, data = "raw/01/0123/input.json", b'{"n":1}\n'
        files = {name: dict(size=len(data), sha256=c.sha(data))}
        with TemporaryDirectory() as d:
            target = Path(d)
            for path in ("../escape", "a/../b", "C:/other", "/other", "a\\b", "./a", "file:stream", "a//b"):
                with self.assertRaises(ValueError):
                    c.required_path(target, path)
            b = c.Bundle(target, restore=target)
            with self.assertRaises(ValueError):
                c.raw_file(b, files, name, data.replace(b"1", b"2"))
            c.raw_file(b, files, name, data)
            with self.assertRaises(ValueError):
                c.raw_file(b, files, name, data)
            with self.assertRaises(FileExistsError):
                c.write_once(target / name, b"different")
            self.assertEqual((target / name).read_bytes(), data)

    def test_readback(self):
        with TemporaryDirectory() as d:
            b = c.Bundle(Path(d), capture=True)
            self.assertEqual(b.block("example", lambda: b"example"), b"example")
            b.finished()
            copy = c.Bundle(Path(d))
            self.assertEqual(copy.block("example", None), b"example")
            copy.finished()
            other = c.Bundle(Path(d))
            (Path(d) / "example.gz").write_bytes(gzip.compress(b"changed"))
            other.block("example", None)
            with self.assertRaises(ValueError):
                other.finished()

    def test_totals(self):
        rows = list(c.tsv(c.CLOSED / "counts.tsv"))
        self.assertEqual({r["method"] for r in rows}, c.OLD | c.DIRECT | c.REVIEW)
        self.assertEqual(sum(int(r["planned"]) for r in rows), 1185 * 21)
        for r in rows:
            self.assertEqual(int(r["attempts"]) + int(r["upstream_failed"]), int(r["planned"]))
            self.assertEqual(sum(int(r[f]) for f in ("ok", "invalid", "truncated")), int(r["attempts"]))
        self.assertEqual(sum(int(r["attempts"]) for r in rows if r["origin"] == c.ZIP), 10665)
        self.assertEqual(sum(int(r["attempts"]) for r in rows if r["origin"] == "git-tum-472"), 8723)


if __name__ == "__main__":
    unittest.main()
