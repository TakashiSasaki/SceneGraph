"""Tiny, synthetic journals only. Never write model answers to an experiment directory."""
import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

import one_archive as a

sys.path.insert(0, str(a.frame_jobs.EXP / "frame_one"))
import run_one as native
from sg_log import utc


class OneArchive(unittest.TestCase):
    def test_drained_pair(self):
        q = a.pc.script_jobs()
        cmds, events = [], []
        for i, n in enumerate((678, 681)):
            job = q[n]
            cmd = job["command"].split()
            key = job["dispatch_sha256"]
            item = dict(pid=123, key=key, job=cmd, log=f"{i:03d}-{key[:10]}.log")
            cmds.append(cmd)
            events.extend([dict(item, event="start", utc=f"2026-12-31T0{i}:00:00+00:00"),
                           dict(item, event="done", utc=f"2026-12-31T0{i}:20:00+00:00", exit=0)])
        raw = b"".join(map(a.packed, events))
        with self.assertRaises(ValueError):
            a.dispatch(q, 678, raw)
        raw += a.packed(dict(pid=123, event="drained", key=a.sha(a.pack(cmds)), n=2,
                             utc="2026-12-31T02:00:00+00:00"))
        for n in (678, 681):
            self.assertEqual(a.dispatch(q, n, raw)["seconds"], 1200)
        for bad in (raw.replace(b'"exit": 0', b'"exit": 1'), raw.replace(b'"n": 2', b'"n": 3')):
            with self.assertRaises(ValueError):
                a.dispatch(q, 681, bad)

    def sample(self, root, n, outcome):
        row = a.index()[n]
        model = row["model"]
        clip = row["clip"]
        folder = root / Path(row["direct_run"]).name
        inputs = [{"frame_id": f"{clip}:{i:08d}", "clip_id": clip, "offset_ms": 0, "t_ms": i * 25,
                   "path": None, "sha256": a.sha(bytes([i]))} for i in (1, 0)]
        weights = json.loads(gzip.decompress((a.pc.DEST / "manifest.json.gz").read_bytes()))["config"]["assets"]
        cfg = native.config("ego", clip, "shuffle", model, inputs, weights)
        row.update(frames="2", ordered_ids=a.frame_jobs.digest([r["id"] for r in cfg["sources"]]),
                   ordered_png=a.frame_jobs.digest([r["sha256"] for r in cfg["sources"]]))
        j = native.configure(folder, cfg)
        j.append("checks", stage=model, event="start")
        j.append("gpu", stage=model, values="0, 0, 0")
        server = model + "-0123456789ab"
        s = folder / "servers" / server
        options = ["-ngl", "99", "--reasoning", "off", "-c", "8192", "-np", "1"]
        native.write(s / "start.json", dict(cmd=["test"] * 5 + options, utc=utc()))
        native.write(s / "props.json", dict(total_slots=1, default_generation_settings={"n_ctx": 8192}))
        native.write(s / "ready.json", dict(seconds=1.2, utc=utc()))
        native.write(s / "server.log", b"test only\n")

        def respond(path):
            usage = dict(completion_tokens=3, prompt_tokens=4)
            obj = dict(usage=usage, choices=[dict(message=dict(content="{}"), finish_reason="stop")],
                       timings=dict(predicted_n=3, predicted_ms=30))
            raw = a.pack(obj)
            native.write(path / "response.bin", raw)
            return dict(response_sha256=a.sha(raw), server=server, _outcome=outcome, usage=usage,
                        finish_reason="stop", nodes=[dict(id="n1")], edges=[])

        for r in cfg["sources"]:
            spec = dict(native.base.graph_request(model, b""), image_sha256=r["sha256"])
            j.execute("R1-" + model + "/" + r["id"], spec, respond, cacheable=False)
        native.write(s / "stop.json", dict(exit=0, utc=utc()))
        j.append("checks", stage=model, event="end")
        native.export(j, cfg)
        path = root / "test.zip"
        a.make(folder, row, path)
        return path, row

    def test_qwen_and_gemma(self):
        for n, outcome in ((678, "ok"), (681, "invalid")):
            with self.subTest(number=n), tempfile.TemporaryDirectory() as tmp:
                path, row = self.sample(Path(tmp).resolve(), n, outcome)
                report, graphs, times = a.inspect(path, row)
                self.assertEqual(report["outcomes"], {outcome: 2})
                self.assertEqual(len(times.splitlines()), 3)
                self.assertEqual([bool(json.loads(v)["nodes"]) for v in graphs.splitlines()],
                                 [outcome == "ok"] * 2)
                with self.assertRaisesRegex(ValueError, "wrong images"):
                    a.inspect(path, dict(row, ordered_png="0" * 64))

    def test_changed_graph_and_reused_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, row = self.sample(Path(tmp).resolve(), 678, "ok")
            for target, old, new in (("tasks.jsonl", b'"finished"', b'"reused"'),
                                     ("predictions.jsonl", b'"n1"', b'"n2"'),
                                     ("raw", b'"prompt_tokens":4', b'"prompt_tokens":8')):
                out = io.BytesIO()
                with zipfile.ZipFile(path) as src, zipfile.ZipFile(out, "w") as dst:
                    for name in src.namelist():
                        value = src.read(name)
                        if name == target or target == "raw" and name.endswith("response.bin"):
                            self.assertIn(old, value)
                            value = value.replace(old, new)
                        dst.writestr(name, value)
                with self.assertRaises(ValueError):
                    a.inspect(out, row)


if __name__ == "__main__":
    unittest.main()
