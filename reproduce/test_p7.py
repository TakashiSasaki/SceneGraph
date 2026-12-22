"""Exercise the archived P7 controls without model weights or an external server."""
from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import p7


class TestP7(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs,cls.ref = p7.design()

    def test_plan(self):
        self.assertEqual(p7.log.read(p7.PLAN),[row[0] for row in self.jobs.values()])
        self.assertEqual(len(self.jobs),64)
        self.assertEqual(len({(m["model"],m["payload"]) for m,*_ in self.jobs.values()}),64)
        self.assertEqual(len({m["payload"] for m,*_ in self.jobs.values()}),32)
        for m,spec,raw,scope in self.jobs.values():
            self.assertEqual(p7.log.digest(raw),m["image"])
            self.assertTrue(p7.TARGET in m["primary"])
            self.assertEqual(m["primary"]+m["extra"],[n["id"] for n in scope])
            if m["arm"]=="layout":
                self.assertFalse(m["parent_shown"])
            self.assertEqual(spec["model"],m["model"])

    def test_decoding(self):
        scope=self.jobs["G/inner-first/global"][3]
        def measure(edges):
            data=dict(nodes=[dict(id=x["id"],kind="item",label=x["label"]) for x in scope],
                      edges=[dict(subject_id=a,predicate=p,object_id=b) for a,p,b in edges])
            reply=dict(data=data,**p7.st.base.decode("G",data,scope))
            return p7.interpret("G",reply,scope,self.ref)
        a,b,c=p7.TARGET,p7.PARENT,p7.OUTER
        self.assertTrue(measure([(a,"inside",b)])["unique"])
        bad=measure([(a,"inside",b),(a,"on",c)])
        self.assertTrue(bad["typed"])
        self.assertFalse(bad["unique"])
        reverse=measure([(b,"inside",a)])
        self.assertTrue(reverse["reverse"])
        self.assertFalse(reverse["exact"])
        self.assertTrue(measure([(a,"inside",c)])["outer"])
        self.assertFalse(measure([(a,"inside",c)])["typed"])

    def test_replay_original_and_resume(self):
        # Only the Gemma controls can be looked up in this two-response archive.
        jobs={k:v for k,v in self.jobs.items() if k.startswith("G/registered-same/")}
        with TemporaryDirectory() as d:
            folder=Path(d).resolve()
            cfg=p7.config(self.jobs,4)
            expected={m["payload"]:m["view"] for m,*_ in jobs.values()}
            @contextmanager
            def archived(model,base,threads):
                self.assertEqual(model,"G")
                srv=p7.st.v.Server(model,base)
                srv.url="http://127.0.0.1:0"
                def post(url,data,**kwargs):
                    view=expected.pop(p7.log.digest(data))
                    raw=(p7.case.DIR/(view+"-response.bin")).read_bytes()
                    return SimpleNamespace(ok=True,status_code=200,content=raw,json=lambda:json.loads(raw))
                srv.client.post=post
                try:
                    yield srv
                finally:
                    srv.client.close()
            with patch.object(p7,"server",archived):
                journal=p7.prepare(folder,jobs,cfg)
                p7.infer(journal,jobs,4)
                self.assertFalse(expected)
            with patch.object(p7,"server",side_effect=AssertionError("extra load")):
                p7.infer(p7.prepare(folder,jobs,cfg),jobs,4)
            data=p7.evaluate(folder,jobs,self.ref,cfg)
            actual=[r["outcome"] for r in data["rows"]]
            self.assertEqual(actual,["invalid","ok"])
            self.assertFalse(data["rows"][1]["result"]["exact"])
            # Check that changing a response cannot silently yield a score.
            next((folder/"raw").glob("*/*/response.bin")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                p7.evaluate(folder,jobs,self.ref,cfg)


if __name__=="__main__":
    unittest.main()
