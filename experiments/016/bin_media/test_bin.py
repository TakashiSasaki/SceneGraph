"""CPU fixtures only. No server and no trained model is loaded."""
from contextlib import nullcontext,redirect_stdout
from unittest.mock import patch
from tempfile import TemporaryDirectory
import io
import sys
import unittest
import json
from pathlib import Path

import bin_probe as p
import bin_eval as e
import wisdom,armbench
from source import Image,np,digest,sha,HERE,BASE,read,obj,overlap


class CPUStub:
    environment = {"mock":True}
    calls = 0

    def predict(self,raw,query,target):
        type(self).calls += 1
        a = Image.open(io.BytesIO(raw))
        w,h = a.size
        target.write_bytes(b"synthetic only")
        rows = [dict(index=0,score=.29,xyxy=[0.,0.,w*.5,h*.5],decoded={"0.25":"box"})] if "box." in query else []
        return dict(image_sha256=digest(raw),query=query,raw_sha256=sha(target),rows=rows,width=w,height=h)


class TestMedia(unittest.TestCase):
    def test_selection_and_no_reuse(self):
        pool = [dict(index=i,min_count=i,max_count=i,pairs=i%5,max_iou=i*.01) for i in range(40)]
        chosen = wisdom.select(pool)
        self.assertEqual(list(chosen)[:4],[39,38,37,36])
        self.assertEqual(list(chosen)[-4:],[0,1,2,3])
        self.assertEqual(chosen,wisdom.select(pool[::-1]))
        self.assertRaises(ValueError,wisdom.select,pool[:11])

    def test_mask_values(self):
        out = io.BytesIO()
        Image.fromarray(np.array([[1,0,2],[0,2,1]],dtype=np.uint8)).save(out,format="PNG")
        w,h,items = wisdom.instances(out.getvalue())
        self.assertEqual((w,h),(3,2))
        self.assertEqual(items[0]["rect"],[0,0,3,2])
        self.assertEqual(items[1]["pixels"],2)
        self.assertEqual(overlap(items)["pairs"],1)

    def test_real_bindings(self):
        for tag,expected in [("wisdom",159),("armbench",46)]:
            plan = p.planning(tag)
            docs = e.after(tag,plan)
            self.assertEqual(sum(g["quantity"] for g in docs.values()),expected)
            for r in plan["sources"]:
                self.assertRaises(ValueError,p.validate,dict(r,quantity=1))
                self.assertRaises(ValueError,p.validate,dict(r,sha256="0"*64))
            self.assertTrue(all(g["objects"] for g in docs.values()))

    def test_polygon_tamper(self):
        info = dict(imageWidth=30,imageHeight=20,imagePath="toy.jpg",
                    shapes=[dict(label="Object",shape_type="polygon",points=[[5,5],[6,8],[9,5]])])
        img = dict(id=7,file_name="toy.jpg",width=30,height=20)
        ann = dict(category_id=1,iscrowd=0,image_id=7,id=12,area=6,bbox=[5,5,5,4],
                   segmentation=[[5,5,6,8,9,5,5,5]])
        objs = armbench.correspond(img,info,[ann])
        self.assertEqual(objs[0]["rect"],[5,5,10,9])
        self.assertRaises(ValueError,armbench.correspond,img,info,[dict(ann,bbox=[5,5,4,3])])
        self.assertRaises(ValueError,armbench.correspond,img,info,[dict(ann,segmentation=[[4,5,6,8,9,5,4,5]])])
        self.assertRaises(ValueError,armbench.unpack,b"wrong bytes")

    def test_quantity_and_competition(self):
        ref = [obj("a",[0,0,3,3],10,10),obj("b",[0,0,4,4],10,10)]
        doc = dict(id="f",frame_id="f:0",sha256="a",scene=7,selection="example",quantity=2,objects=ref,view="image")
        body = dict(id="f",frame_id="f:0",sha256="a",outcome="ok",count=2)
        ns = [dict(id="n1",label="item",bbox=[0.,0.,.4,.4]),dict(id="n2",label="item",bbox=[.8,.8,1.,1.])]
        m = e.score(dict(body,nodes=ns),doc)
        self.assertTrue(m["count_exact"])
        self.assertFalse(m["supported_exact"])
        self.assertEqual(m["scores"]["0.5"]["competing"],["a"])
        self.assertEqual(m["scores"]["0.5"]["pairs"][0]["object_id"],"b")
        self.assertRaises(ValueError,e.assign,ref,ns+ns,.5)
        f = e.score(dict(body,nodes=[],outcome="failed",count=None),doc)
        self.assertIsNone(e.summarize([f])["mae"])
        self.assertEqual(e.summarize([m,f])["all_instances"],4)

    def test_mock_full_pipeline(self):
        # Even the dry run uses genuine image bytes. Block references until candidates and counts are fixed.
        active = [False]
        watched = [HERE/"reference",BASE/"annotations"]
        def guard(event,args):
            if active[0] and event=="open" and isinstance(args[0],(str,Path)):
                name = Path(args[0]).absolute()
                if any(name.is_relative_to(d) for d in watched):
                    raise ValueError("reference read during recognition")
        sys.addaudithook(guard)
        tmp = HERE/".local"
        tmp.mkdir(exist_ok=True)
        try:
            active[0] = True
            for tag in p.SPECS:
                plan = p.planning(tag)
                cfg = dict(plan,sources=plan["sources"][:1],queries_total=5,fixture=True)
                with TemporaryDirectory(dir=tmp) as temp:
                    dest = Path(temp)/cfg["run"]
                    p.write(dest/"manifest.json",dict(config=cfg,config_sha256=digest(cfg),run_id=dest.name,
                                                      split="development"))
                    CPUStub.calls = 0
                    for _ in range(2):
                        with patch.object(p.r,"Detector",CPUStub),redirect_stdout(io.StringIO()):
                            p.execute(p.Journal(dest,digest(cfg)),cfg,lambda *_:nullcontext())
                    self.assertEqual(CPUStub.calls,5)
                    answers,_ = e.before(dest,cfg)
                    self.assertEqual([a["count"] for a in answers],[0,1,0])
                    next(dest.rglob("raw.npz")).write_bytes(b"altered")
                    self.assertRaises(ValueError,e.before,dest,cfg)
        finally:
            active[0] = False


if __name__=="__main__":
    unittest.main()
