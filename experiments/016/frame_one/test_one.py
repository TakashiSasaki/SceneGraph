"""Use mock server only in temporary stores. Never write production inference."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

cuda = os.environ.get("CUDA_VISIBLE_DEVICES")
import run_one as o
import split as s


class Dry:
    m = "Q"

    def __init__(self, limit=100):
        self.calls = []
        self.limit = limit

    def call(self, folder, spec, raw, stage):
        if len(self.calls) >= self.limit:
            raise KeyboardInterrupt
        self.calls.append(spec["image_sha256"])
        assert stage == "graph"
        return {"data":{"nodes": [], "edges": []}}


class TestOne(unittest.TestCase):
    dataset = "tum"
    clip = "freiburg1_desk"

    def test_environment(self):
        self.assertEqual(cuda, os.environ.get("CUDA_VISIBLE_DEVICES"))

    def test_schedule(self):
        self.assertEqual(len(s.groups()),14)
        for (dataset, clip), rows in s.groups().items():
            a,b,c,d = [[r["frame_id"] for r in s.choose(dataset,clip,k)] for k in s.PARTS]
            self.assertEqual(set(a),set(d))
            self.assertEqual(len(a+b+c),len(rows))
            self.assertEqual(len(set(a+b+c)),len(rows))
            self.assertNotEqual(a,d)
            self.assertEqual([r["frame_id"] for r in s.schedule(rows,"K4")],d)

    def test_exclude_recognized(self):
        with self.assertRaises(ValueError):
            o.records("ego",s.BOX,"rest")
        with self.assertRaises(ValueError):
            o.records(self.dataset,self.clip,"k2")
        self.assertEqual(s.location("ego",s.BOX,"equal","G","one-global").name,"box-gap-v1")
        self.assertEqual(s.location("ego",s.BOX,"rest","Q","one-global").name,"box-gap-v1")

    def test_shuffle(self):
        rows = o.records(self.dataset,self.clip,"shuffle")[:4]
        cfg = o.config(self.dataset,self.clip,"shuffle","Q",rows,{"mock":True})
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            j = o.configure(path,cfg)
            server = Dry()
            o.execute(j,cfg,rows,server)
            self.assertEqual(server.calls,[r["sha256"] for r in rows])
            o.export(j,cfg)
            outputs = list(o.base.stream_rows(path/"predictions.jsonl"))
            self.assertEqual([r["t_ms"] for r in outputs],sorted(r["t_ms"] for r in rows))
            self.assertTrue(all(r["outcome"] == "ok" for r in outputs))

    def test_partial(self):
        rows = o.records(self.dataset,self.clip,"rest")[:3]
        self.assertTrue(all(r["path"] is None for r in rows))
        cfg = o.config(self.dataset,self.clip,"rest","Q",rows,{"mock":True})
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            j = o.configure(path,cfg)
            with self.assertRaises(KeyboardInterrupt):
                o.execute(j,cfg,rows,Dry(1))
            j = o.configure(path,cfg)
            pending = [r for r in rows if j.tasks["R1-Q/"+s.metadata(r)["id"]]["state"]!="finished"]
            self.assertEqual(len(pending),2)
            srv = Dry()
            o.execute(j,cfg,pending,srv)
            self.assertTrue(all(t["state"]=="finished" for t in j.tasks.values()))
            self.assertEqual(srv.calls,[r["sha256"] for r in rows[1:]])
            self.assertEqual(sum(len(x) for x in j.tries.values()),4)
            with self.assertRaises(ValueError):
                o.configure(path,dict(cfg,assets={"changed":True}))

    def test_reject_wrong_image(self):
        with self.assertRaises(ValueError):
            o.call(None,"R1-Q",Dry(),dict(sha256="bad"),b"test")

    def test_different_order(self):
        rows = o.records(self.dataset,self.clip,"shuffle")[:2]
        cfg = o.config(self.dataset,self.clip,"shuffle","Q",rows,{"mock":True})
        def bad(*args):
            yield s.metadata(rows[1]),b"unrelated"
        with self.assertRaises(ValueError):
            o.execute(None,cfg,rows,Dry(),bad)


if __name__ == "__main__":
    unittest.main()
