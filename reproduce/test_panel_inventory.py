"""No weights required. Exercise raw replay, failed proposals and merge decisions."""
from contextlib import contextmanager, redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import panel_inventory as trial
from panel_inventory import log, src, pools


def obj(key, label="box", box=None):
    return dict(id=key, label=label, color="", text="", kind="container", bbox=box or [0., 0., .8, .8])


def good(*nodes):
    return dict(nodes=list(nodes), outcome="ok")


class Merge(unittest.TestCase):
    def test_across_sources_not_within(self):
        d = good(obj("n1"), obj("n2"))
        q = good(obj("n1", "crate"), obj("n2", "book"), obj("n3", "box", [0., 0., .4, .4]))
        res = pools.combine([("D", d), ("Q", q)])
        self.assertEqual([r["id"] for r in res["nodes"]], ["n1", "n2", "zQn2", "zQn3"])
        self.assertEqual(res["trace"][2]["iou"], 1.)
        self.assertFalse(res["trace"][2]["kept"])
        self.assertEqual(q["nodes"][2]["id"], "n3")

    def test_unknowns(self):
        self.assertTrue(pools.same_type(obj("a", "red widget"), obj("b", "RED WIDGET")))
        self.assertFalse(pools.same_type(obj("a", "widget"), obj("b", "gadget")))

    def test_fallback(self):
        failed = dict(nodes=[], outcome="truncated")
        bad = pools.combine([("Q", failed)])
        self.assertEqual(bad["outcome"], "upstream_failed")
        keep = pools.combine([("Q", failed), ("G", good(obj("n1")))])
        self.assertEqual((keep["outcome"], keep["failed"]), ("ok", ["Q"]))
        self.assertEqual(keep["nodes"][0]["id"], "zGn1")
        with self.assertRaises(ValueError):
            pools.combine([("Q", dict(failed, nodes=[obj("n1")]))])

    def test_coordinates_and_limits(self):
        data = dict(nodes=[dict(obj("a"), bbox=[100, 200, 400, 900])], more=False)
        m = dict(size=[100, 100], cap=1)
        for model, expected in [("G", [.2, .1, .9, .4]), ("Q", [.1, .2, .4, .9])]:
            result = trial.decode(dict(data=data), dict(m, model=model))
            self.assertEqual(result["nodes"][0]["bbox"], expected)
            self.assertTrue(result["hit_limit"])
        bad = trial.decode(dict(data=dict(data, more="false")), dict(m, model="Q"))
        self.assertEqual(bad["_outcome"], "invalid")

    def test_changed_reply(self):
        m = dict(model="G", payload="p", size=[10, 10], cap=12)
        data = dict(nodes=[], more=False)
        choice = dict(message=dict(content=log.packed(data).decode()), finish_reason="stop")
        wire = log.packed(dict(choices=[choice], usage={}))
        r = trial.decode(dict(text=choice["message"]["content"], data=data, finish_reason="stop",
                              server="G-x", payload_sha256="p", http_status=200, usage={},
                              response_sha256=log.digest(wire)), m)
        out = dict(outcome="ok", result=r)
        trial.check_response(wire, out, m)
        r["nodes"] = [obj("n1")]
        with self.assertRaisesRegex(ValueError, "normalization"):
            trial.check_response(wire, out, m)


@unittest.skipUnless((src.ROOT / ".local/data/scene016/560df95288a192ac.jpg").is_file(),
                     "restore panel-images for the end-to-end test")
class Inventory(unittest.TestCase):
    def test_full_cycle(self):
        frozen, work = trial.design()
        trial.compare_plan(frozen, work)
        calls = {m["payload"]: m for m, _, _ in work.values()}
        self.assertEqual(len(calls), 96)
        self.assertEqual([r["cap"] for r in frozen["calls"][:4]], [12, 24, 24, 12])
        self.assertEqual([r["cap"] for r in frozen["calls"][48:52]], [24, 12, 12, 24])
        cfg = trial.config(frozen, 4)
        loaded = []

        @contextmanager
        def fake(model, folder, threads):
            loaded.append(model)
            service = src.v.Server(model, folder)
            service.url = "http://127.0.0.1:0"

            def post(url, data, **_):
                m = calls.pop(log.digest(data))
                self.assertEqual(model, m["model"])
                value = dict(nodes=[dict(obj("n1"), bbox=[100, 100, 700, 700])], more=False)
                if m["photo"] == "p02":
                    value["nodes"][0]["label"] = ""
                item = dict(message=dict(content=log.packed(value).decode()),
                            finish_reason="length" if m["photo"] == "p01" else "stop")
                body = dict(choices=[item], usage={})
                return SimpleNamespace(ok=True, status_code=200, content=log.packed(body), json=lambda: body)
            service.client.post = post
            try:
                yield service
            finally:
                service.client.close()

        with TemporaryDirectory() as temp:
            folder = Path(temp).resolve()
            with redirect_stdout(io.StringIO()), patch.object(trial, "server", fake):
                for _ in range(2):
                    journal = trial.prepare(folder, cfg, work)
                    trial.infer(journal, work, 4)
            self.assertEqual(loaded, ["G", "Q"])
            self.assertFalse(calls)
            report = trial.evaluate(folder, cfg, work)
            self.assertEqual(len(report["rows"]), 312)
            self.assertEqual(len(pools.table(report).splitlines()), 27)
            self.assertEqual(report["pools"]["QG24/p01"]["outcome"], "upstream_failed")
            self.assertEqual(report["pools"]["DQG12/p02"]["failed"], ["Q", "G"])
            for split, n in [("real", 6), ("synthetic", 2)]:
                self.assertEqual(report["totals"][split + "/D"]["offered"], n)
            path = next(folder.glob("raw/*/*/response.bin"))
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed record"):
                trial.verify(folder, cfg, work)


if __name__ == "__main__":
    unittest.main()
