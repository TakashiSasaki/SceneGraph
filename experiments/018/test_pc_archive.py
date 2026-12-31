"""CPU checks for jobs 477 and 482. The optional pilot never writes to the ledger."""
from dataclasses import replace
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
import zipfile
import pc_archive as a
import direct

class Check(TestCase):
    def test_two_distinct_dispatches(self):
        q=a.script_jobs()
        for source in a.SOURCES.values():
            job=q[source.number]
            key=job["dispatch_sha256"]
            self.assertEqual(source.log,"000-"+key[:10]+".log")
            cmd=job["command"].split()
            first=dict(pid=30,key=key,job=cmd,event="start",log=source.log,utc="2026-12-31T01:00:00+00:00")
            last=dict(first,event="done",exit=0,utc="2026-12-31T02:00:00+00:00")
            drained=dict(last,event="drained",n=1,key=a.sha(a.pack([cmd])))
            raw=b"".join(map(a.packed,[first,last,drained]))
            self.assertEqual(a.dispatch(q,raw,source),(first,last))
            other=a.GAP if source==a.EGO else a.EGO
            with self.assertRaisesRegex(ValueError,"unconfirmed"):
                a.dispatch(q,raw,other)
            with self.assertRaises(ValueError):
                a.dispatch(q,a.packed(first),source)

    def test_preexisting_detector_indices(self):
        for source in a.SOURCES.values():
            path=a.ROOT/".local/evidence"/(source.prior+".zip")
            if not path.exists():self.skipTest("optional original ZIPs not restored")
            with zipfile.ZipFile(path) as z:
                rows={k[len(source.prefix):]:(h,n) for k,h,n in a.json.loads(z.read("index.json"))
                      if k.startswith(source.prefix)}
                self.assertEqual(set(k for k in rows if not k.startswith("raw/")),a.HEADER)
                raw={k:v for k,v in rows.items() if k.startswith("raw/")}
                self.assertEqual(len(raw),23*source.frames)
                self.assertEqual(a.sha(a.pack(raw)),source.prior_index)
                manifest=a.json.loads(z.read("sha256/"+rows["manifest.json"][0]))
                self.assertEqual((manifest["run_id"],manifest["config_sha256"]),(source.live.name,source.config))
                raw=z.read("sha256/"+rows["manifest.json"][0])
                self.assertEqual(len(direct.manifest(raw,source)),source.frames)
                other=a.GAP if source==a.EGO else a.EGO
                with self.assertRaisesRegex(ValueError,"source configuration"):
                    direct.manifest(raw,other)
                import refine_checkpoint as ref
                with TemporaryDirectory() as temp, patch.object(direct,"RECORDS",Path(temp)):
                    direct.save(source.dest/"manifest.json.gz",raw)
                    ids=ref.detector_ids(path,extract=True,source=source)
                    self.assertEqual(len(ids),source.frames)
                    self.assertEqual(len(ref.sources(source)),source.frames)
                    self.assertTrue(source.dino.is_file())
                    self.assertFalse(other.dino.exists())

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
        run=a.EGO.live.parent/name
        if not run.exists():self.skipTest("optional original 8-frame pilot not restored")
        with TemporaryDirectory() as temp:
            target=Path(temp).resolve()/"pilot.zip"
            a.make(run,target)
            mock_run=replace(a.GAP,live=run,frames=8,config=a.read(run/"manifest.json")["config_sha256"])
            with patch.object(direct,"RECORDS",target.parent/"scratch"):
                direct.checkpoint("Q",3,mock_run)
                self.assertEqual(len(direct.verified("Q",True,mock_run)[0]),3)
                with self.assertRaisesRegex(ValueError,"new cutoff"):
                    direct.checkpoint("Q",3,mock_run)
                with self.assertRaisesRegex(ValueError,"incomplete PC"):
                    a.direct_match(target,mock_run)
                direct.checkpoint("Q",8,mock_run)
                direct.checkpoint("G",8,mock_run)
                self.assertEqual(len(direct.verified("Q",True,mock_run)[0]),8)
                self.assertFalse(a.EGO.dest.exists())
                a.direct_match(target,mock_run)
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
