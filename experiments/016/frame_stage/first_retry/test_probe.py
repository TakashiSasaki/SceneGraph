from contextlib import contextmanager,nullcontext,redirect_stdout
from pathlib import Path
import io
import tempfile
import unittest
from unittest.mock import patch

import probe as p
import replay as r


class MockServer(p.stage_v2.InventoryServer):
    calls = 0
    def __init__(self,model,root):
        self.m = model

    @contextmanager
    def running(self):
        yield self

    def call(self,path,spec,data,stage):
        MockServer.calls += 1
        body = {"nodes":[],"more":False}
        content = p.s.packed(body).decode()
        usage = dict(completion_tokens=7)
        wire = p.s.packed(dict(choices=[dict(finish_reason="stop",message=dict(content=content))],usage=usage))
        (path/"response.bin").write_bytes(wire)
        return dict(data=body,usage=usage,finish_reason="stop",text=content,
                    payload_sha256=p.digest(r.payload(spec,data)),response_sha256=p.digest(wire))


class TestProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with p.a.recipe():
            cls.args = p.config()

    def test_baseline(self):
        cfg,_,blobs,size = self.args
        rows = r.originals(cfg,blobs,size)
        self.assertEqual([x["state"] for x in rows],["truncated"]*3+["ok"]*3)
        self.assertTrue(all(x["tokens"]==4096 and x["longest"]>13000 for x in rows[:3]))

    def test_interventions(self):
        cfg,tasks,_,_ = self.args
        original = {x["unit"]:x["spec"] for x in cfg["baseline"]}
        for t in tasks:
            base,spec = original[t["unit"]],t["spec"]
            key = t["condition"]
            self.assertEqual(spec["prompt"]!=base["prompt"],key in ("brief","both"))
            self.assertEqual(spec["settings"]["repeat_penalty"],1.1 if key in ("penalty","both") else 1.0)
            self.assertEqual(dict(spec,prompt=base["prompt"],settings=dict(spec["settings"],repeat_penalty=1.)),base)

    def test_synthetic_journal(self):
        cfg,tasks,blobs,size = self.args
        args = self.args
        with tempfile.TemporaryDirectory() as d,redirect_stdout(io.StringIO()):
            root = Path(d)
            out = root/"test"
            # Copy the frozen plan into the temporary report tree.
            (root/"PLAN.md").write_bytes((p.HERE/"PLAN.md").read_bytes())
            MockServer.calls = 0
            with patch.object(p,"RUN",out),patch.multiple(r,RUN=out,HERE=root), \
                    patch.object(p,"config",return_value=args),patch.object(p.s,"ROOT",root), \
                    patch.object(p.s.base,"monitor",return_value=nullcontext()), \
                    patch.object(p.a,"runtime",return_value=None), \
                    patch.object(p.stage_v2,"InventoryServer",MockServer):
                assets = p.read(p.ORIGINAL/"manifest.json")["config"]
                p.a.runtime.return_value = assets
                with p.a.recipe():
                    p.run(*args)
                    p.run(*args)
                self.assertEqual(MockServer.calls,18)
                r.verify(True)
                r.verify(False)
                next((out/"raw").glob("*/*/response.bin")).write_bytes(b"corrupt")
                with self.assertRaises(ValueError):
                    r.verify(False)


if __name__=="__main__":
    unittest.main()
