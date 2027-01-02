import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest

import release_check as rc
from capture import sha


class TestDownload(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.f=Path(td.name).resolve()
        self.patch=patch.object(rc,"WORK",self.f)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.tag="evidence-018-pc-610"
        self.meta=dict(name="fixture.zip",bytes=3,sha256=sha(b"abc"))

    def test_disposable_only(self):
        original=self.f/self.meta["name"]
        original.write_bytes(b"kept")
        def send(url,dest,*args):dest.write_bytes(b"abc")
        with patch.object(rc.archives,"fetch",side_effect=send):
            with rc.downloaded(self.tag,self.meta) as cache:
                self.assertEqual((cache/"fixture.zip").read_bytes(),b"abc")
            self.assertFalse(cache.exists())
        self.assertEqual(original.read_bytes(),b"kept")

    def test_corrupted_payload_and_no_space(self):
        def send(url,dest,*args):dest.write_bytes(b"abd")
        with patch.object(rc.archives,"fetch",side_effect=send) as f:
            for meta in (dict(self.meta,name="../bad.zip"),dict(self.meta,bytes=0)):
                with self.assertRaises(ValueError),rc.downloaded(self.tag,meta):pass
            with self.assertRaises(ValueError),rc.downloaded(self.tag,self.meta,10**12):pass
            f.assert_not_called()
            with self.assertRaises(ValueError),rc.downloaded(self.tag,self.meta):pass
        self.assertEqual(list(self.f.iterdir()),[])


class RankZip(unittest.TestCase):
    def setUp(self):
        import json
        self.td=tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.zip=Path(self.td.name)/"rank.zip"
        self.files={}
        self.raw=[]
        jobs=[]
        aid="0"*32
        for role,leaf in (("request","input.json"),("response","output.json"),("raw","embeddings.npy")):
            path=f"raw/00/{aid}/{leaf}"
            key="runs/test/"+path
            self.raw.append(key)
            self.files[key]=role.encode()
            jobs.append(json.dumps(dict(kind=role,attempt_id=aid,path=path,run_id="test",
                                         size=len(role),sha256=sha(self.files[key]))))
        self.receipt=dict(name="test",tasks=1,attempts=1,files={},ledger={})
        for sub,field,keys in (("runs","ledger",rc.ranks.LEDGER),("reports","files",rc.ranks.REPORTS)):
            for name in keys:
                data="\n".join(jobs).encode() if name=="artifacts.jsonl" else name.encode()
                self.files[f"{sub}/test/{name}"]=data
                self.receipt[field][name]=sha(data)
        self.files["reports/test/receipt.json"]=json.dumps(self.receipt).encode()

    def write(self,files):
        import zipfile
        with zipfile.ZipFile(self.zip,"w") as z:
            for name,b in files.items():z.writestr(name,b)

    def test_rank_archive(self):
        self.write(self.files)
        self.assertEqual(rc.ranks.verify_zip(self.zip,self.receipt),len(self.files))
        for key in [*self.raw,"reports/test/registry.json","runs/test/artifacts.jsonl","reports/test/receipt.json"]:
            with self.subTest(key=key):
                self.write({name:b for name,b in self.files.items() if name!=key})
                with self.assertRaises(ValueError):rc.ranks.verify_zip(self.zip,self.receipt)
                self.write({**self.files,key:b"bad"})
                with self.assertRaises(ValueError):rc.ranks.verify_zip(self.zip,self.receipt)
        self.write({**self.files,"unexpected":b"extra"})
        with self.assertRaisesRegex(ValueError,"unexpected"):rc.ranks.verify_zip(self.zip,self.receipt)

    def test_rank_gated_on_ledger(self):
        with patch.object(rc.ranks,"collect",return_value=[]),patch.object(rc,"downloaded") as get:
            with self.assertRaisesRegex(ValueError,"missing completed"):rc.check(615)
            get.assert_not_called()


if __name__=="__main__":unittest.main()
