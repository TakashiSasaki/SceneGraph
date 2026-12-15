"""CPU-only fixtures for the stage_v2 post-propose capacity gate."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import pre_d as p
from measure import GIB,digest,packed

HERE = Path(__file__).resolve().parent


class BeforeD(unittest.TestCase):
    prices = {4:dict(mean=32000,high=32768),9:dict(mean=48000,high=49152)}

    def test_bucket(self):
        self.assertEqual(p.quote(5,self.prices),(48000,49152,9))
        self.assertEqual(p.quote(11,self.prices),(56192,57344,9))

    def test_reserve(self):
        bill = p.Counter(remaining=1,jpeg_rounded=4096,npz_high=32768)
        fee = (p.EXTRA+4096+32768)*2
        self.assertEqual(p.budget(bill,GIB+fee,GIB,2)["status"],"within_scenario")
        self.assertEqual(p.budget(bill,GIB+fee-1,GIB,2)["status"],"insufficient")

    def test_manifests(self):
        self.assertEqual(sum(len(p.config(n)["sources"]) for n in p.R5),4200)

    def test_post_proposal_run(self):
        name = p.R5[0]
        cfg = p.config(name)
        cfg["sources"] = cfg["sources"][:1]
        s = cfg["sources"][0]
        uid = s["id"]
        with Image.open(p.ROOT/s["path"]) as im:
            w,h = im.size
            output = io.BytesIO()
            im.convert("RGB").crop((40,50,144,142)).save(output,format="JPEG",quality=95,subsampling=0)
        size = output.tell()
        fid = "r5-words/"+uid
        fixture = dict(names=["box","table"],rects=[[0,0,w,h],[40,50,144,142]])
        response = packed(dict(result=fixture,request_sha256="r",outcome="ok"))
        with tempfile.TemporaryDirectory(dir=HERE) as td,patch.object(p,"RUNS",Path(td).resolve()):
            run = p.RUNS/name
            dest = run/"raw"/"fixture"/"output.json"
            dest.parent.mkdir(parents=True)
            dest.write_bytes(response)
            (run/"artifacts.jsonl").write_bytes(packed(dict(task_id=fid,artifact_id="ref",path="raw/fixture/output.json",
                  sha256=digest(response),attempt_id="a"))+b"\n")
            tasks = []
            def log(tid):
                tasks.append(dict(task_id=tid,event_seq=len(tasks)+1,run_id=name,state="finished",
                     selected_attempt_id="a",response_artifact_id="ref",request_sha256="r",outcome="ok",
                     input_artifact_ids=[s["sha256"]],config_sha256=digest(packed(cfg))))
                (run/"tasks.jsonl").write_bytes(b"".join(packed(t)+b"\n" for t in tasks))
            log(fid)
            with self.assertRaisesRegex(ValueError,"propose incomplete"):
                p.inspect_run(name,cfg,self.prices,4096)
            log("proposed/"+uid)
            bill,buckets = p.inspect_run(name,cfg,self.prices,4096)
            self.assertEqual((bill["initial"],bill["local"],bill["jpeg_bytes"]),(4,2,2*size))
            self.assertEqual(buckets,{4:4})
            log("dino/1/0/"+uid)
            bill,_ = p.inspect_run(name,cfg,self.prices,4096)
            self.assertEqual((bill["remaining"],bill["local"],bill["jpeg_bytes"]),(3,1,size))
            dest.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,"changed words"):
                p.inspect_run(name,cfg,self.prices,4096)


if __name__=="__main__":
    unittest.main()
