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


if __name__=="__main__":unittest.main()
