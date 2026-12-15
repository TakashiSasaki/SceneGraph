"""CPU tests using synthetic metadata and a previously fixed source video. No validation labels."""
from copy import deepcopy
import io
import json
import unittest
from unittest.mock import patch

from PIL import Image
import numpy as np

import decode as d
import alignment as a
import overlap as o


class Sample(unittest.TestCase):
    def test_boundaries(self):
        for n in (1,15,16,17,30,31,32,60,61,62):
            rows = []
            for i in range(n):
                r = dict(frame=i,pts=i+10,time_base="1/30",t_us=round(i*1_000_000/30))
                if i%15==0 or i==n-1:
                    ident = f"video_1_{i:06d}"
                    r.update(id=ident,path=f".local/frames/{ident}.jpg",width=100,height=80,
                             sha256="file",rgb_sha256="pixels")
                rows.append(r)
            samples = d.selected("video_1",rows)
            self.assertEqual([s["frame"] for s in samples],sorted({*range(0,n,15),n-1}))
            self.assertEqual([s["frame"] for s in samples if s["detection"]],sorted({*range(0,n,30),n-1}))
            db = {(x["clip"],x["frame"]):x for x in samples}
            self.assertEqual(a.check_clock(rows,db,"video_1",n,[80,100]),set(db))
            with self.assertRaises(ValueError):
                a.check_clock(rows,{},"video_1",n,[80,100])
            modified = deepcopy(rows)
            modified[-1]["t_us"] += 1
            with self.assertRaises(ValueError):
                a.check_clock(modified,db,"video_1",n,[80,100])

    def test_no_retiming(self):
        timeline = [dict(t_us=0),dict(t_us=33333)]
        self.assertEqual(a.compare([dict(frame_ids=[1],timestamps=[33332])],timeline,"fixture"),(1,1,1))
        for sample in (dict(frame_ids=[2],timestamps=[33333]),dict(frame_ids=[0],timestamps=[15000]),
                       dict(frame_ids=[0],timestamps=[]),dict(frame_ids=[],timestamps=[])):
            with self.assertRaises(ValueError):
                a.compare([sample],timeline,"fixture")

    def test_existing_decode(self):
        record = d.manifest(d.OLD)[0]
        path = d.source(record,d.TRAIN)
        expected = [r for r in d.frames.lines(d.OLD/"inputs.jsonl") if r["clip"]==record["id"]]
        def compare(target,raw,save):
            self.assertFalse(save)
            self.assertEqual(d.digest((d.OLD/target.relative_to(d.HERE)).read_bytes()),d.digest(raw))
        with patch.object(d,"store",compare):
            rows = d.sample(record["id"],path,False)
        self.assertEqual(d.payload(path)["packets"],len(rows))
        self.assertEqual(d.selected(record["id"],rows),expected)

    def test_approximation(self):
        # Check the vectorized, block-filtered comparisons against the original direct rule.
        rng = np.random.default_rng(1)
        pixels = rng.integers(0,256,size=(120,160,3),dtype=np.uint8)
        original = Image.fromarray(pixels)
        f = io.BytesIO()
        original.save(f,format="JPEG",quality=90)
        images = [original,Image.open(io.BytesIO(f.getvalue())),original.resize((80,60)),
                  original.resize((60,80)),Image.fromarray(255-pixels),
                  Image.fromarray(rng.integers(0,256,size=pixels.shape,dtype=np.uint8))]
        inputs = [dict(**o.describe(img),raw_rgb=i,jpeg=i,clip="clip"+str(i)) for i,img in enumerate(images)]
        db = o.arrays(inputs)
        for b in inputs:
            flags = o.match(db,b)["near"]
            for ix,first in enumerate(inputs):
                ratio = abs((first["w"]/first["h"])/(b["w"]/b["h"])-1)
                mae = np.abs(first["thumb"]-b["thumb"]).mean()/255
                ph = (first["ph"]^b["ph"]).bit_count()
                dh = (first["dh"]^b["dh"]).bit_count()
                self.assertEqual(flags[ix],ratio<=.05 and ((ph<=10 and dh<=12) or mae<=.05))
        self.assertTrue(o.match(db,inputs[0])["near"][1])
        self.assertFalse(o.match(db,inputs[0])["near"][3])

    def test_video_and_pair_scope(self):
        image = o.describe(Image.new("RGB",(32,32),"black"))
        data = [dict(**image,raw_rgb="r",jpeg="j",clip=x) for x in ("a","a","b")]
        videos = [dict(id=x,sha256=x) for x in ("a","b")]
        streams = {x:"same-video" for x in ("a","b")}
        counts,hits = o.scope(videos,videos,data,data,streams,streams,True)
        self.assertEqual(counts["video_pairs"],1)
        self.assertEqual(counts["video_stream"],1)
        self.assertEqual(counts["mp4"],0)
        self.assertEqual(counts["image_pairs"],2)
        self.assertEqual(counts["raw_rgb"],2)
        self.assertEqual(hits,{("a","b")})

    def test_reproduction_contract(self):
        if not (d.HERE/"reproduction.json").is_file():
            self.skipTest("awaiting extraction")
        stats = json.loads((d.HERE/"reproduction.json").read_bytes())
        overlap = json.loads((d.HERE/"overlap.json").read_bytes())
        inputs = list(d.frames.lines(d.HERE/"inputs.jsonl"))
        self.assertEqual(d.frames.digest(d.HERE/"inputs.jsonl"),stats["inputs"])
        self.assertEqual(d.frames.digest(d.HERE/"overlap.json"),stats["overlap"])
        self.assertEqual(len(inputs),stats["count"])
        self.assertEqual(sum(x["detection"] for x in inputs),stats["detection"])
        self.assertEqual(len(d.manifest()),len(stats["clips"]))
        self.assertEqual(overlap["cross"]["image_pairs"],1204*len(inputs))
        self.assertEqual(len({x["id"] for x in inputs}),len(inputs))


if __name__=="__main__":
    unittest.main()
