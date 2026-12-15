"""Replay a paired category decision with a retry and missing data. No server or real path mutation."""
from contextlib import ExitStack
from pathlib import Path
import argparse
import tempfile
import unittest
from unittest.mock import patch
import io
from PIL import Image
import bottle_check as b
import bottle_report as score


class Trial(unittest.TestCase):
    def test_decisions(self):
        self.assertEqual(score.accepted("verify","yes"),"accept")
        self.assertEqual(score.accepted("category","bottle"),"accept")
        self.assertEqual(score.accepted("category","box"),"reject")
        self.assertEqual(score.accepted("verify",None),"unknown")
        self.assertEqual(score.accepted("category","uncertain"),"unknown")
        with self.assertRaises(ValueError):
            score.accepted("category","no")

    def test_recheck(self):
        with tempfile.TemporaryDirectory() as work,ExitStack() as x:
            root=Path(work)
            folder=root/"test"
            folder.mkdir()
            for module in (b,score):
                x.enter_context(patch.object(module,"ROOT",root))
                x.enter_context(patch.object(module,"HERE",root))
            src=root/"frame.png"
            Image.new("RGB",(50,50),"green").save(src)
            items=[dict(id=str(i),proof="fake",path=src.name,original="source",box=[.05,.1,.41,.75],
                  run_id="storage-v1" if i>=22 else "box-gap-v1",image=b.sha(src),standard=(i<8)) for i in range(41)]
            cfg=dict(items=items,code={})
            fp=b.digest(cfg)
            b.write(folder/"manifest.json",dict(config=cfg,config_sha256=fp))
            x.enter_context(patch.object(b,"registered",lambda:items))
            j=b.Journal(folder,fp)
            inputs=b.expand(j,items)
            score.replay(folder,False)
            with self.assertRaises(ValueError):
                score.replay(folder,True)
            failed_once=set()
            for tid,(picture,req,mode) in inputs.items():
                def respond(dest):
                    if not failed_once:
                        failed_once.add(tid)
                        raise OSError("synthetic retry")
                    data=dict(answer="bottle" if mode=="category" else "no")
                    raw=dict(choices=[dict(finish_reason="stop",message=dict(content=b.packed(data).decode()))])
                    b.write(dest/"response.bin",raw)
                    return dict(response_sha256=b.sha(dest/"response.bin"),data=data)
                j.execute(tid,req,respond,cacheable=False)
            score.replay(folder,True)
            result=b.read(root/"measurements/test.json")
            key="carrying/standard/tight/category"
            self.assertEqual(result["first"][key]["Q/unknown"],1)
            self.assertEqual(result["selected"][key]["both/accept"],8)
            self.assertEqual(result["selected"]["storage/low/tight/verify"]["both/reject"],19)
            img=next((folder/"images").glob("*.jpg"))
            img.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError,"crop changed"):
                score.replay(folder,True)


if __name__=="__main__":
    unittest.main()
