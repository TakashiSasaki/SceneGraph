"""CPU-only tests: synthetic observations, actual input timing and optional archive replay."""
import unittest

import numpy as np

import assess
import associate as link
import metrics
import predict


def node(name,x,label="tin",color=130):
    return dict(id=name,bbox=[x,0,x+.2,.4],label=label,rgb=[color]*48)


def frame(clock):
    return dict(clip_id="v",frame_id="v:"+str(clock),t_ms=clock)


def per_object(fid,oid,node,ref=None,rival=False):
    got = bool(node)
    return dict(frame_id=fid,object_id=oid,visible_pixels=1,pred_id=node["id"] if got else None,
                gt_bbox=ref or node["bbox"],pred_bbox=node["bbox"] if got else None,
                pred_label=node["label"] if got else None,other_higher=rival,other_equal=False,
                kind_hit=got,product_hit=False,eligible=True,status="matched" if got else "missed")


class Tests(unittest.TestCase):
    def test_time_guards(self):
        plan,attempts = link.schedules([frame(t) for t in (1,34,12001,12034,31500,31533)])
        self.assertEqual(len(plan["adjacent"]),3)
        self.assertEqual(len(plan["stride2"]),2)
        self.assertEqual([a["accepted"] for a in attempts],[True,False])
        self.assertEqual(plan["target15"],[["v:1","v:12001"]])
        for bad in ([frame(1),frame(1)],[frame(1),dict(frame(33),clip_id="different")],
                    [frame(33),frame(1)],[frame(1),frame(42)]):
            with self.assertRaises(ValueError):
                link.schedules(bad)

    def test_shift_and_degenerate_case(self):
        rng = np.random.default_rng(3)
        image = rng.normal(size=(120,160))
        move = link.shift(image,np.roll(image,(-3,16),(0,1)))
        self.assertTrue(move["trusted"])
        self.assertEqual((move["x"],move["y"]),(.1,-.025))
        self.assertFalse(link.shift(image*0,image*0)["trusted"])
        a,b = [node("x",0)], [node("y",.1)]
        pairs = link.features(a,b,move)
        self.assertFalse(link.match(pairs,"position","same"))
        self.assertTrue(link.match(pairs,"camera_shift","same"))

    def test_label_and_appearance(self):
        p = link.features([node("a",0)],[node("b",0,"ＢＯＸ")],dict(trusted=False))
        self.assertTrue(link.match(p,"position","any"))
        self.assertFalse(link.match(p,"position","same"))
        self.assertEqual(link.norm("ＢＯＸ "), "box")
        q = link.features([node("a",0)],[node("b",.6)],dict(trusted=False))
        self.assertTrue(link.match(q,"appearance","same"))
        self.assertFalse(link.match(q,"camera_shift","same"))

    def test_one_to_one(self):
        pairs = [dict(a=a,b=b,same=True,iou=v) for a,b,v in
                 [("a","x",1.),("a","y",.5),("b","x",.5)]]
        p = link.match(pairs,"position","same")
        self.assertEqual({(e["a"],e["b"]) for e in p},{("a","y"),("b","x")})
        self.assertEqual(link.match(pairs[::-1],"position","same"),p)
        with self.assertRaises(ValueError):
            link.link_chain(["a","b"],{"a":[node("1",0)],"b":[node("2",0)]},
                            {("a","b"):[dict(a="1",b="2")]*2})

    def test_switch_missing_and_unmatched(self):
        a,b = node("a",0),node("b",.5)
        first,second = [a,b,node("dup1",.3)],[a,b,node("dup2",.3)]
        gt = [per_object("f","1",a),per_object("f","2",b),
              per_object("g","2",a),per_object("g","1",b)]
        for fid,part in zip(["f","g"],[first,second]):
            n = part[2]
            gt.append(dict(frame_id=fid,pred_id=n["id"],pred_label=n["label"],
                           pred_bbox=n["bbox"],status="unassigned"))
        nodes = {"f":first,"g":second}
        index,owners = metrics.indexes(gt,nodes)
        edges = {("f","g"):[dict(a=x["id"],b=y["id"]) for x,y in zip(first,second)]}
        pairs,rows,chains = metrics.measure(["f","g"],nodes,edges,index,owners,{("f","g"):{"band":"under5","dt_ms":33}})
        z = metrics.summarize(pairs,chains)
        self.assertEqual((z["both"],z["wrong_identity"],z["unresolved"],z["same_identity"]),(2,2,1,0))
        self.assertEqual((z["fully_seen"],z["unbroken"],z["fragmented"]),(2,0,2))
        self.assertTrue(all(r["object_id"]!=r["forward_object"] for r in rows))
        self.assertEqual(metrics.longest_chain([None,"a","a",None,"b",None]),2)
        self.assertEqual(metrics.longest_chain([None,None]),0)
        self.assertIsNone(metrics.sampled_span([None,None],[0,50]))
        self.assertEqual(metrics.sampled_span(["a",None,"a","a"],[0,50,5000,5033]),33)
        with self.assertRaises(ValueError):
            metrics.indexes(gt[:-1],nodes)

    def test_failure_gap_and_mask_rival(self):
        a = node("a",0)
        nodes = {"p":[a],"q":[a],"r":[],"s":[a]}
        data = [per_object(f,"1",a if f!="r" else None,ref=a["bbox"],rival=f=="q") for f in nodes]
        data[2].update(status="failed",eligible=False)
        index,owners = metrics.indexes(data,nodes)
        edges = {("p","q"):[dict(a="a",b="a")],("q","r"):[],("r","s"):[]}
        pairs,_,chains = metrics.measure(list(nodes),nodes,edges,index,owners,{k:dict(band="under5",dt_ms=33) for k in edges})
        z = metrics.summarize(pairs,chains)
        self.assertEqual((z["opportunities"],z["both"],z["same_identity"],z["robust_same"]),(3,1,1,0))
        self.assertEqual((z["failed_pairs"],z["source_only"],z["target_only"]),(2,1,1))
        self.assertIsNone(z["robust_conditional"])
        self.assertEqual(z["mean_longest"],2)

    def test_rotation(self):
        one = {"camera":{"cam_R_w2c":np.eye(3).tolist()}}
        two = {"camera":{"cam_R_w2c":[0,1,0,-1,0,0,0,0,1]}}
        self.assertAlmostEqual(metrics.rotation(one,two),90)
        with self.assertRaises(ValueError):
            metrics.rotation(one,{"camera":{"cam_R_w2c":[0.]*9}})

    def test_blind_stage_actual_timing_toy_predictions(self):
        plan,_ = predict.layout(predict.survey.sources())
        self.assertEqual({k:sum(len(s)-1 for s in v) for k,v in plan["schedules"].items()},
                         dict(adjacent=12,stride2=18,target15=4,chronological=21))
        self.assertEqual(sum(t["accepted"] for t in plan["attempts"]),4)
        self.assertEqual(len(plan["attempts"]),9)
        self.assertFalse({"objects","pose","cam_R_w2c","mask"} & set(plan["frames"][0]))
        ids = [s["frame_id"] for s in plan["frames"]]
        nodes = {f:[node("x",.2,("tin" if i%2 else "can"))] for i,f in enumerate(ids)}
        links = [dict(group="mock",condition="fixture",**r) for r in predict.associate(plan,nodes)]
        obs = [dict(group="mock",condition="fixture",frame=f,nodes=ns) for f,ns in nodes.items()]
        meta = dict(groups=["mock"],conditions=["fixture"])
        # Introduce IDs and poses only after the links have been fixed.
        truth = {s["frame_id"]:dict(s,camera=dict(cam_R_w2c=np.eye(3))) for s in plan["frames"]}
        refs = {("mock","fixture"):[per_object(f,"x",ns[0]) for f,ns in nodes.items()]}
        scored = assess.scores(meta,plan,obs,links,refs,truth)
        self.assertEqual(len(scored["totals"]),24)
        baseline = {r["label"]:r for r in scored["totals"] if r["method"]=="position"
                    and r["cadence"]=="adjacent"}
        self.assertEqual(baseline["same"]["same_identity"],0)
        self.assertEqual(baseline["any"]["same_identity"],12)
        changes = next(r for r in scored["label_deltas"] if r["method"]=="position" and r["cadence"]=="adjacent")
        self.assertEqual(changes["any_only_label_changed"],12)
        self.assertEqual(predict.compressed(scored["transitions"]),
                         predict.compressed(assess.scores(meta,plan,obs,links,refs,truth)["transitions"]))


if __name__=="__main__":
    unittest.main(verbosity=2)
