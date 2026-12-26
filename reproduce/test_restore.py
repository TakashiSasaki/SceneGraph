"""Small, network-independent checks for archive safety and reproducible resumption."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import restore

PREFIX = "experiments/015/runs/smoke-v1/"
DATA = b"exact result\n"
HASH = sha256(DATA).hexdigest()


class Archive(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.archive = self.root/"smoke.zip"

    def pack(self, names, payload=DATA, extra=False):
        with ZipFile(self.archive,"w") as z:
            z.writestr("sha256/"+HASH,payload)
            z.writestr("index.json",json.dumps([[n,HASH,len(DATA)] for n in names]))
            if extra:
                z.writestr("../oops",b"x")
        return dict(bytes=self.archive.stat().st_size,sha256=restore.sha(self.archive),
                    files=len(names),expanded=len(names)*len(DATA),unique=1)

    def test_immutable(self):
        one = PREFIX+"manifest.json"
        two = PREFIX+"tasks.jsonl"
        meta = self.pack([one,two])
        with self.assertRaises(ValueError):
            restore.restore(self.archive,meta,self.root,verify=True)
        self.assertFalse((self.root/one).exists())
        self.assertEqual(restore.restore(self.archive,meta,self.root,link=True),2)
        self.assertTrue((self.root/one).samefile(self.root/two))
        self.assertEqual(restore.restore(self.archive,meta,self.root,verify=True),0)
        self.assertEqual(restore.restore(self.archive,meta,self.root),0)
        (self.root/two).unlink()
        (self.root/two).write_bytes(b"local work")
        with self.assertRaises(ValueError):
            restore.restore(self.archive,meta,self.root)
        self.assertEqual((self.root/two).read_bytes(),b"local work")
        self.assertEqual((self.root/one).read_bytes(),DATA)

    def test_requery_video_paths(self):
        self.assertEqual(len(restore.REQUERY_CLIPS),2)
        for key in restore.REQUERY_CLIPS:
            self.assertEqual(restore.destination(self.root,key),self.root/key)
            for other in (key+".mp4",key+"/x.json",key.replace("016/","016/x")):
                with self.assertRaises(ValueError):
                    restore.destination(self.root,other)
        with self.assertRaises(ValueError):
            restore.destination(self.root,PREFIX+"other.avi")

    def test_unboxing_files(self):
        run = restore.NESTED_RUN
        frames = restore.NESTED_FRAMES
        good = ("n01_00000150.png","n03_00000000.png")
        record = "raw/ab/ab"+"c"*30+"/raw.npz"
        for key in [frames+x for x in good]+[run+"servers/G-012345abcabc/server.log",
                                            run+"recipe/recognition.py",run+record]:
            self.assertEqual(restore.destination(self.root,key),self.root/key)
        for name in (frames+"n10_00000150.png",frames+"sub/"+good[0],frames+"n01_0000015.png",
                     frames+"n02_00000150.jpg",run+"recipe/other.py",run+"servers/X-012345abcabc/start.json",
                     run+"raw/00/"+record[7:],run+record[:-3]+"png",run+"extra/raw.npz",
                     run.replace("/nested-v1/","/nested-v2/")+"manifest.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                restore.destination(self.root,name)

    def test_paths(self):
        for name in ("../x.json", ".git/config", "README.md", "C:/outside.json",
                     PREFIX+"../outside.json",PREFIX+"file:ads",PREFIX+"a\\.git",
                     PREFIX+"a/./x.json", PREFIX+"a//x.json", PREFIX+".git/x.json",
                     PREFIX+"NUL.json", PREFIX+"file. /x.json", PREFIX+"bad.py",
                     PREFIX+"bad.exe",".local/weights/secret.json",
                     ".local/cpu-still/runner.lock",".local/cpu-still/cpu-x/recipe/script.py",
                     ".local/cpu-still/cpu-x/servers/log.dll",".local/cpu-still/unknown/data.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                restore.destination(self.root,name)
        for names in [[PREFIX+"file.json",PREFIX+"File.json"],
                      [PREFIX+"ok.json",PREFIX+"../file.json"]]:
            with self.assertRaises(ValueError):
                restore.restore(self.archive,self.pack(names),self.root)
            self.assertFalse((self.root/"experiments").exists())

    def test_symlink(self):
        outside = self.root/"outside"
        outside.mkdir()
        try:
            (self.root/"experiments").symlink_to(outside,target_is_directory=True)
        except OSError:
            if os.name!="nt":
                raise
            # Windows without Developer Mode can still create an NTFS junction.
            subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",
                            "$ErrorActionPreference='Stop'\n"
                            "$null=New-Item -ItemType Junction -Path 'experiments' -Target 'outside'"],
                           cwd=self.root,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertTrue((self.root/"experiments").is_junction())
        with self.assertRaises(ValueError):
            restore.destination(self.root,PREFIX+"out.json")

    def test_integrity(self):
        name = PREFIX+"copy.json"
        for meta in ({"sha256":"0"*64},{"bytes":0},{"unique":2},{"expanded":0}):
            with self.subTest(meta=meta), self.assertRaises(ValueError):
                restore.restore(self.archive,{**self.pack([name]),**meta},self.root)
        for kwargs in (dict(payload=b"x"*len(DATA)),dict(extra=True)):
            with self.assertRaises(ValueError):
                restore.restore(self.archive,self.pack([name],**kwargs),self.root)
        self.assertFalse((self.root/name).exists())

    def test_groups(self):
        data = {"files":{"a":{},"b":{}},"groups":{"pair":["a","b"]}}
        self.assertEqual(restore.resolve(data,["b","pair","b"]),["b","a"])
        with self.assertRaises(ValueError):
            restore.resolve(data,["typo"])

    def test_fetch(self):
        dst = self.root/"download"
        with self.assertRaises(FileNotFoundError):
            restore.fetch("https://example.invalid/test",dst,len(DATA),HASH,True)
        dst.with_suffix(".partial").write_bytes(DATA[:4])
        response = BytesIO(DATA[4:])
        response.url = "https://example.invalid/test"
        response.status = 206
        response.headers = {"Content-Range":f"bytes 4-{len(DATA)-1}/{len(DATA)}"}
        with patch.object(restore,"urlopen",return_value=response) as urlopen:
            restore.fetch(response.url,dst,len(DATA),HASH)
            self.assertEqual(urlopen.call_args.args[0].get_header("Range"),"bytes=4-")
            self.assertEqual(dst.read_bytes(),DATA)
            self.assertEqual(restore.fetch(response.url,dst,len(DATA),HASH,True),dst)
            self.assertEqual(urlopen.call_count,1)
            with self.assertRaises(ValueError):
                restore.fetch(response.url,dst,len(DATA),"0"*64)
            with self.assertRaises(ValueError):
                restore.fetch("http://example.invalid/",dst,len(DATA),HASH)


if __name__=="__main__":
    unittest.main()
