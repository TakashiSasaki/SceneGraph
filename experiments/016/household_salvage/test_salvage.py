import json
import unittest
import numpy as np

import recover as rec
import assess as a


def node(i, label="cracker box", b=(100,200,600,800)):
    return dict(id="n"+str(i),kind="item",label=label,color="blue",text="cracker box",bbox=list(b))


def run(nodes,model="Q"):
    data = dict(nodes=nodes,edges=[])
    payload = dict(data=data,text=json.dumps(data),http_status=200,finish_reason="stop")
    try:
        decoded = rec.r.decode(model,data)
    except (ValueError,TypeError,KeyError,AttributeError,IndexError) as exc:
        payload["error"] = str(exc)
        outcome,strict = "invalid",[]
    else:
        payload.update(decoded)
        outcome,strict = "ok",decoded["nodes"]
    return dict(rec.reinterpret(model,outcome,payload,strict),outcome=outcome,
                condition="R1-"+model,source_ref="mock")


def sample():
    mask = np.zeros((10,10),dtype=np.uint8)
    mask[2:8,1:6] = 1
    box = [.1,.2,.6,.8]
    obj = dict(id="o",gt_id=1,obj_id=2,name="003_cracker_box",product="cracker box",category="box",
               bbox=box,full_bbox=box,visible_mask=mask,projected_mask=mask,pixels=30,all_pixels=30,fraction=1)
    return dict(frame_id="test:1",clip_id="test",scene_id=1,image_id=1,t_ms=1,objects=[obj])


class TestRules(unittest.TestCase):
    def test_complete(self):
        for nodes in ([],[node(1)]):
            row = run(nodes)
            self.assertEqual(row["outcome"],"ok")
            self.assertTrue(all(x==row["candidates"]["strict"] for x in row["candidates"].values()))

    def test_truncated_even_with_json(self):
        payload = dict(text=json.dumps(dict(nodes=[node(1)],edges=[])),http_status=200,finish_reason="length")
        self.assertFalse(any(rec.reinterpret("Q","truncated",payload,[])["candidates"].values()))
        self.assertFalse(any(rec.reinterpret("Q","invalid",payload,[])["candidates"].values()))

    def test_original_failure_guard(self):
        data = dict(nodes=[node(1),node(2,"")],edges=[])
        body = dict(data=data, text=json.dumps(data), http_status=200, finish_reason="stop",
                    error="incorrect failure")
        with self.assertRaisesRegex(ValueError,"failure changed"):
            rec.reinterpret("Q","invalid",body,[])
        with self.assertRaisesRegex(ValueError,"JSON drift"):
            rec.reinterpret("Q","invalid",dict(body,data={}),[])
        refused = rec.reinterpret("Q","invalid",dict(body,http_status=400),[])
        self.assertFalse(any(refused["candidates"].values()))

    def test_cannot_parse_prefix_or_duplicate(self):
        for text in ['{"nodes":[]','{"nodes":[],"edges":[]} x','{"nodes":[],"nodes":[],"edges":[]}',
                     '{"nodes":[],"edges":[NaN]}','{"nodes":[]}', '{"nodes":[],"edges":null}']:
            payload = dict(text=text,http_status=200,finish_reason="stop")
            self.assertEqual(rec.reinterpret("G","invalid",payload,[])["reason"],"invalid_json_or_envelope")

    def test_duplicate_id(self):
        row = run([node(1),node(1,""),node(2)])
        self.assertEqual([e["decision"] for e in row["entries"]],["duplicate_id","duplicate_id","named"])
        self.assertEqual([n["id"] for n in row["candidates"]["position"]],["n2"])

    def test_malformed(self):
        nodes = [node(1,""),node(2,b=(False,0,20,20)),node(3,b=(0,0,1001,20)),node(4,b=(5,1,5,20)),
                 node(5,b=(0,0,2)),node(6,None),dict(node(7),kind="bad"),node(8),dict(node(9),extra="bad"),
                 node(100),[],dict(node(11),bbox="0000")]
        row = run(nodes)
        self.assertEqual([n["id"] for n in row["candidates"]["named"]],["n8"])
        self.assertEqual([n["id"] for n in row["candidates"]["position"]],["n1","n8"])

    def test_axes(self):
        for m,b in (("G",[.2,.1,.8,.6]),("Q",[.1,.2,.6,.8])):
            row = run([node(1),node(2,"  ")],m)
            self.assertEqual(row["candidates"]["named"][0]["bbox"],b)
            self.assertEqual(row["candidates"]["position"][1]["bbox"],b)

    def test_blank_text_never_identifies(self):
        row = run([node(1," ")])
        self.assertEqual(row["candidates"]["strict"],[])
        self.assertEqual(row["candidates"]["named"],[])
        detail = a.evaluate_frame(row,sample(),"position")[0]
        self.assertEqual(detail["source_outcome"],"invalid")
        self.assertTrue(detail["anonymous"] and detail["diagnostic_only"])
        self.assertEqual(detail["pred_text"],"")
        self.assertFalse(detail["kind_hit"] or detail["product_hit"])

    def test_no_source_promotion(self):
        row = run([node(1),node(2,"")])
        before = rec.digest(row)
        strict,named,position = [a.evaluate_frame(row,sample(),m) for m in rec.MODES]
        self.assertEqual(before,rec.digest(row))
        self.assertEqual(strict[0]["status"],"failed")
        self.assertTrue(named[0]["product_hit"])
        for part in (strict,named,position):
            self.assertEqual(a.summarize(part)["original_failures"],1)
            self.assertTrue(all(d["source_outcome"]=="invalid" for d in part))

    def test_unassigned_categories(self):
        nodes = [node(1),node(2,""),node(3,"bottle",(800,0,900,100)),node(4,"crate",(100,200,300,800))]
        stats = a.summarize(a.evaluate_frame(run(nodes),sample(),"position"))
        self.assertEqual(stats["matched"],1)
        self.assertEqual(stats["unassigned"],3)
        self.assertEqual((stats["outside"],stats["no_mask_contact"],stats["absent_kind"]),(1,1,1))
        self.assertEqual((stats["competing"],stats["near"]),(1,1))

    def test_anonymous_displacement(self):
        row = run([node(1,b=(110,200,600,800)),node(2,"")])
        x,y = [a.evaluate_frame(row,sample(),m) for m in ("named","position")]
        pair = a.compare("named","position",x,y)
        self.assertEqual(pair["named_to_anonymous"],1)
        self.assertEqual(pair["location_both"],1)
        self.assertEqual(pair["product_loss"],1)
        self.assertEqual(pair["kind_loss"],1)

    def test_known_conflict_vs_unknown(self):
        for label,k,p in (("sugar box","right","conflict"),("bottle","conflict","unknown"),
                          ("unlisted","unknown","unknown")):
            d = a.evaluate_frame(run([node(1,label)]),sample(),"strict")[0]
            self.assertEqual((d["kind_assessment"],d["product_assessment"]),(k,p))


if __name__=="__main__":
    unittest.main()
