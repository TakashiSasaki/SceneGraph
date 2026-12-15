"""CPU regression using local HTTP serialization, synthetic temporary journals and saved replies."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import requests
import cross_plan as p
import cross_probe as run
import cross_scores as scores
from sg_log import Journal,digest,write


class Offline:
    call=p.gp.vision.Server.call
    url="http://offline.invalid"

    def __init__(self,folder,m,replies):
        self.m=m
        self.folder=folder/"servers"/(m+"-123456789abc")
        self.calls=0
        self.replies=iter(replies)
        self.client=SimpleNamespace(post=self.post)
        i=0 if m=="Q" else 2
        path,projector=[w["path"] for w in p.gp.vision.WEIGHTS[i:i+2]]
        write(self.folder/"start.json",dict(cmd=[str(p.gp.vision.BINARY),"-m",path,"--mmproj",projector]))
        write(self.folder/"props.json",dict(model_path=path))

    def post(self,url,**opts):
        self.calls+=1
        obj=next(self.replies)
        if isinstance(obj,BaseException):
            raise obj
        response=requests.Response()
        response.status_code=200
        response._content=obj
        response.request=requests.Request("POST",url,data=opts["data"],headers=opts["headers"]).prepare()
        return response


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg,cls.jobs=p.protocol()

    def setUp(self):
        temp=TemporaryDirectory(dir=p.HERE)
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/p.TRIAL

    def journal(self,work):
        cfg=dict(self.cfg,planned=len(work),attempt_cap=len(work))
        write(self.root/"manifest.json",dict(experiment=p.EXPERIMENT,run_id=p.TRIAL,config=cfg,config_sha256=digest(cfg)))
        j=Journal(self.root,digest(cfg))
        run.source.reserve(j,work)
        return j,cfg

    def test_inventory(self):
        self.assertEqual(p.read(p.HERE/"preflight/config.json"),self.cfg)
        self.assertEqual(p.lines(j["ticket"] for j in self.jobs),(p.HERE/"preflight/requests.jsonl").read_bytes())
        self.assertEqual(len(self.jobs),80)
        self.assertEqual([j["model"] for j in self.jobs],list("Q"*40+"G"*40))
        for j in self.jobs:
            a,b,info=p.wire.prepare(j["spec"],j["unit"]["data"])
            self.assertEqual(info,j["ticket"]["transport"])
            self.assertNotIn(p.role_probe.DIRECT,j["spec"]["prompt"])
            self.assertEqual(json.loads(a),json.loads(b))
            self.assertEqual(digest(a),j["base"]["wire_sha256"])
            self.assertNotIn("source_scope",b.decode())
            self.assertNotIn(j["base"]["ident"],b.decode())
            self.assertEqual(j["old"]["swap_object"]["first_role"]=="A",j["old"]["normal_subject"]["first_role"]=="B")

    def test_full_mock(self):
        journal,cfg=self.journal(self.jobs)
        for m in "QG":
            subset=[j for j in self.jobs if j["model"]==m]
            server=Offline(self.root,m,[j["raw_path"].read_bytes() for j in subset])
            for j in subset:
                run.execute(journal,server,j)
            for j in subset:
                run.execute(journal,server,j)
            self.assertEqual(server.calls,40)
        trial=scores.replay(self.root,cfg,self.jobs)
        files,summary=scores.tables(cfg,self.jobs,trial)
        self.assertEqual(len(files["responses.jsonl"].splitlines()),400)
        self.assertEqual(len(files["pairs.jsonl"].splitlines()),80)
        self.assertEqual(len(files["changes.jsonl"].splitlines()),560)
        for m in "QG":
            s=summary[m+"/all"]
            self.assertEqual(s["contrasts"]["swap_object__swap_subject"]["same_text"],40)
            self.assertEqual(s["swap_delta"],0)
            self.assertEqual(s["normal_delta"],-s["interaction"])
            self.assertEqual(s["by_subject"]["A"]["n"],40)
            self.assertEqual(s["by_subject"]["B"]["n"],40)
            self.assertEqual(summary[m+"/original_subject/A"]["n"],25)
            self.assertEqual(summary[m+"/original_subject/B"]["n"],15)
        p.scoring.fix(self.root/"mock-report",files,False)
        p.scoring.fix(self.root/"mock-report",scores.tables(cfg,self.jobs,scores.replay(self.root,cfg,self.jobs))[0],True)
        with self.assertRaises(ValueError):
            scores.tables(cfg,self.jobs,trial[::-1])
        next(self.root.rglob("wire.bin")).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            scores.replay(self.root,cfg,self.jobs)

    def test_signed_interactions(self):
        for role in "AB":
            j=next(z for z in self.jobs if z["old"]["normal_object"]["first_role"]==role)
            cells=deepcopy(j["old"])
            cells["swap_subject"]=dict(cells["swap_object"],order=p.gp.TARGET_KEYS,
                                      canonical_sha256=cells["swap_object"]["wire_sha256"])
            for k,r in cells.items():
                r["hit"]=k.endswith("_subject")==(r["first_role"]=="A")
            pair=scores.paired(cells)
            self.assertEqual(pair["role_interaction"],2)
            self.assertEqual(pair["interaction"],-2 if role=="A" else 2)
            cells["swap_subject"]["first_role"]=role
            self.assertRaises(ValueError,scores.paired,cells)

    def test_no_retry(self):
        work=self.jobs[:3]
        journal,cfg=self.journal(work)
        server=Offline(self.root,"Q",[TimeoutError("mock"),KeyboardInterrupt(),b"bad JSON"])
        run.execute(journal,server,work[0])
        with self.assertRaises(KeyboardInterrupt):
            run.execute(journal,server,work[1])
        journal=Journal(self.root,digest(cfg))
        run.source.reserve(journal,work)
        with self.assertRaises(ValueError):
            scores.replay(self.root,cfg,work)
        for j in work:
            run.execute(journal,server,j)
        self.assertEqual(server.calls,3)
        trial=scores.replay(self.root,cfg,work)
        self.assertEqual([r["first_status"] for r in trial],["failed","interrupted","invalid"])
        self.assertFalse(any(r["normal_empty"] or r["hit"] for r in trial))
        _,summary=scores.tables(cfg,work,trial)
        self.assertEqual(summary["Q/all"]["clean_only"]["n"],0)


if __name__=="__main__":
    unittest.main()
