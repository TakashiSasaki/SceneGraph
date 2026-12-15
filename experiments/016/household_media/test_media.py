"""Read-only CPU checks. Use --check-pixels to decode the previous same-sized frames too."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
import io
import json
import sys
import unittest
from unittest.mock import patch,MagicMock

from PIL import Image
import numpy as np

import archive
from prepare import HERE,ROOT,OTHERS,W,H,main,digest,mask_counts,prior_inputs
from selection import select_pairs


def table(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def check_previous():
    new = {r["rgb_sha256"] for r in table(HERE/"truth.jsonl")}
    counts = Counter()
    for name in OTHERS:
        for row in table(HERE.parent/name):
            raw = (ROOT/row["path"]).read_bytes()
            if digest(raw)!=row["sha256"]:
                raise ValueError("changed earlier input")
            with Image.open(io.BytesIO(raw)) as im:
                if im.size==(W,H):
                    if digest(im.convert("RGB").tobytes()) in new:
                        raise ValueError("duplicate decoded pixels")
                    counts["checked_rgb"] += 1
                else:
                    counts["different_dimensions"] += 1
    print(dict(counts))


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.images = table(HERE/"inputs.jsonl")
        cls.truth = table(HERE/"truth.jsonl")
        cls.objects = [o for r in cls.truth for o in r["objects"]]

    def test_offline_archive_and_projection(self):
        with patch.object(archive,"get",side_effect=AssertionError("network during audit")):
            with redirect_stdout(io.StringIO()):
                main(check=True)

    def test_reject_oversized_or_ignored_ranges(self):
        r = MagicMock()
        r.__enter__.return_value = r
        r.status_code = 200
        with patch.object(archive.requests,"get",return_value=r):
            self.assertRaisesRegex(ValueError,"HTTP",archive.get,"test",(0,5))
            r.status_code = 206
            r.headers = {"Content-Range":"bytes 4-8/100"}
            self.assertRaisesRegex(ValueError,"interval",archive.get,"test",(0,5))
            r.headers = {"Content-Range":f"bytes 0-4/{archive.SIZE}","Content-Length":"100"}
            self.assertRaisesRegex(ValueError,"oversized",archive.get,"test",(0,5))
            r.iter_content.assert_not_called()

    def test_separation_and_correspondence(self):
        self.assertEqual(len(self.images),24)
        self.assertEqual(len(self.objects),120)
        self.assertEqual(Counter(r["clip_id"] for r in self.images),{"y049":8,"y050":8,"y059":8})
        previous,hashes = prior_inputs()
        self.assertEqual(len(previous),len(OTHERS))
        for r,g in zip(self.images,self.truth,strict=True):
            self.assertEqual(set(r),{"id","clip_id","frame_id","sha256","t_ms","time_s","path"})
            self.assertEqual(r["path"],".local/data/household016/rgb/"+r["id"]+".png")
            self.assertNotIn(r["sha256"],hashes)
            self.assertTrue(all(r[k]==g[k] for k in ("id","frame_id","clip_id","t_ms","sha256")))
            self.assertEqual(r["t_ms"],round((g["image_id"]-1)*1000/30))
            self.assertEqual(g["frame_id"],f'y{g["scene_id"]:03d}:{g["image_id"]:08d}')
            self.assertTrue(all(o["id"].startswith(g["clip_id"]+"-o") for o in g["objects"]))
            self.assertEqual(len(g["objects"]),len({o["id"] for o in g["objects"]}))
            self.assertEqual({o["gt_id"] for o in g["objects"]},set(range(len(g["objects"]))))

    def test_pair_boundaries(self):
        for minimum in (1,2,5,9,10,20,21,22,31,40,41):
            pairs = select_pairs(41,minimum)
            self.assertEqual(len(pairs),4)
            self.assertTrue(all(b-a==1 for a,b in pairs))
            flat = sum(pairs,[])
            self.assertIn(minimum,flat)
            self.assertEqual(flat,sorted(set(flat)))

    def test_mask_geometry_independently(self):
        for o in self.objects:
            with Image.open(ROOT/o["mask"]) as im:
                ys,xs = np.where(np.array(im)>0)
            self.assertEqual(len(xs),o["pixels"])
            self.assertEqual([xs.min(),ys.min(),xs.max()+1,ys.max()+1],o["rect"])
            self.assertEqual([p/d for p,d in zip(o["rect"],(W,H,W,H))],o["bbox"])
            self.assertEqual(o["all_pixels"]-o["pixels"],o["in_frame_difference"])
            self.assertEqual(o["bop_pixels_all"]-o["all_pixels"],o["outside_frame_pixels"])
        self.assertEqual(sum(o["outside_frame_pixels"]>0 for o in self.objects),4)
        self.assertEqual(sum(o["fraction"]<.1 for o in self.objects),2)
        self.assertEqual(sum(o["fraction"]==0 for o in self.objects),0)

    def test_reject_swapped_instances(self):
        a,b = self.objects[:2]
        with self.assertRaises(ValueError):
            mask_counts((ROOT/a["mask"]).read_bytes(),(ROOT/b["full_mask"]).read_bytes(),a["bop_info"])
        with self.assertRaises(ValueError):
            mask_counts((ROOT/a["mask"]).read_bytes(),(ROOT/a["full_mask"]).read_bytes(),
                        dict(a["bop_info"],px_count_visib=0))


if __name__=="__main__":
    if "--check-pixels" in sys.argv:
        sys.argv.remove("--check-pixels")
        check_previous()
    unittest.main()
