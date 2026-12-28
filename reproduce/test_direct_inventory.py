"""Boundaries in matched direct output, partial live logs, and repeated requests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import direct_inventory as di
import tum_direct as tum


def prefix(n=8):
    return '{"edges": [' + ", ".join(json.dumps({"subject_id":"n"+str(i), "predicate":"on",
                                               "object_id":"n"+str(i)}) for i in range(1,n+1))


def item(k, uid="a", rid="run", attempt=None, source=None):
    return dict(run=rid, unit=uid, source=source or uid, task=k+"/"+uid, group="set", status="nodes",
                condition=k, attempt=attempt or uid+"-"+k)


class Direct(unittest.TestCase):
    def test_signal_only_after_eight_complete_edges(self):
        text = prefix()
        self.assertEqual(di.sequential_self(text),len(text))
        self.assertEqual(di.sequential_self(text+'], "nodes": []}'),len(text))
        for i in range(len(text)):
            self.assertIsNone(di.sequential_self(text[:i]))

    def test_unrelated_sequences(self):
        start = prefix()
        for text in (prefix(7), start.replace('"n3"','"n4"'), start.replace('"on"','"in"',1),
                     start.replace('[{','[{"subject_id":"n1",',1), 'example '+start,
                     start.replace('"edges"', '"nodes":[],"edges"'),start.replace(',', ' ',1)):
            self.assertIsNone(di.sequential_self(text))

    def test_first_hit_is_a_character_offset(self):
        text = "\n\t "+prefix(10)
        self.assertEqual(di.sequential_self(text),3+len(prefix()))

    def test_same_image_different_runs_is_not_a_shared_body(self):
        items = [dict(item("R1-Q",rid=k),payload="req",body="identical",outcome="ok",call_us=1200) for k in ("x","y")]
        row = di.counts(items,"R1-Q","repeated")
        self.assertEqual((row["calls"],row["files"],row["shared"]),(2,1,0))

    def test_group_rejects_duplicate_or_mixed_attempt(self):
        examples = [item(k) for k in di.CONDITIONS]
        self.assertEqual(len(di.pack_frames(examples,di.CONDITIONS)),1)
        for rows in (examples[:-1],examples+[examples[0]],examples[:-1]+[dict(examples[-1],source="other")],
                     examples[:-1]+[dict(examples[-1],attempt=examples[0]["attempt"])]):
            with self.assertRaises(ValueError):
                di.pack_frames(rows,di.CONDITIONS)

    def test_alarms_do_not_claim_all_flagged_text_is_unusable(self):
        a = dict(status="nodes",outcome="ok",standard_at="-",eight_at=6,either_at=6,chars=36,call_us=10)
        b = dict(a,status="truncated",outcome="truncated",standard_at=9)
        standard,eight,either = di.alarms([a,b],"R1-Q","test")
        self.assertEqual((standard["detected"],standard["graph_flagged"]),(1,0))
        self.assertEqual((eight["detected"],eight["graph_flagged"]),(1,1))
        self.assertEqual((either["detected"],either["valid_flagged"]),(1,1))

    def test_known_counterexample_is_traceable(self):
        txt = di.get_body(di.HERE,"69c6c73e88f54082b4338670cdc95d9a")
        self.assertEqual(di.sequential_self(txt),717)
        self.assertEqual(len(json.loads(txt)["nodes"]),10)
        with self.assertRaises(ValueError):
            di.get_body(di.HERE,"../invalid")


class ClosedClips(unittest.TestCase):
    def test_no_inflight_or_duplicate_ids(self):
        sources = [dict(id="x",clip_id="a"),dict(id="y",clip_id="b")]
        pair = [dict(item(k,uid="x",rid=tum.RUN),kind="reply",state="finished") for k in tum.conditions("Q")]
        tum.check_complete("Q",["a"],pair,sources)
        for bad in (pair[:1], [pair[0],dict(pair[1],state="running")], [pair[0],pair[0]],
                    [pair[0],dict(pair[1],attempt=pair[0]["attempt"])], [pair[0],dict(pair[1],run="pilot")]):
            with self.assertRaises(ValueError):
                tum.check_complete("Q",["a"],bad,sources)
        with self.assertRaises(ValueError):
            tum.check_complete("G",["a"],pair,sources)

    def test_live_journal_tail_not_a_finished_task(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)/"tasks.jsonl"
            path.write_bytes(b'{"state":"running"}\n{"state":"finished"}')
            self.assertEqual(list(di.audit.rows(path)),[{"state":"running"}])

    def test_do_not_count_incomplete_coverage(self):
        self.assertEqual(tum.indices(1),(tum.FIRST,))
        self.assertEqual(sum(tum.CLIPS[k] for k in tum.indices(6)),1185)
        for n in (0,7):
            with self.assertRaises(ValueError):
                tum.indices(n)


class ClockSteps(unittest.TestCase):
    def test_backward_interval_requires_exact_task_and_verified_clock_change(self):
        start = "2026-12-28T20:10:34.499423+00:00"
        end = "2026-12-28T20:10:33.699118+00:00"
        record = dict(task="R0-Q/example", before="2026-12-28T20:10:36.2611337Z",
                      after="2026-12-28T20:10:33.1058333Z", delta_ms="-3155")
        steps = {("sample",):record}
        tum.verify_interval(steps,record["task"],"sample",start,end,2.3285094)
        for bad in [{}, {("other",):record}, {("sample",):dict(record,task="R0-Q/other")},
                    {("sample",):dict(record,delta_ms="-2300")},
                    {("sample",):dict(record,after="2026-12-28T20:10:33.999987Z")}]:
            with self.assertRaises(ValueError):
                tum.verify_interval(bad,record["task"],"sample",start,end,2.3285094)
        for seconds in [0, 2.54, -2.32, float("nan")]:
            with self.assertRaises(ValueError):
                tum.verify_interval(steps,record["task"],"sample",start,end,seconds)

    def test_forward_interval_cannot_mask_a_missing_step(self):
        start = "2026-12-28T11:03:52.490883+00:00"
        end = "2026-12-28T11:04:45.543052+00:00"
        tum.verify_interval({},"task","key",start,end,53.02)
        with self.assertRaises(ValueError):
            tum.verify_interval({},"task","key",start,end,56.1749)


if __name__=="__main__":
    unittest.main()
