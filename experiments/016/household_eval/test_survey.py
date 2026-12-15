"""CPU-only controls, negative cases and determinism checks."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import audit
import survey_reference as ref
import survey_score as score


def item(name, obj, box, visible=True):
    h,w = 20,20
    x,y,r,b = [round(n*20) for n in box]
    full = np.zeros((h,w),bool)
    full[y:b,x:r] = True
    mask = full.copy() if visible else np.zeros_like(full)
    g = dict(id=name,obj_id=obj,gt_id=obj-1,name=ref.NAMES[obj-1],category=ref.CATEGORIES[obj-1],
             product=ref.survey.PRODUCTS[obj-1],rect=ref.rect(mask),bbox=box if visible else None,
             fraction=float(visible),pixels=int(mask.sum()),all_pixels=int(full.sum()))
    return ref.checked_masks(g,mask,full)


def frame(objects):
    return dict(objects=objects,frame_id="z:1",image_id=1,scene_id=1,t_ms=0,clip_id="z")


def result(nodes,outcome="ok"):
    return dict(nodes=nodes,outcome=outcome,condition="R1-Q")


def node(id,box,label):
    return dict(id=id,bbox=box,label=label,text="sugar box")


class Checks(unittest.TestCase):
    def setUp(self):
        self.left = [0.,0.,.5,1.]
        self.right = [.5,0.,1.,1.]
        self.sample = frame([item("a",3,self.left),item("b",2,self.right)])

    def test_labels_never_control_the_assignment(self):
        data = result([node("x",self.left,"cracker box"),node("y",self.right,"sugar box")])
        rows = score.score(self.sample,data,[])
        self.assertEqual([x["pred_id"] for x in rows],["x","y"])
        z = score.summarize(rows)
        self.assertEqual((z["matched"],z["kind_hit"],z["multi_product_hit"]),(2,2,0))
        self.assertEqual(z["offered_kind"],0)
        self.assertEqual(z["offered_product"],0)
        self.assertTrue(all(d["same_kind_in_frame"] for d in rows))
        self.assertEqual(score.summarize(score.score(self.sample,data,["box."]))["offered_kind"],2)
        self.assertEqual(score.summarize(score.score(self.sample,data,["box."]))["offered_product"],0)

    def test_generic_vs_product(self):
        self.assertEqual(score.terms("Box"),("box",None))
        self.assertEqual(score.terms("004_sugar_box"),("box",3))
        self.assertEqual(score.terms("sugar box."),("box",3))
        self.assertEqual(score.terms("tuna fish can"),("can",6))
        self.assertEqual(score.terms("canned meat"),("can",9))
        self.assertEqual(score.terms("box of widgets"),(None,None))
        self.assertEqual(score.terms("箱"),("box",None))
        s = frame([item("x",10,self.left)])
        counts = score.summarize(score.score(s,score.oracle(s),[]))
        self.assertEqual((counts["product_hit"],counts["specific_hit"],counts["multi_eligible"]),(1,0,0))
        self.assertIsNone(counts["multi_product_per_eligible"])

    def test_hidden_failed_empty_and_repeated(self):
        s = frame([item("a",3,self.left),item("b",2,self.right,False)])
        pred = result([node("1",self.right,"cracker box"),node("2",self.left,"box"),node("3",self.left,"box")])
        z = score.summarize(score.score(s,pred,[]))
        self.assertEqual((z["visible"],z["zero"],z["matched"],z["unassigned"],z["competing"]),(1,1,1,2,1))
        bad = score.summarize(score.score(s,result([],"invalid"),[]))
        self.assertEqual((bad["failed_frames"],bad["failed_visible"],bad["eligible"]),(1,1,0))
        self.assertIsNone(bad["position_per_eligible"])
        empty = score.summarize(score.score(s,result([]),[]))
        self.assertEqual((empty["failed_frames"],empty["failed_visible"],empty["eligible"]),(0,0,1))

    def test_cardinality_and_boundaries(self):
        truth = [{"id":"l","bbox":[0,0,.6,1]},{"id":"r","bbox":[.3,0,.9,1]}]
        pred = [{"id":"p","bbox":[.1,0,.8,1]},{"id":"q","bbox":[0,0,.3,1]}]
        paired = score.assign(truth,pred)
        self.assertEqual((paired["l"]["id"],paired["r"]["id"]),("q","p"))
        ctr = np.ones((4,4),bool)
        self.assertEqual(score.mask_metrics(ctr,[.125,0,.625,1],16)["inside"],8)

    def test_invalid_data_is_rejected(self):
        bad = node("x",self.left,"box")
        for nodes in ([bad,bad],[node("x",[-.1,0,1,1],"box")],[node("x",self.left," ")]):
            with self.assertRaises(ValueError):
                score.score(self.sample,result(nodes),[])
        g = self.sample["objects"][0]
        mask = g["visible_mask"]
        for change in ({"pixels":0},{"fraction":.1},{"bbox":self.right},{"rect":[0,0,9,19]}):
            with self.assertRaises(ValueError):
                ref.checked_masks({**g,**change},mask,mask)
        with self.assertRaises(ValueError):
            ref.checked_masks(g,mask,~mask)
        with self.assertRaises(ValueError):
            audit.selected(["common","household-common-v1"])

    def test_detector_replay(self):
        condition,ident="R2-low","im"
        tid = condition+"/"+ident
        q = "box."
        data = dict(query=q,image_sha256="x",raw_sha256="hash",width=640,height=480,
                    rows=[dict(score=.25,index=3,decoded={"0.25":"box"},xyxy=[0,0,320,480])])
        nodes,trace = ref.survey.r.detector_nodes([data],threshold=.2)
        req = dict(condition=condition,threshold=.2,cap=None,inputs=["r"])
        evidence = {"D/im/0":(None,data,None,None),tid:(req,dict(trace=trace),None,None)}
        arc = SimpleNamespace(tasks={tid:dict(parent_task_ids=["D/im/0"]),
                                     "D/im/0":dict(response_artifact_id="r")},evidence=evidence.__getitem__)
        row = dict(condition=condition,id=ident,task_id=tid,sha256="x",nodes=nodes)
        audit.validate_detector(arc,row,[q])
        self.assertEqual(len(nodes),1)
        with self.assertRaises(ValueError):
            audit.validate_detector(arc,row,["can."])
        with self.assertRaises(ValueError):
            audit.validate_detector(arc,{**row,"nodes":[]},[q])

    def test_paired_table(self):
        fields = lambda r:{(d["frame_id"],d["object_id"]):d for d in score.score(self.sample,r,[])}
        left = fields(result([node("x",self.left,"sugar box")]))
        right = fields(result([node("x",self.right,"cracker box")]))
        compared = audit.paired({("common","R2-D"):left,("products","R2-D"):right})
        self.assertEqual(len(compared),4)
        self.assertTrue(all(r["only_a"]==r["only_b"]==1 and r["both"]==0 for r in compared))

    def test_common_r1_replay_and_no_description_box(self):
        raw = b"local-test-only"
        for m in "QG":
            condition = "R1-"+m
            tid = condition+"/im"
            data = dict(nodes=[dict(id="n1",label="can",kind="item",bbox=[100,200,500,700],
                                    color="",text="")],edges=[])
            decoded = ref.survey.r.decode(m,data)
            row = result(decoded["nodes"])
            row.update(condition=condition,task_id=tid)
            req = ref.survey.r.graph_request(m,raw)
            payload = dict(data=data,response_sha256="mock",**decoded)
            arc = SimpleNamespace(pred={tid:row},row=lambda ident:row,tasks={tid:dict(parent_task_ids=[])},
                                  raw=lambda ident:raw,evidence=lambda t:(req,payload,None,None))
            self.assertIs(audit.checked_row(arc,condition,"im"),row)
            with self.assertRaises(ValueError):
                audit.checked_row(arc,condition,"wrong")
            req["prompt"] = "leaked answer"
            with self.assertRaises(ValueError):
                audit.checked_row(arc,condition,"im")
        with self.assertRaises(ValueError):
            score.score(self.sample,dict(condition="R0-Q",outcome="ok",nodes=[]),[])

    def test_full_mock_panel(self):
        def mock(group,conditions,samples):
            return {c:[dict(score.oracle(sample),condition=c) for sample in samples]
                    for c in conditions}, {"run_id":"mock-"+group}
        groups = audit.selected(["all"])
        with patch.object(audit,"load",return_value=([self.sample],{"objects":2})), \
             patch.object(audit,"read_run",side_effect=mock):
            result,tables = audit.evaluate(groups,list(audit.DEFAULT))
        self.assertEqual(len(result["totals"]),15)
        self.assertEqual({row["label_source"] for row in result["totals"]},{"prompted-"+k for k in groups})
        self.assertEqual(len(tables["paired.csv"].splitlines()),1+4*(5*3+3*10))
        self.assertEqual(len(tables["correspondence.csv"].splitlines()),1+15*2)

    def test_real_masks_oracle_and_reproducibility(self):
        inputs,stats = ref.load()
        self.assertEqual((stats["masks"],stats["visible"],stats["zero"]),(240,120,0))
        self.assertEqual((stats["overlap"],stats["cropped_instances"]),(63728,4))
        with patch.object(audit,"load",return_value=(inputs,stats)):
            first,files = audit.evaluate(["truth"],["visible-control"])
            second,repeated = audit.evaluate(["truth"],["visible-control"])
            self.assertEqual((first,files),(second,repeated))
        m = first["totals"][0]
        self.assertEqual(m["covered_pixels"],stats["visible_pixels"])
        self.assertEqual(m["matched"],120)
        self.assertEqual(m["mask_other_higher"],4)
        example = next(s for s in inputs if s["frame_id"]=="y050:00000653")
        rows = score.score(example,score.oracle(example),[])
        soup = next(d for d in rows if d["object_id"]=="y050-o04")
        self.assertEqual(soup["iou"],1.)
        self.assertEqual(soup["other_mask_id"],"y050-o05")
        self.assertAlmostEqual(soup["other_mask_iou"],.5006420733)
        self.assertAlmostEqual(soup["box_mask_iou"],.0777576854)
        self.assertTrue(soup["other_higher"])


if __name__=="__main__":
    unittest.main(verbosity=2)
