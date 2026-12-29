"""Test request reconstruction and the real response parser without starting an inference server."""
from contextlib import contextmanager,redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import requests
import repeat_tum_recheck as rr


class Recheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs = {m:rr.plan(m,[0]) for m in ("Q","G")}

    def test_only_submitted_jobs(self):
        self.assertEqual([len(self.jobs[m])for m in "QG"],[13,14])
        frame = "freiburg1_desk:00000300"
        subset = rr.plan("Q",[0],["R3-Q"],[frame])
        self.assertEqual(list(subset),["R3-Q/freiburg1_desk_00000300"])
        self.assertTrue(all(t["old"]["kind"]=="reply" for group in self.jobs.values() for t in group.values()))

    def test_bad_selection(self):
        for params in [("Q",[0,1]),("Q",[1,1]),("Q",[0],["R4-G"]),("Q",[0],(),["missing"])]:
            with self.assertRaises(ValueError):
                rr.plan(*params)
        for label in ("../../invalid","",None,"ab\\cd"):
            with self.assertRaises(ValueError):
                rr.trial(label,"G")

    def test_boundaries_match_published_rules(self):
        boundary = rr.rc.timing.finish_limit
        for prompt,answer,kind in [(438,4096,"output"),(4388,3804,"context"),(4096,4096,"both")]:
            self.assertEqual(boundary("length","truncated",answer,4096,prompt,8192),kind)
        with self.assertRaises(ValueError):
            boundary("length","truncated",128,4096,438,8192)

    def test_distinct_fingerprints(self):
        jobs = self.jobs["G"]
        sig = rr.settings("G",jobs)
        self.assertEqual(len(sig["weights"]),2)
        subset = dict(list(jobs.items())[1:])
        self.assertNotEqual(sig,rr.settings("G",subset))

    def test_journal_and_archived_http(self):
        if any(not (rr.ROOT/q["item"]["path"]).is_file() for q in self.jobs["Q"].values()):
            self.skipTest("restore all six pilot PNGs for full wire and journal tests")
        _,raw = rr.rc.pilot_block()
        for m,jobs in self.jobs.items():
            index = {rec["attempt"]:rec for rec in raw}
            queue = [index[q["old"]["attempt"]] for q in jobs.values()]
            def reply(url,data,**kwargs):
                rec = queue.pop(0)
                self.assertEqual(rr.r.digest(data),rec["payload"])
                result = requests.Response()
                result.status_code = 200
                result._content = rec["raw"].encode()
                return result
            class Offline(rr.r.v.Server):
                @contextmanager
                def running(self):
                    self.url = "http://offline.invalid"
                    with self.client,patch.object(self.client,"post",reply):
                        yield self
            with TemporaryDirectory()as tmp, redirect_stdout(StringIO()):
                folder = Path(tmp).resolve()
                j = rr.prepare(folder,m,jobs,True)
                rr.infer_pending(j,m,jobs,Offline)
                self.assertEqual(queue,[])
                other = rr.prepare(folder,m,jobs,False)
                rr.infer_pending(other,m,jobs,lambda *a:self.fail("must not restart server"))
                result = rr.compare(other,jobs)
                self.assertEqual(len(result),len(jobs))
                for x in result:
                    self.assertEqual(x["same_body"],1)
                    self.assertNotEqual(x["original"],x["trial"])
                    for field in ("status","boundary","tokens","prompt","nodes","edges"):
                        self.assertEqual(str(x[field+"_before"]),str(x[field+"_after"]))
                with self.assertRaisesRegex(ValueError,"selection changed"):
                    rr.prepare(folder,m,dict(list(jobs.items())[1:]),False)
                a = result[0]["trial"]
                (folder/"raw"/a[:2]/a/"response.bin").write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    rr.compare(other,jobs)


if __name__=="__main__":
    unittest.main()
