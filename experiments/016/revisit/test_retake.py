import unittest
from unittest.mock import patch
from retake_metrics import match, counts, prior_region, common, changes, views, size
from retake_evidence import requested
import detect


def truth(key, category="can", parent="box", bbox=(.2,.2,.5,.5)):
    return dict(id=key, category=category, role="container" if key=="box" else "item",
                pixels=250 if bbox else 0, bbox=bbox, parent=parent, relation="inside")


def pred(objects, edge=True):
    nodes = [dict(id=k,label=o["category"],bbox=o["bbox"]) for k,o in objects.items() if o["pixels"]]
    edges = [dict(subject_id="focus",predicate="inside",object_id="box")] if edge else []
    return dict(nodes=nodes,edges=edges)


class TestRetake(unittest.TestCase):
    def setUp(self):
        self.inv = {"focus":truth("focus"),"box":truth("box","box","room",(.05,.05,.90,.90))}
        self.graph = pred(self.inv)
        self.ok = match(self.inv,self.graph)

    def test_perfect(self):
        self.assertEqual(sum(g["typed"] for g in self.ok.values()),2)
        self.assertEqual(sum(counts(g)["direct"] for g in self.ok.values()),1)
        self.assertFalse(self.ok["box"]["pair"])

    def test_parent_label_changed(self):
        self.graph["nodes"][1]["label"]="cup"
        r = match(self.inv,self.graph)
        self.assertTrue(r["box"]["pos"] and r["focus"]["pair"])
        self.assertFalse(r["box"]["typed"] or r["focus"]["link"])

    def test_wrong_direction_or_predicate(self):
        for a,p,b in (("box","inside","focus"),("focus","on","box")):
            self.graph["edges"]=[dict(subject_id=a,predicate=p,object_id=b)]
            self.assertFalse(match(self.inv,self.graph)["focus"]["link"])

    def test_dangling_or_duplicate(self):
        self.graph["edges"]*=2
        with self.assertRaises(ValueError):
            match(self.inv,self.graph)
        self.graph["edges"]=self.graph["edges"][:1]
        self.graph["nodes"].pop()
        with self.assertRaises(ValueError):
            match(self.inv,self.graph)

    def test_one_to_one(self):
        self.inv["twin"]=truth("twin")
        self.assertEqual(sum(g["typed"] for g in match(self.inv,self.graph).values()),2)

    def test_visibility(self):
        self.inv["focus"]=truth("focus",bbox=None)
        hidden=match(self.inv,self.graph)
        stat=common(self.ok["focus"],hidden["focus"])
        self.assertEqual((stat["disappears"], stat["typed_loss"]),(1,0))
        self.assertEqual(dict(views(hidden,self.ok))["item"]["new_visible_typed"],1)
        self.assertEqual([size(n) for n in (0,1,63,64,1023,1024)],
                         ["hidden","1-63","1-63","64-1023","64-1023","1024+"])

    def test_recovered_on_new_view(self):
        skipped=match(self.inv,dict(nodes=[],edges=[]))
        s=dict(views(skipped,self.ok))["item"]
        self.assertEqual((s["joint"],s["typed_gain"],s["new_visible_typed"]),(1,1,0))
        self.assertEqual(common(self.ok["focus"],skipped["focus"])["typed_loss"],1)

    def test_removed_not_new(self):
        after={"box":self.ok["box"]}
        rows=list(changes(self.ok,after,dict(visit="removed",changed=["focus"]),self.graph["nodes"]))
        taken,=[r for r in rows if r["action"]=="taken"]
        self.assertEqual(taken["counts"]["no_visible_same_type_support"],1)
        self.assertNotIn("joint",taken["counts"])

    def test_replacement(self):
        after={"box":self.inv["box"],"replacement":truth("replacement")}
        new=pred(after,False)
        rows=list(changes(self.ok,match(after,new),dict(visit="new",changed=["focus","replacement"]),
                          new["nodes"]))
        old,=[r for r in rows if r["action"]=="old_at_replacement"]
        added,=[r for r in rows if r["action"]=="added"]
        self.assertEqual(old["prior"]["reason"],"other")
        self.assertEqual(added["counts"]["added_typed"],1)
        self.assertNotIn("typed_both",old["counts"])

    def test_old_region_support(self):
        self.assertEqual(prior_region(self.ok["focus"],self.ok,self.graph["nodes"])["reason"],"self")
        self.assertFalse(prior_region(truth("focus",bbox=None),self.ok,self.graph["nodes"])["eligible"])
        self.assertFalse(prior_region(self.ok["focus"],{},[dict(id="n",label="box",bbox=self.inv["focus"]["bbox"])])["hits"])

    def test_wrong_transition(self):
        with self.assertRaises(ValueError):
            list(changes(self.ok,self.ok,dict(visit="new",changed=["focus"]),[]))

    def test_complete_tables(self):
        from collections import Counter, defaultdict
        import retake_score as ev
        from changes import PHASES
        bins={name:defaultdict(Counter) for name in ("frames","breakdown","changes","views")}
        saved={}
        for i in range(8):
            for v,phases in enumerate(PHASES):
                for visit in phases:
                    for view in (0,1):
                        delta={"removed":["focus"],"new":["focus","replacement"]}.get(visit,[])
                        m=dict(clip_id=str((i,v)),scene=i,view=view,visit=visit,changed=delta)
                        inv=dict(self.inv)
                        if visit in ("removed","new"):
                            inv.pop("focus")
                        if visit=="new":
                            inv["replacement"]=truth("replacement")
                        for c in detect.D:
                            p=dict(pred(inv,False),condition=c)
                            matched=match(inv,p)
                            ev.aggregate(bins,m,matched,p)
                            ev.contrast(bins,saved,m,matched,p)
        ev.check_tables(bins)
        self.assertEqual(len(saved),640)
        f=bins["frames"][detect.D[0],"all","all","all","all"]
        self.assertEqual((f["typed"],f["visible"],f["present"]),(304,304,304))
        f["typed"]-=1
        with self.assertRaises(ValueError):
            ev.check_tables(bins)

    def test_schedule(self):
        p=[dict(id=str(i),sha256=str(i)*2) for i in range(160)]
        rows=list(requested(p))
        self.assertEqual(len({r["task_id"] for r in rows}),1440)
        self.assertEqual(sum(r["stage"]=="detection" for r in rows),800)
        self.assertTrue(all(len(r["parent_task_ids"])==5 for r in rows if r["stage"]=="record"))

    def test_no_label_leakage(self):
        frame=dict(id="a",clip_id="c",frame_id="f",t_ms=0,visit="repeat")
        img=detect.FOLDER/"a.png"
        public=dict(id="a",clip_id="c",frame_id="f",t_ms=0,time_s=0.,sha256="xy",
                    path=img.relative_to(detect.r.ROOT).as_posix())
        with patch.object(detect,"sha",return_value="xy"):
            detect.input_check(public,frame)
            for key in ("inventory","visit","answer","scene","parent","changed"):
                with self.assertRaises(ValueError):
                    detect.input_check(dict(public,**{key:"x"}),frame)
            with self.assertRaises(ValueError):
                detect.input_check(dict(public,sha256="zzz"),frame)


if __name__=="__main__":
    unittest.main()
