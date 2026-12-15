"""CPU-only fixtures, in-memory synthetic scores, no task registration or trial writes."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from design import (HERE, GROUPS, CORE, compose, contrasts, cells, prospective, registry, rank,
                    checked_composition, ec, ee)
from factorial import publish
from reuse import inspect_run, pair_options, verify_view
from score import (differences, interactions, read_reviews, summarize, human, packet, first_view)
from sg_log import packed


def stat(hits=0,errors=0,**kwargs):
    return {**dict(hits=hits,errors=errors,pending=0,unreviewed=0,unknown=0,failed_images=0),**kwargs}


def node(i,x):
    return dict(id=str(i),uid="OQ/"+str(i),label="cup",origin="OQ",bbox=[x,.1,x+.1,.2])


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.arms = registry()
        self.rows = contrasts(self.arms)

    def test_contract(self):
        template = list(cells(self.rows,self.arms,{}))
        self.assertEqual(len(template),12)
        self.assertEqual(len({r["key"] for r in template}),12)
        self.assertTrue(all(not r["condition"] and r["state"]=="await_dev40" for r in template))
        self.assertEqual({x["group"] for x in self.rows if x["selection"]=="eligible"},set(GROUPS))
        for x in self.rows:
            if x["selection"]=="eligible":
                for field in ("base","change"):
                    code = x[field]
                    self.assertEqual(self.arms[code]["population"],"dev40")
                    self.assertFalse(code.startswith(("BUD","V","T02","X02")))
                    if x["group"]=="solo":
                        self.assertTrue(code.startswith("X") or CORE[code]["models"] in ("Q","G"))

    def test_composition(self):
        for a,b,c,action,name in [
            ("A-OQ-FQ","C-FQ","A-OQ-PQ","registered","B-JQ-PQ"),
            ("A-OQ-FQ","A-OG-FG","C-FQ","registered","C-FG"),
            ("A-OQ-FQ","C-FQ","C-VQ","derive_verify","candidate-JQ-verify"),
            ("A-OG-FG","C-TG","C-FG","new_text","candidate-JG-text"),
            ("A-OQ-FQ","C-TQ","C-VQ","conflicting_axes",""),
            ("H05-Q-D-static","H05-Q-D-recrop","H05-Q-mean-static","registered","H05-Q-mean-recrop"),
            ("A-OQD-PQ","H03-Q-plus2","H03-Q-iou95","subset_pairs","candidate-Q-plus2-iou95"),
            ("T03-Q-noD:F-agree","T03-Q-noD","T03-Q-F-agree","registered","T03-Q-withD"),
        ]:
            self.assertEqual(compose(a,b,c,self.arms)[:2],(action,name))
            self.assertEqual(compose(a,c,b,self.arms)[:2],(action,name))
        plans = list(prospective(self.rows,self.arms))
        self.assertTrue(all(x["purpose"]=="prospective_only" for x in plans))
        self.assertTrue(all(x["both"] in self.arms for x in plans if x["action"]=="registered"))

    def test_ranking(self):
        rows = [dict(group="solo",base="x",change=k,selection="eligible") for k in ("b","a","c")]
        scores = dict(x=stat(4,7),a=stat(5,1),b=stat(5,3),c=stat(4,2))
        left,right,state = rank(rows,"solo",scores)
        self.assertEqual((left["change"],right["change"],state),("a","c","ranked"))
        self.assertEqual((left["delta"],right["delta"]),(1,5))
        scores["b"]["unreviewed"] = 1
        self.assertEqual(rank(rows,"solo",scores)[1:],(None,"await_review"))
        scores["b"]["pending"] = 1
        self.assertEqual(rank(rows,"solo",scores),(None,None,"await_dev40"))

    def test_different_controls(self):
        rows = [dict(group=g,base=a,change=b,selection="eligible") for g in GROUPS
                for a,b in (("x","a"),("y","b"))]
        stats = dict(x=stat(),y=stat(1,5),a=stat(2),b=stat(1))
        out = list(cells(rows,self.arms,stats))
        self.assertTrue(all(x["state"]=="no_common_control" and not x["condition"] for x in out))

    def test_no_test_or_subset_selection(self):
        for run in ("test-v1","../../test-v1","dev40-v2"):
            with self.assertRaises(ValueError):
                inspect_run(run)
        with patch("reuse.read",return_value=dict(run_id="dev40-v1",config=dict(phase="test"))):
            with self.assertRaises(ValueError):
                inspect_run("dev40-v1")

    def test_filtered_subset(self):
        om = [node(i,x) for i,x in enumerate([0,.18,.36,.54,.72])]
        extra = [dict(node(5,.001),uid="D/5",origin="D"),dict(node(6,.85),uid="D/6",origin="D")]
        pools = {"OQ":om,"D":extra}
        merged,complete = pair_options("i",pools,{},"Q",["H03-Q-plus1","H03-Q-iou95"],(640,480))
        self.assertEqual(merged[-1]["uid"],"D/6")
        self.assertEqual(len(complete),15)
        views = [pair_options("i",pools,{},"Q",["H03-Q-plus1","H12-Q-"+p],(640,480))[1]
                 for p in ("nearest","random")]
        self.assertEqual(len(views[0]),len(views[1]))
        self.assertLess(len(views[0]),len(complete))
        self.assertEqual(pair_options("i",pools,{},"Q",["H10-Q-low","H03-Q-plus1"],(1,1)),(None,None))

    def test_exact_verification(self):
        n = [node(0,0),node(1,.4)]
        e = dict(subject_id="OQ/0",object_id="OQ/1",predicate="on")
        g = dict(nodes=n,edges=[e],failed=[])
        self.assertEqual(verify_view(g,g),[e])
        self.assertEqual(verify_view(g,dict(g,edges=[dict(e,subject_id="OQ/1",object_id="OQ/0")])),[])
        with self.assertRaises(ValueError):
            verify_view(g,dict(g,nodes=list(reversed(n))))

    def test_role_change(self):
        action,name,detail = checked_composition("three","A-OQD-FQ","A-OGD-FQ","A-OQD-FG",self.arms)
        self.assertEqual((action,name,detail),("group_change","A-OGD-FG","three->with-D"))

    @unittest.skipUnless((HERE.parent/"runs/smoke-v1/manifest.json").is_file(), "local development trial absent")
    def test_smoke_views_without_annotations(self):
        s = ee.Snapshot(inspect_run("smoke-v1"))
        s.by_id = {r["id"]:r for r in s.config["sources"]}
        # No relationship outcome is asserted. Artificial endpoints exercise schema and task coverage.
        gt = dict(id=next(iter(s.by_id)),group="probe",predicate="on",subject=node(0,0),object=node(1,.4))
        pools,det = ec.pools(s,gt,True)
        codes = {x[k] for x in self.rows if x["selection"]=="eligible" for k in ("base","change")}
        states = {c:first_view(s,gt,self.arms[c],pools,det)[0]["state"] for c in sorted(codes)}
        self.assertEqual({c for c,v in states.items() if v=="ok"},set(CORE))
        self.assertTrue(all(states[x]=="unplanned" for x in codes-set(CORE)))

    def test_human(self):
        r = dict(case_id="uid",reviewer="a",protocol=human.VERSION,time="2026-12-15T09:00:00+09:00",
                 subject="正しい",object="不明",relation="正しい")
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            path = Path(tmp)/"review.jsonl"
            path.write_bytes(packed(r)+b"\n")
            result = read_reviews([path],"a",{"uid"})
            self.assertEqual(result,{"uid":"不明"})
            x = summarize([dict(state="ok",cases=["uid","pending"])],result)
            self.assertEqual((x["unknown"],x["unreviewed"],x["errors"]),(1,1,0))
            with self.assertRaises(ValueError):
                read_reviews([path],"a",{"other"})
            with self.assertRaises(ValueError):
                read_reviews([path],"b",{"uid"})
            path.write_bytes(packed(r)+b"\n"+packed(dict(r,relation="誤り"))+b"\n")
            with self.assertRaises(ValueError):
                read_reviews([path],"a",{"uid"})
        self.assertIn("index.html",packet({},{}))

    def test_paired(self):
        units = {str(i):[dict(image="im",hit=h,errors=e,state="ok")]
                 for i,(h,e) in enumerate([(0,2),(1,3),(0,1),(1,1)])}
        m = [dict(group=g,state="registered",condition=str(i)) for g in GROUPS for i in range(4)]
        self.assertEqual([x["interaction_sum"] for x in interactions(m,units)],[0,-1]*3)
        pair = dict(group="solo",base="0",change="1")
        self.assertEqual(differences(pair,units)["error_reduction"],-1)
        units["1"][0]["errors"] = None
        self.assertIsNone(differences(pair,units)["error_reduction"])
        units["1"][0]["image"] = "other"
        with self.assertRaises(ValueError):
            differences(pair,units)

    def test_replay_guard(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            root = Path(tmp)
            publish(root,"one",{"f":b"abc"},False)
            publish(root,"one",{"f":b"abc"},True)
            with self.assertRaises(FileExistsError):
                publish(root,"one",{"f":b"new"},False)
            with self.assertRaises(ValueError):
                publish(root,"one",{"f":b"bad"},True)
            with self.assertRaises(ValueError):
                publish(root,"../outside",{},False)


if __name__=="__main__":
    unittest.main()
