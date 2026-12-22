"""Verify requests, replays and condition assignment without downloading weights."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import penalty as t
from penalty import inv, brief, log, src, audit


@unittest.skipUnless((src.ROOT/".local/data/scene016/560df95288a192ac.jpg").is_file(),
                     "restore panel-images first")
class PenaltyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen, cls.jobs = t.design()
        cls.prior, cls.original = inv.design()
        cls.brief, cls.short = brief.design()

    def test_only_penalty(self):
        self.assertEqual(t.registration(self.frozen), log.read(t.PIN))
        for meta, spec, raw in self.jobs.values():
            source = self.short if meta["arm"] == "both" else self.original
            other, old, photo = source[meta["anchor"]]
            self.assertEqual(raw, photo)
            self.assertEqual(meta["prior_payload"], other["payload"])
            self.assertEqual(spec, dict(old, settings=dict(old["settings"], repeat_penalty=1.1)))

    def test_counterbalance(self):
        for model in inv.MODELS:
            rows = [m for m, _, _ in self.jobs.values() if m["model"] == model]
            self.assertEqual(len(rows), 48)
            self.assertEqual([m["arm"] for m in rows[::2]], ["penalty", "both"]*12)
            self.assertEqual([m["arm"] for m in rows[1::2]], ["both", "penalty"]*12)
            self.assertEqual([m["photo"] for m in rows[::2]], [m["photo"] for m in rows[1::2]])

    def test_reject_pair_drift(self):
        groups = {arm: {} for arm in t.ARMS}
        for task, (m, _, _) in self.jobs.items():
            ref = "original" if m["arm"] == "penalty" else "brief"
            groups[ref][m["anchor"]] = dict(payload=m["prior_payload"], attempt="old"+task)
            groups[m["arm"]][m["anchor"]] = dict(payload=m["payload"], task=task, attempt=task)
        t.match(self.jobs, groups)
        groups["penalty"]["G/24/p01"]["attempt"] = groups["both"]["G/24/p01"]["attempt"]
        with self.assertRaisesRegex(ValueError, "reused attempt"):
            t.match(self.jobs, groups)
        groups["brief"]["G/24/p01"]["payload"] = "wrong"
        with self.assertRaisesRegex(ValueError, "paired inputs"):
            t.match(self.jobs, groups)

    def test_end_to_end(self):
        sequence = []
        @contextmanager
        def fake(model, folder, threads):
            service = src.v.Server(model, folder)
            service.url = "http://127.0.0.1:0"
            sequence.append(model)
            def post(url, data, **kw):
                brief_text = self.brief["append"].encode() in data
                changed = json.loads(data)["repeat_penalty"] == 1.1
                cut = model == "G" and not changed or model == "Q" and changed and brief_text
                text = '{"nodes":[{"label":"' + "shelf "*80 if cut else '{"nodes":[],"more":false}'
                entry = dict(message=dict(content=text), finish_reason="length" if cut else "stop")
                body = dict(choices=[entry], usage={})
                return SimpleNamespace(ok=True, status_code=200, content=log.packed(body), json=lambda: body)
            service.client.post = post
            try:
                yield service
            finally:
                service.client.close()

        with TemporaryDirectory() as tmp, patch.object(inv, "server", fake), redirect_stdout(StringIO()):
            old, short, penalty = [Path(tmp).resolve()/n for n in ("original", "brief", "penalty")]
            for p in (old, short, penalty):
                p.mkdir()
            cfg = inv.config(self.prior, 4)
            inv.infer(inv.prepare(old, cfg, self.original), self.original, 4)
            before = inv.evaluate(old, cfg, self.original)
            cfg_b = brief.config(self.brief, before)
            inv.infer(inv.prepare(short, cfg_b, self.short), self.short, 4)
            cfg_p = t.config(self.frozen)
            for _ in range(2):
                inv.infer(inv.prepare(penalty, cfg_p, self.jobs), self.jobs, 4)
            self.assertEqual(sequence, ["G", "Q"]*3)
            with patch.object(audit, "ORIGINAL", old):
                shorter = brief.evaluate(short, cfg_b, self.short, before)
                result = t.evaluate(penalty, cfg_p, self.jobs, before, shorter)
            self.assertEqual([sum(bool(r["main"]) for r in result["attempts"] if r["variant"] == arm)
                              for arm in t.ARMS], [24, 24, 0, 24])
            self.assertEqual({k: len(v.splitlines())-1 for k, v in t.tables(result).items()},
                             {"calls.tsv": 192, "trials.tsv": 672, "totals.tsv": 56})
            self.assertEqual(sum(r["ok"] for r in result["totals"] if r["source"] == "D"), 96)


if __name__ == "__main__":
    unittest.main()
