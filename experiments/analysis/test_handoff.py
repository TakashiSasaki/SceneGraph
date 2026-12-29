"""Offline checks for the analysis handoff. No Git history or inference required."""
from contextlib import redirect_stdout
import io
import json
import re
import unittest

import audit
import guide
import source_index

HERE = audit.HERE
read = audit.read


class EvidenceChecks(unittest.TestCase):
    def test_attempt_index_does_not_fill_missing_times(self):
        import archive_outputs as ar
        row = dict(run="demo", registration_sha256="pin")
        start = dict(attempt_id="a", attempt_no=1, task_id="one", request_sha256="req", utc="start")
        end = dict(utc="stop", duration_s=None, outcome="interrupted", log_ref="raw/a")
        first = dict(start, attempt_id="b", task_id="two")
        second = dict(start, attempt_id="c", attempt_no=2, retry_of="a")
        results = {"a": (1, start, 2, end),
                   "c": (3, second, 5, dict(end, outcome="ok", duration_s=0.0, log_ref="raw/c"))}
        files = {"raw/" + a + "/" + name + ".json": (name + a,) for a in "ac" for name in ("input", "output")}
        items = ar.trial_index(row, results, {"b": (4, first)}, [], files)
        self.assertEqual([r["attempt"] for r in items], ["a", "c", "b"])
        self.assertEqual([r["duration_s"] for r in items], ["", 0.0, ""])
        self.assertEqual([r["output_sha256"] for r in items], ["outputa", "outputc", ""])
        self.assertEqual(items[1]["retry_of"], "a")
        self.assertFalse(items[2]["end"] or items[2]["outcome"])

    def test_archived_outputs(self):
        import archive_outputs as ar
        with redirect_stdout(io.StringIO()):
            ar.run()
        actual = read(HERE / "artifacts.tsv")
        self.assertEqual(299, len(actual))
        self.assertEqual(429853, sum(int(r["ends"]) for r in actual))
        self.assertEqual(429850, sum(int(r["timed"]) for r in actual))
        self.assertEqual(24446, sum(int(r["derived_crop"]) for r in actual))
        self.assertEqual(25176, sum(int(r["derived_wire"]) for r in actual))
        self.assertTrue(all(int(r["unresolved"]) == 0 for r in actual))
        starter, = [r for r in actual if r["run"] == "repetition-g-v1"]
        self.assertEqual(starter["packages"], "first-retry-v1")
        self.assertEqual(starter["first_attempt"], "c380fc6e79644f4684b2733e7528d61a")
        self.assertEqual(starter["ends"], "18")

    def test_archive_rejects_bad_raw_trial(self):
        import archive_outputs as ar
        fp = "d" * 64
        req = {"model": "demo", "settings": {"seed": 1}}
        info = dict(request_sha256=ar.digest(ar.canonical([fp, req])), outcome="invalid",
                    retryable=False, error=None, duration_s=1.25)
        trial = dict(info, attempt_id="example")
        ar.verify_object("request", ar.canonical(req), trial, fp)
        ar.verify_object("response", ar.canonical(info), trial, fp)
        with self.assertRaises(ValueError):
            ar.verify_object("request", ar.canonical(dict(req, settings={"seed": 2})), trial, fp)
        for change in (dict(duration_s=0), dict(outcome="ok"), dict(request_sha256="x")):
            with self.assertRaises(ValueError):
                ar.verify_object("response", ar.canonical(dict(info, **change)), trial, fp)

    def test_clock_step_requires_evidence(self):
        import archive_outputs as ar
        example = next(r for r in read(HERE / "clock-steps.tsv") if float(r["utc_seconds"]) < 0)
        args = (example["start"], example["end"], float(example["duration_s"]))
        self.assertEqual(ar.discrepancy(*args, [example])["status"], "matched")
        self.assertEqual(ar.discrepancy(*args, [])["status"], "unresolved")
        self.assertEqual(ar.discrepancy(*args, [dict(example, delta_ms=0)])["status"], "unresolved")

    def test_public_metadata(self):
        import archive_outputs as ar
        spec = dict(release="v1", package="evidence", bytes="5", sha256="1"*64)
        a = dict(name="evidence.zip", size=5, state="uploaded", digest="sha256:"+"1"*64,
                 browser_download_url="https://github.com/TakashiSasaki/SceneGraph/releases/download/v1/evidence.zip")
        with redirect_stdout(io.StringIO()):
            ar.remote_check([spec], [dict(tag_name="v1", draft=False, assets=[a])])
        for change in (dict(digest="sha256:"+"0"*64), dict(size=3), dict(state="new"), dict(name="other")):
            with self.assertRaises(ValueError):
                ar.remote_check([spec], [dict(tag_name="v1", draft=False, assets=[dict(a, **change)])])

    def test_timing_tables(self):
        with redirect_stdout(io.StringIO()):
            audit.run()
        rows = read(HERE / "early.tsv")
        self.assertEqual(14, len(rows))
        self.assertEqual([("002", "12")],
                         [(r["series"], r["untimed"]) for r in rows if int(r["untimed"])])
        final = read(HERE / "early-settings.tsv")
        self.assertEqual(len({r["batch_id"] for r in final}), len(final))
        for row in rows:
            self.assertEqual(int(row["main"]),
                             sum(int(r["rows"]) for r in final if r["series"] == row["series"]))

    def test_exception_is_not_original_success(self):
        gaps = read(HERE / "exceptions.tsv")
        open_items = [r for r in gaps if r["outcome"] == "open"]
        self.assertEqual(1, len(open_items))
        self.assertEqual("-", open_items[0]["later_ok"])
        for r in gaps:
            if r["outcome"] == "interrupted":
                self.assertNotIn(r["later_ok"], ("-", r["attempt_id"]))
                self.assertGreater(float(r["later_seconds"]), 0)

    def test_corrupt_durations(self):
        self.assertEqual("0", audit.seconds(0))
        for number in (-1, None, True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                audit.seconds(number)

    def test_incomplete_attempt_not_an_end(self):
        start = dict(attempt_id="a", task_id="t", event="start")
        end = dict(start, event="end")
        def pairs(*items):
            return audit.attempt_pairs(b"\n".join(json.dumps(r).encode() for r in items))
        self.assertIsNone(pairs(start)[0][1])
        self.assertEqual(pairs(start, end)[0][2], 2)
        for invalid in ((end,), (start, start), (start, end, end),
                        (start, dict(end, task_id="mismatched"))):
            with self.assertRaises(ValueError):
                pairs(*invalid)

    def test_declared_code_coverage(self):
        runs = read(HERE / "runs.tsv")
        links = read(HERE / "code-links.tsv")
        versions = read(HERE / "code-versions.tsv")
        with redirect_stdout(io.StringIO()):
            source_index.check(runs, links, versions)
        self.assertTrue(all(re.fullmatch("[0-9a-f]{64}", r["sha256"]) for r in versions))
        with self.assertRaises(ValueError):
            source_index.check(runs, links, versions[1:])
        with self.assertRaises(ValueError):
            source_index.check(runs, links + links[:1], versions)

    def test_replay_scope_and_normalization(self):
        import replay_saved as replay
        cases = list(replay.cases())
        expected = [(key, script, name) for key, script, args, outputs in cases for name in outputs]
        observed = [(r["series"], r["script"], r["result"]) for r in read(HERE / "replayed.tsv")]
        self.assertEqual(expected, observed)
        self.assertEqual(len(set(expected)), 38)
        self.assertEqual({k for k, _, _ in observed}, {f"{i:03}" for i in range(1, 15)})
        normalize = replay.normalized
        self.assertEqual(normalize("a.json", b'{"a":1, "b":2}\r\n'),
                         normalize("a.json", b'{"b":2,"a":1}'))
        self.assertNotEqual(normalize("a.jsonl", b'1\n2'), normalize("a.jsonl", b'2\n1'))
        self.assertNotEqual(normalize("a.json", b'[1,2]'), normalize("a.json", b'[2,1]'))
        self.assertNotEqual(normalize("a.md", b'text'), normalize("a.md", b'text '))

    def test_model_file_pins(self):
        records = read(HERE / "model-files.tsv")
        self.assertEqual(len(audit.unique(records, "key")), 48)
        old, tum = [set(r["sha256"] for r in records if tag in r["scope"].split())
                    for tag in ("test-v1", "tum-k2-v1")]
        self.assertEqual(old, tum)
        self.assertEqual(sum("test-v1" in r["scope"] for r in records), 46)
        for r in records:
            self.assertRegex(r["sha256"], "^[0-9a-f]{64}$")

    def test_topics(self):
        topics = read(HERE / "topics.tsv")
        observations, basis = audit.table("observations"), audit.table("basis")
        guide.index(topics, observations, basis)
        for bad in (topics[:-1], topics + topics[:1],
                    topics[1:] + [dict(topics[0], questions="missing-question")]):
            with self.assertRaises(ValueError):
                guide.index(bad, observations, basis)

    def test_workload(self):
        with redirect_stdout(io.StringIO()) as output:
            guide.workload()
        self.assertIn("4740 件", output.getvalue())
        self.assertIn("9480 送信可能 3983", output.getvalue())

    def test_doc_paths_in_index(self):
        listed = {r["path"] for r in read(audit.CAT / "files.tsv.gz")}
        for p in HERE.glob("*.md"):
            for ref in re.findall(r"\]\(([^)]+)\)", p.read_text(encoding="utf-8")):
                if ref.startswith("https://"):
                    continue
                target = (p.parent / ref.split("#")[0]).resolve()
                path = target.relative_to(audit.CAT.parent).as_posix()
                self.assertTrue(target.is_file() or path in listed, path)
        for r in read(HERE / "early.tsv"):
            for field in ("setup", "code", "report"):
                self.assertIn(r[field], listed)


if __name__ == "__main__":
    unittest.main()
