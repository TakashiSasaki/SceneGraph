"""End-to-end checks with frozen 24-photo controls and simulated extra inventory. No model servers."""
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import inventory_links as trial
from inventory_links import inv, log, src, linked, locate, pools


class Diagnostics(unittest.TestCase):
    def test_failures(self):
        row = dict(outcome="ok", target=["x", "inside", "b"], hit=False, answered=True,
                   subject="x", link=["x", "on", "b"])
        self.assertEqual(trial.breakdown(row), "predicate")
        self.assertEqual(trial.breakdown(dict(row, link=["x", "on", "c"])), "partner")
        self.assertEqual(trial.breakdown(dict(row, subject="d")), "subject")
        self.assertEqual(trial.breakdown(dict(row, answered=False)), "withheld")
        self.assertEqual(trial.breakdown(dict(row, outcome="invalid", answered=False)), "invalid")
        self.assertEqual(trial.breakdown(dict(row, outcome="no_candidate", answered=False)), "no_candidate")


@unittest.skipUnless((linked.ORIGINAL / "comparison.json").is_file() and
                     (src.ROOT / ".local/data/scene016/560df95288a192ac.jpg").is_file() and
                     all(p.is_file() for p in src.SOURCES), "restore cpu-locate-first and panel-images")
class Links(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = src.inputs()
        cls.previous, cls.earlier = linked.original(cls.panel)
        fake = []
        for m in log.read(inv.PLAN)["calls"]:
            nodes = []
            if m["model"] == "Q" and m["photo"] == "p07":
                nodes = [dict(id="n1", label="vase", color="white", text="", kind="item", bbox=[.1, .2, .3, .7])]
            fake.append(dict(task=m["task"], nodes=nodes, outcome="ok"))
        cls.report = pools.compare(pools.prepare(cls.panel, fake))

    def test_unreferenced(self):
        original = trial.requests(self.panel, self.report["pools"], self.earlier, False)
        frozen, keep, new = original
        self.assertEqual(len(frozen["cells"]), 624)
        self.assertEqual(len(keep), 38)
        self.assertGreater(len(new), 0)
        self.assertEqual({k.split("/")[0] for k in new}, {"G", "Q"})
        all_new, empty, fresh = trial.requests(self.panel, self.report["pools"], self.earlier, True)
        self.assertFalse(empty)
        self.assertEqual(set(fresh), set(keep) | set(new))
        self.assertEqual(all_new["cells"], frozen["cells"])
        for item in self.report["pools"].values():
            self.assertNotIn("target", item)
        changed = deepcopy(self.report["pools"])
        changed["D/p01"]["case"]["shown"].clear()
        with self.assertRaisesRegex(ValueError, "candidates"):
            trial.requests(self.panel, changed, self.earlier, False)
        with self.assertRaisesRegex(ValueError, "threads"):
            trial.config(self.previous, self.report, Path("test"), frozen, keep, new, 3, False)

    def test_replay(self):
        frozen, keep, new = trial.requests(self.panel, self.report["pools"], self.earlier, False)
        cfg = trial.config(self.previous, self.report, Path("test"), frozen, keep, new, 4, False)
        loaded = []
        sent = []

        @contextmanager
        def fake(model, folder, threads):
            loaded.append(model)
            service = src.v.Server(model, folder)
            service.url = "http://127.0.0.1:0"

            def post(url, data, **_):
                sent.append((model, log.digest(data)))
                answer = dict(b_subject_id="none", c_predicate="none", d_object_id="none")
                entry = dict(message=dict(content=log.packed(answer).decode()), finish_reason="stop")
                body = dict(choices=[entry], usage={})
                return SimpleNamespace(ok=True, status_code=200, content=log.packed(body), json=lambda: body)
            service.client.post = post
            try:
                yield service
            finally:
                service.client.close()

        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), patch.object(locate, "server", fake):
            folder = Path(tmp).resolve()
            for _ in range(2):
                journal = locate.prepare(folder, cfg, new)
                locate.infer(journal, frozen, new, 4)
            self.assertEqual(loaded, ["G", "Q"])
            self.assertEqual(sent, [(m["model"], m["payload"]) for m, _, _ in new.values()])
            result = trial.evaluate(folder, cfg, frozen, new, self.previous, self.report)
            self.assertEqual(len(trial.table(result).splitlines()), 937)
            self.assertEqual(len(result["totals"]), 78)
            self.assertEqual(result["totals"]["real/Q/D"]["hit"], 5)
            self.assertEqual(result["totals"]["real/G/D"]["hit"], 3)
            self.assertEqual(result["totals"]["real/geometry/D"]["hit"], 4)
            self.assertEqual(result["totals"]["real/G/Q24"]["withheld"], 1)
            self.assertEqual(result["totals"]["real/G/Q24"]["no_candidate"], 15)
            path = next(folder.glob("raw/*/*/response.bin"))
            path.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "changed record"):
                trial.evaluate(folder, cfg, frozen, new, self.previous, self.report)


if __name__ == "__main__":
    unittest.main()
