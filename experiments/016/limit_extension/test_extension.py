"""CPU replay only. All mock ledgers, requests and rankings live in temporary trial folders."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import requests

import design as d
import extension as cli
import limit_audit as audit
import limit_metrics as metrics


class Local:
    call=d.v.Server.call
    m="G"
    url="http://offline.invalid"

    def __init__(self,base,arm,work):
        self.calls=0
        self.jobs=iter(work)
        self.client=SimpleNamespace(post=self.post)
        (original,)=[f for f in (d.pilot.BASE/"servers").iterdir() if
                     ("--reasoning-budget" in d.read(f/"start.json")["cmd"])==(arm=="zero")]
        self.folder=base/"servers"/original.name
        for name in ("start.json","props.json"):
            d.write(self.folder/name,(original/name).read_bytes())

    def post(self,url,**opts):
        j=next(self.jobs)
        self.calls+=1
        response=requests.Response()
        response.request=requests.Request("POST",url,data=opts["data"],headers=opts["headers"]).prepare()
        if d.digest(response.request.body)!=j["meta"]["wire"]:
            raise ValueError("serializer changed prepared bytes")
        response.status_code=200
        response._content=(d.h.DEST/j["meta"]["origin"]/"response.bin").read_bytes()
        return response


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg,cls.work,cls.previous=d.preflight()

    def setUp(self):
        temp=TemporaryDirectory(dir=d.HERE)
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.base=self.root/d.NAME

    def journal(self,work,cfg):
        d.write(self.base/"manifest.json",dict(run_id=d.NAME,config=cfg,config_sha256=d.digest(cfg)))
        journal=d.Journal(self.base,d.digest(cfg))
        cli.reserve(journal,work)
        return journal

    def test_settings(self):
        old=self.previous[1]["wire"]
        pilot=set(d.pilot.sample(old))
        self.assertEqual(len(self.work),315)
        self.assertEqual(Counter(j["arm"] for j in self.work),{"extend":39,"zero":276})
        for j in self.work:
            k=j["meta"]["source"]
            self.assertNotIn(k,pilot)
            self.assertEqual(j["req"]["model"],"G")
            self.assertEqual(j["req"]["settings"]["max_tokens"],d.pilot.ARMS[j["arm"]])
            if j["arm"]=="extend":
                self.assertEqual(old[k]["status"],"truncated")
            self.assertEqual(old[k]["wire"]==j["meta"]["wire"],j["arm"]=="zero")

    def test_crash_resume(self):
        jobs=self.work[:2]
        cfg=dict(self.cfg,count=len(jobs))
        journal=self.journal(jobs,cfg)
        server=Local(self.base,"extend",jobs)
        with patch.object(server,"call",side_effect=[TimeoutError("mock"),KeyboardInterrupt()]) as send:
            cli.execute(journal,server,jobs[0])
            self.assertRaises(KeyboardInterrupt,cli.execute,journal,server,jobs[1])
            self.assertRaises(ValueError,audit.audit,self.base,cfg,jobs)
            journal=d.Journal(self.base,d.digest(cfg))
            cli.reserve(journal,jobs)
            for j in jobs:
                cli.execute(journal,server,j)
            self.assertEqual(send.call_count,2)
        rows=audit.audit(self.base,cfg,jobs)
        self.assertEqual([r["status"] for r in rows],["failed","interrupted"])
        self.assertEqual([r["answer"] for r in rows],[None,None])

    def test_policy_selection(self):
        self.assertEqual([metrics.policy(p,"ok") for p in "ABCD"],["original","original","zero","original"])
        self.assertEqual([metrics.policy(p,"truncated") for p in "ABCD"],["original","extend","zero","zero"])
        self.assertRaises(ValueError,metrics.assignments,self.previous[1]["wire"],self.previous[2],[])

    def test_complete_mock_archive(self):
        ledger=self.journal(self.work,self.cfg)
        for arm in d.ARMS:
            jobs=[j for j in self.work if j["arm"]==arm]
            server=Local(self.base,arm,jobs)
            for _ in range(2):
                for j in jobs:
                    cli.execute(ledger,server,j)
            self.assertEqual(server.calls,len(jobs))
        trial=audit.audit(self.base,self.cfg,self.work)
        self.assertEqual(len(trial),315)
        self.assertEqual(Counter(r["status"] for r in trial),{"truncated":78,"ok":237})
        self.assertRaises(ValueError,metrics.assignments,self.previous[1]["wire"],self.previous[2],trial[:-1]+trial[:1])
        rows,log=metrics.build(self.previous,trial)
        for p,counts in zip("ABCD",({"original":300},{"extend":47,"original":253},
                                   {"zero":300},{"zero":47,"original":253}),strict=True):
            self.assertEqual(Counter(x["selected"][p] for x in log),counts)
        root=self.root/"seal"
        seal=metrics.freeze(self.cfg,rows,log,root,False)
        self.assertEqual(seal,metrics.freeze(self.cfg,rows,log,root,True))
        files,summary=metrics.score_all(rows,log,root,seal)
        self.assertEqual(len(files["pairs.jsonl"].splitlines()),4*163)
        self.assertEqual(len(files["questions.jsonl"].splitlines()),4*14*4*21)
        self.assertEqual(len(files["changes.jsonl"].splitlines()),300)
        self.assertEqual(sum(r["n"] for r in summary["inference"]["recorded"].values()),687)
        for p,s in summary["policies"].items():
            self.assertEqual(len(s["fixed"]),14)
            self.assertEqual(s["search"]["oneproduct/G-crop/product"]["positive_product_clips"],15)
        target=next(self.base.rglob("response.bin"))
        target.write_bytes(b"invalid")
        self.assertRaises(ValueError,audit.audit,self.base,self.cfg,self.work)


if __name__=="__main__":
    unittest.main()
