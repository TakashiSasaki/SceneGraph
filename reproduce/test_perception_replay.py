"""Failure and integrity tests for the small Perception Test replay."""
import contextlib
from copy import deepcopy
import gzip
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import action_scoring as action
import valid_scoring as valid
from restore import destination


class Inputs(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_paths(self):
        src = ".local/data/perception_valid016/videos/"
        frames = "experiments/016/perception_valid/media/.local/frames/"
        for p in (src+"video_42.mp4",frames+"video_42_000017.jpg"):
            self.assertEqual(destination(self.root,p),self.root/p)
        for p in (src+"video_42.json",src+"video_42.jpg",src+"x/video_42.mp4",src+"../video_42.mp4",
                  frames+"bad.jpg",frames+"video_42_1.jpg",frames+"x/video_42_000017.jpg",
                  frames+"video_42_000017.png",src+"video_42.mp4:other"):
            with self.subTest(p=p), self.assertRaises(ValueError):
                destination(self.root,p)

    def test_input_windows(self):
        cfg = json.loads((action.BASE/"registration/solo/config.json").read_bytes())
        sheets = cfg["sources"]
        frames = list(action.a.stream_rows(action.a.ROI))
        action.check_views(sheets,frames,False)
        for key in ("pts","t_us","frame","sha256"):
            altered = deepcopy(sheets)
            altered[-1]["views"][2][key] = None
            with self.subTest(key=key), self.assertRaises(ValueError):
                action.check_views(altered,frames,False)
        with self.assertRaises(ValueError):
            action.check_views(sheets[:-1],frames,False)
        with self.assertRaises(ValueError):
            action.check_views(sheets,frames,True)

    def test_only_registered_grids(self):
        put = action.checked_write(self.root,{"x.jpg":action.a.digest(b"image")})
        path = self.root/".local/grids/x.jpg"
        for dest,data in ((path,b"wrong"),(path.with_name("z.jpg"),b"image"),(self.root/"x.jpg",b"image")):
            with self.assertRaises(ValueError):
                put(dest,data,True)
            self.assertFalse(dest.exists())
        put(path,b"image",True)
        put(path,b"image",True)
        path.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            put(path,b"image",True)
        self.assertEqual(path.read_bytes(),b"existing")

    def test_timelines_preflight(self):
        data = self.root/"meta.gz"
        target = self.root/".local"
        values = {"pts/video_7.jsonl":"123","reference.jsonl":"abc"}
        hashes = {k:hashlib.sha256(v.encode()).hexdigest() for k,v in values.items()}
        def pack(payload):
            data.write_bytes(gzip.compress(json.dumps(payload,separators=(",",":")).encode(),mtime=0))
        with (patch.object(valid,"DATA",data),patch.object(valid,"MEDIA",self.root),
              patch.object(valid,"files",return_value=hashes),contextlib.redirect_stdout(io.StringIO())):
            for invalid in ({},dict(values,extra="bad"),{**values,"reference.jsonl":"altered"}):
                pack(invalid)
                with self.assertRaises(ValueError):
                    valid.prepare()
                self.assertFalse(target.exists())
            pack(values)
            target.mkdir()
            ref = target/"reference.jsonl"
            ref.write_bytes(b"conflict")
            with self.assertRaises(ValueError):
                valid.prepare()
            self.assertFalse((target/"pts").exists())
            self.assertEqual(ref.read_bytes(),b"conflict")
            ref.write_bytes(b"abc")
            valid.prepare()
            valid.prepare(True)
            self.assertEqual((target/"pts/video_7.jsonl").read_bytes(),b"123")


if __name__=="__main__":
    unittest.main()
