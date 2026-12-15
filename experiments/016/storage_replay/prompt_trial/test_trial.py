"""CPU-only tests. Use a fake HTTP client in temporary folders, never a model or a live journal."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import execute
import score
from execute import log


class Offline:
    """Use the original request serializer. No network, weights, server creation or GPU."""
    call=execute.vision.Server.call
    url="fake"
    folder=Path("mock")
    ok=True
    status_code=200

    def __init__(self,mode="ok"):
        self.calls=0
        self.mode=mode
        self.client=self

    def post(self,url,data,headers,timeout):
        self.calls+=1
        if self.mode=="interrupted":
            raise KeyboardInterrupt
        if self.mode=="error":
            raise OSError("mock")
        self.ok=self.mode!="http_error"
        self.status_code=200 if self.ok else 400
        ids=["F01","F01"] if self.mode=="duplicate" else ["F01","F02"]
        out=dict(category="unknown",evidence_frames=ids,position="",answer="F01 F02")
        finish="length" if self.mode=="length" else "stop"
        self.content=log.packed(dict(choices=[dict(message=dict(content=json.dumps(out)),finish_reason=finish)]))
        return self

    def json(self):
        return json.loads(self.content)


class Trial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg,cls.jobs=execute.registered()

    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=execute.HERE)
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/"ordered-v1"
        log.write(self.root/"config.json",self.cfg)
        self.j=log.Journal(self.root,log.digest(self.cfg))

    def send(self,tid,fake):
        name,qid=tid.split("/")
        fake.m=name.split("-")[1]
        job=self.jobs[tid]
        self.j.plan(tid,name,"sequence_qa",qid,meta=job[2])
        execute.prohibit_retry(self.j,tid,*job,fake)

    def test_inputs(self):
        self.assertEqual(len(self.jobs),40)
        questions={q["query_id"]:q for q in execute.qa.load_inputs()[0]}
        for tid,(spec,pixels,meta) in self.jobs.items():
            q=questions[tid.split("/")[1]]
            self.assertEqual(spec["prompt"],execute.PROMPT.format(text=q["text"]))
            self.assertNotIn(f'{q["at_ms"]/1000:.3f}',spec["prompt"])
            self.assertTrue(all(k["head_relative_ns"]<=q["at_ms"]*10**6 for k in meta["codes"].values()))
            self.assertEqual(spec["image_sha256"],log.digest(pixels))

    def test_mock_replay_and_evidence(self):
        fake=Offline()
        for tid in self.jobs:
            self.send(tid,fake)
        for tid in self.jobs:
            self.send(tid,fake)
        self.assertEqual(fake.calls,40)
        with patch.object(score,"ROOT",self.root),patch.object(execute,"registered",return_value=(self.cfg,self.jobs)):
            summary,files=score.evaluate()
            self.assertEqual(files,score.evaluate()[1])
            self.assertEqual(len(files["paired.tsv"].splitlines()),81)
            self.assertEqual(len(files["transitions.tsv"].splitlines()),121)
            s=summary["groups"]["all"]["results"]
            self.assertEqual((s["valid"],s["nontrivial_ordered"],s["inline_agreement"]),(40,40,40))
            self.assertEqual((s["last_available"],s["chain_available"]),(36,30))
            self.assertEqual(summary["transitions"]["SEQ"]["parent"]["status"]["both"],2)
            next(self.root.rglob("panel.jpg")).write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError,"wrong evidence"):
                score.evaluate()

    def test_failures(self):
        ids=list(self.jobs)[:4]
        for tid,why in zip(ids,("duplicate","error","http_error","length")):
            fake=Offline(why)
            self.send(tid,fake)
            self.send(tid,fake)
            self.assertEqual(fake.calls,1)
        rows,_=score.extract(self.root,self.cfg,{t:self.jobs[t] for t in ids})
        self.assertEqual([x["outcome"] for x in rows],["invalid","transport_error","http_error","truncated"])
        self.assertFalse(any(x["cited"] or x["category"] for x in rows))
        with self.assertRaisesRegex(ValueError,"incomplete"):
            score.extract(self.root,self.cfg,self.jobs)

    def test_recovery(self):
        tid=next(iter(self.jobs))
        fake=Offline("interrupted")
        with self.assertRaises(KeyboardInterrupt):
            self.send(tid,fake)
        self.j=log.Journal(self.root,log.digest(self.cfg))
        self.send(tid,fake)
        rows,_=score.extract(self.root,self.cfg,{tid:self.jobs[tid]})
        self.assertEqual(fake.calls,1)
        self.assertEqual(rows[0]["outcome"],"interrupted")

    def test_order(self):
        data=dict(evidence_frames=["F02","F01"],answer="Ｆ０１、F04",position="棚",category="unknown")
        codes={"F01":{"head_relative_ns":1},"F02":{"head_relative_ns":2}}
        r=score.format_checks(data,codes)
        self.assertFalse(r["nontrivial_ordered"] or r["inline_agreement"])
        self.assertEqual((r["absent_ids"],r["not_mentioned"]),(["F04"],["F02"]))
        self.assertTrue(r["unknown_with_place"])


if __name__=="__main__":
    unittest.main()
