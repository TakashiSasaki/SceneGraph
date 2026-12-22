"""No weights required. Check input isolation and recovery without changing the old trial."""
from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import brief as b
from brief import audit, inv, log, src


@unittest.skipUnless((src.ROOT/".local/data/scene016/560df95288a192ac.jpg").is_file(),
                     "restore panel-images first")
class PromptTests(unittest.TestCase):
    def test_only_instruction(self):
        frozen, jobs = b.design()
        self.assertEqual(b.registration(frozen), log.read(b.PIN))
        _, old = inv.design()
        for task, (meta,text,image) in jobs.items():
            m, before, raw = old[task]
            self.assertEqual(meta["cap"], 24)
            self.assertEqual((meta["original"],image),(m["payload"],raw))
            self.assertEqual(text,dict(before,prompt=before["prompt"]+frozen["append"]))
        self.assertEqual(len(jobs),48)

    def test_end_to_end(self):
        frozen, jobs=b.design()
        previous, base_jobs=inv.design()
        order=[]
        @contextmanager
        def fake(model, folder, threads):
            service = src.v.Server(model, folder)
            service.url = "http://127.0.0.1:0"
            order.append(model)
            def post(url, data, **kw):
                intro = frozen["append"].encode() in data
                old = model=="G" and not intro
                message = '{"nodes":[{"label":"'+"shelf "*80 if old else '{"nodes":[],"more":false}'
                entry=dict(message=dict(content=message),finish_reason="length" if old else "stop")
                body=dict(choices=[entry],usage={})
                return SimpleNamespace(ok=True,status_code=200,content=log.packed(body),json=lambda:body)
            service.client.post=post
            try:
                yield service
            finally:
                service.client.close()

        with TemporaryDirectory() as tmp, patch.object(inv,"server",fake), redirect_stdout(StringIO()):
            temp=Path(tmp).resolve()
            old, new=temp/"before",temp/"after"
            old.mkdir()
            new.mkdir()
            cfg=inv.config(previous,4)
            inv.infer(inv.prepare(old,cfg,base_jobs),base_jobs,4)
            source=inv.evaluate(old,cfg,base_jobs)
            opts=b.config(frozen,source)
            for _ in range(2):
                inv.infer(inv.prepare(new,opts,jobs),jobs,4)
            self.assertEqual(order,["G","Q","G","Q"])
            with patch.object(audit,"ORIGINAL",old):
                result=b.evaluate(new,opts,jobs,source)
            self.assertEqual(len(result["pools"]),168)
            self.assertEqual(len(result["totals"]),14)
            self.assertEqual(sum(bool(a["old_main"]) for a in result["attempts"]),24)
            self.assertEqual(sum(bool(a["main"]) for a in result["attempts"]),0)
            self.assertEqual(len(b.tables(result)["trials.tsv"].splitlines()),169)
            self.assertEqual(len(b.tables(result)["calls.tsv"].splitlines()),49)
            altered=dict(source,rows=dict(source["rows"]))
            altered["rows"]["D/p01"]={}
            with self.assertRaisesRegex(ValueError,"control drift"):
                b.paired(altered,source)


if __name__=="__main__":
    unittest.main()
