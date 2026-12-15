"""No GPU. Tests requiring the saved index skip only during the initial frame scan."""
import copy
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from collections import Counter

import scan_inputs as worker
import frame_catalog as catalog
import replay_inputs as replay


class Worker(unittest.TestCase):
    def test_native_png(self):
        self.assertEqual(os.environ["OPENBLAS_NUM_THREADS"],"1")
        self.assertEqual(os.environ["OMP_NUM_THREADS"],"1")
        for w,h in ((1,1),(27,71),(640,480),(1920,1200)):
            pix=(bytes(range(256))*((3*w*h+255)//256))[:3*w*h]
            data=worker.png(pix,(w,h))
            ref=dict(size=[w,h],rgb_sha256=worker.hash_bytes(pix),frame_id="control")
            worker.check_png(data,ref)
            self.assertEqual(data,worker.png(pix,(w,h)))
        with self.assertRaises(ValueError):
            worker.png(b"a",(1,2))

    def test_cached_scheme(self):
        img=worker.Image.new("RGB",(29,73),(4,5,6))
        for dataset,source,level in [("tum","K2",6),("ego","K2",1),("ego","gap",1)]:
            buf=io.BytesIO()
            img.save(buf,format="PNG",compress_level=level)
            row=dict(rgb_sha256=worker.hash_bytes(img.tobytes()),size=list(img.size),frame_id="x",
                     storage=source,dataset=dataset)
            self.assertEqual(replay.rebuild(img,row),buf.getvalue())
            with self.assertRaises(ValueError):
                replay.rebuild(img,dict(row,rgb_sha256="bad"))

    def test_thread_guard_and_recovery(self):
        clip=dict(kind="video",offset_ms=0,clip_id="test")
        ctx=type("Codec",(),{"thread_count":0})()
        container=type("Video",(),{"streams":type("Streams",(),{"video":[type("One",(),{"codec_context":ctx})()]})()})()
        def source(*args):
            original=worker.av.open("unused")
            yield original.streams.video[0].codec_context.thread_count
        with patch.object(worker,"ORIGINAL",source),patch.object(worker.av,"open",return_value=container) as op:
            seq=worker.single_decode(None,clip)
            self.assertEqual(next(seq),1)
            self.assertIs(worker.av.open,op)
            seq.close()

    def test_tampered_timestamp(self):
        def decode(root,clip,through):
            yield 0,5,None,{}
        row=dict(t_ms=0,clip_id="control",frame_id="control:00000000")
        with patch.object(replay,"single_decode",decode),self.assertRaisesRegex(ValueError,"clock changed"):
            list(replay.regenerated({"clip_id":"control"},{0:row}))

    def test_recover_unsorted_missing_inputs(self):
        bodies=[b"abc",b"def",b"ghi"]
        rows=[dict(frame_id=f"test:{i:08d}",clip_id="test",number=i,offset_ms=0,t_ms=i,path=None,
                   bytes=len(data),sha256=worker.hash_bytes(data)) for i,data in enumerate(bodies)]
        def restore(clip,wanted,pixels):
            self.assertEqual(set(wanted),{0,1,2})
            yield from enumerate(bodies)
        with patch.object(replay,"regenerated",restore):
            pairs=list(replay.packets({},rows[::-1]))
        self.assertEqual([b for _,b in pairs],bodies[::-1])
        self.assertTrue(all(r["path"] is None for r,_ in pairs))
        with self.assertRaisesRegex(ValueError,"content mismatch"):
            replay.validated(b"xxx",rows[0])

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory(dir=worker.HERE) as tmp:
            path=Path(tmp)/"metadata.json"
            worker.write_once(path,b"{}")
            with self.assertRaises(ValueError):
                worker.write_once(path,b"changed")
            self.assertEqual(path.read_bytes(),b"{}")


@unittest.skipUnless((catalog.OUT/"lock.json").is_file(),"initial scan not yet sealed")
class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta,cls.table=catalog.read_catalog()

    def test_catalog_totals(self):
        expected={"K0":(566,566),"K1":(1638,1638),"K1_equal":(1638,275),
                  "K2":(2100,2100),"K3":(16862,2610),"K4":(2100,2100)}
        for method,(n,saved) in expected.items():
            group=[r for r in self.table if method in r["selected"]]
            self.assertEqual((len(group),sum(bool(r["path"]) for r in group)),(n,saved))
        self.assertEqual(Counter(r["storage"] for r in self.table),dict(stream=14252,K2=2100,gap=510))

    def test_wrong_order_and_pts_rejected(self):
        group=[r for r in self.table if r["clip_id"]=="ego_7115c084e3af"]
        catalog.check_group(group)
        for field in ("k4_order","t_ms","pts"):
            wrong=copy.deepcopy(group)
            wrong[0][field]+=1
            with self.assertRaises(ValueError):
                catalog.check_group(wrong)
        self.assertEqual(len(group),570)
        self.assertFalse(any(x["storage"]=="stream" for x in group))

    def test_control_receipt(self):
        proof=json.loads((catalog.OUT/"replay.json").read_bytes())
        self.assertEqual(proof["samples"],{"K2":14,"gap":1,"stream":13})
        self.assertEqual(proof["catalog"],worker.frames.digest(catalog.OUT/"lock.json"))
        self.assertEqual(proof["code"],worker.frames.digest(worker.HERE/"replay_controls.py"))
        for ds in worker.DATASETS:
            actual=[r for r in self.table if r["dataset"]==ds and "K2" in r["selected"]]
            self.assertEqual(proof["K4"][ds]["restored_digest"],
                             worker.hash_bytes(worker.encode([r["sha256"] for r in actual])))
            self.assertNotEqual(proof["K4"][ds]["presented_digest"],proof["K4"][ds]["restored_digest"])


if __name__=="__main__":
    unittest.main()
