"""Offline checks on the real queue, prior digests, source generator and verified continuations."""
import ast
import base64
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import collect_colab as c
import make
from capture import RECORDS, ROOT, read
import stage_archive
import stage_index
import verify


class Continuations(unittest.TestCase):
    def scope(self,number,device):
        raw,q=make.build("sg021-test-"+str(number),number,device,2460,240)
        scope={"__name__":"dry_run"}
        exec(compile(raw,"colab.py","exec"),scope)
        return raw,q,scope

    def test_actual_job_identities(self):
        queue=verify.queue()
        for n,card in zip((1363,944,1076),make.CARDS,strict=True):
            with self.subTest(n=n,card=card):
                raw,q,m=self.scope(n,card)
                self.assertEqual(len(raw),q["bytes"])
                spec=m["SPEC"]
                self.assertEqual(spec["machine_shape"],card)
                self.assertEqual(q["prior_frames"],{1363:12,944:23,1076:26}[n])
                job,=m["staged_jobs"](ROOT)
                self.assertEqual(job,stage_index.selected(queue,spec["dataset"],n))
                data=base64.b64decode(spec["prior_b64"],validate=True)
                self.assertEqual(data,(RECORDS/q["previous"]/"result.json").read_bytes())
                old=json.loads(data)
                self.assertEqual(old["outputs"]["media_sha256"],spec["media_sha256"])
                self.assertEqual(m["digest"](data),spec["resume"][q["previous"]])
                self.assertEqual(m["digest"](m["LANE"].encode()),q["lane_sha256"])
                self.assertEqual(q["timeout_seconds"],3000)
                with tempfile.TemporaryDirectory() as d:
                    self.assertEqual(m["save"](Path(d)/"index.json",spec["media_index"]),spec["media_sha256"])

    def test_bad_request(self):
        for args in [("../outside",1363,"T4",1000),("sg021-invalid",938,"T4",1000),
                     ("sg021-invalid",1363,"H100",1000),("sg021-invalid",1363,"L4",50),
                     ("sg021-invalid",944,"T4",116000),("sg021-invalid",944,"T4",600,180,"../a")]:
            with self.subTest(args=args),self.assertRaises(ValueError):
                make.build(*args)

    def test_reject_inexact_resume(self):
        _,_,m=self.scope(1363,"T4")
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            dst=p/"mnt"
            dst.mkdir()
            data=base64.b64decode(m["SPEC"]["prior_b64"])
            (dst/"result.json").write_bytes(data)
            src,=[r for r in json.loads(data)["outputs"]["staged"] if r["number"]==1363]
            (dst/src["archive"]["name"]).write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError,"changed partial run"):
                m["resume_jobs"](p,m["staged_jobs"](ROOT),dst)
            self.assertFalse((p/"experiments").exists())

    def test_readback_and_tamper(self):
        for p,spec,result in c.submissions():
            q=read(p/"submission.json")
            source=gzip.decompress((p/"source.py.gz").read_bytes())
            log=gzip.decompress((p/"worker.log.gz").read_bytes())
            data=(p/"result.json").read_bytes()
            name=f'stage-{spec["jobs"][0]:04d}.json'
            files={k:(p/k).read_bytes() for k in ["pins.json",name]}
            self.assertEqual(ast.literal_eval(ast.parse(source).body[0].value),spec)
            for changed in [dict(q,job_id="sg021-foreign"),dict(q,exit_code=1),dict(q,exclusive=False),
                            dict(q,archive_sha256="0"*64),dict(q,command="wrong")]:
                with self.subTest(run=p.name),self.assertRaises(ValueError):
                    c.validate(p.name,source,changed,log,data,files)
            for src,trace,record in [(source[:-1],log,data),(source,log[:-1],data),(source,log,data+b" ")]:
                with self.assertRaises(ValueError):
                    c.validate(p.name,src,q,trace,record,files)


if __name__=="__main__":
    unittest.main()
