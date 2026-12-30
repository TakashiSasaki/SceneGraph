"""CPU checks for job 477. Tests use an earlier pilot and never write its outputs to the ledger."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
import zipfile
import pc_archive as a

class Check(TestCase):
    def test_events(self):
        q=a.script_jobs()
        key=q[477]["dispatch_sha256"]
        job=q[477]["command"].split()
        start=dict(pid=123,key=key,event="start",job=job,log=a.LOG,utc="2026-12-30T12:00:00+00:00")
        end=dict(start,event="done",exit=0,utc="2026-12-31T12:00:00+00:00")
        drained=dict(end,event="drained",n=1,key=a.sha(a.pack([job])))
        def raw():return b"".join(map(a.packed,(start,end,drained)))
        a.dispatch(q,raw())
        end["exit"]=1
        with self.assertRaisesRegex(ValueError,"unconfirmed"):a.dispatch(q,raw())
        end["exit"]=0
        start["key"]="0"*64
        with self.assertRaisesRegex(ValueError,"unconfirmed"):a.dispatch(q,raw())

    def test_refuse_open(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"summary.json").write_bytes(a.packed({"first_open":"R1-G/pending"}))
            with self.assertRaisesRegex(ValueError,"progress"):a.names(root)

    def test_pilot(self):
        name="ego-pilot-v1"
        run=a.LIVE.parent/name
        if not run.exists():self.skipTest("optional original 8-frame pilot not restored")
        with TemporaryDirectory() as temp:
            target=Path(temp).resolve()/"pilot.zip"
            a.make(run,target)
            report,times,preds,prior=a.inspect(target,name,8)
            self.assertEqual(report["states"],{"finished":138,"upstream_failed":30})
            self.assertEqual(len(times.splitlines())-1,66)
            self.assertEqual(preds,(run/"predictions.jsonl").read_bytes())
            self.assertEqual(len(prior),8*23)
            for path,(h,size) in prior.items():
                self.assertEqual((run/path).stat().st_size,size)
                self.assertEqual(a.file_sha(run/path),h)
            with self.assertRaises(ValueError):a.inspect(target)
            with zipfile.ZipFile(target,"a") as z:z.writestr("rogue.txt",b"unlisted")
            with self.assertRaisesRegex(ValueError,"unexpected archive"):a.inspect(target,name,8)

if __name__=="__main__":main()
