"""Fixtures check the selector, its cost, the paired denominator and failure attribution."""
import itertools
import unittest
from proposals import candidates,geometry,region
from evaluate_pairs import (annotations,catalog,aggregate,evaluate,proposal_frame,CONDITIONS)
from pruning import archive,projections,tables

SIZE = (100,100)


def example():
    f = dict(frame_id="f",scene_id="s",clip_id="c",t_ms=900,session_id="T0",size=SIZE)
    world = dict(child=dict(kind="item",bbox=[.2,.2,.24,.24],parent_id="parent",relation="inside"),
                 parent=dict(kind="container",bbox=[0,0,1,1],parent_id=None,relation=None))
    return f,world


def prediction(boxes):
    return dict(frame_id="f",task_id="test",outcome="ok",nodes=[
        dict(id="n"+str(i),bbox=b,label="unseen") for i,b in enumerate(boxes)])


class GeometricTests(unittest.TestCase):
    def test_no_self_duplicate_or_quadratic_output(self):
        for n in (0,1,2,3,4,12,20,100):
            rects = [[(i%10)/10,(i//10)/10,(i%10+.9)/10,(i//10+.9)/10] for i in range(n)]
            pools,arcs,work,trace = candidates(rects,SIZE)
            self.assertEqual(work["all_pairs"],n*(n-1)//2)
            self.assertEqual(work["directions"],n*(n-1))
            self.assertEqual(len(arcs["near3"]),n*max(0,min(3,n-1)))
            self.assertEqual(pools["priority"],pools["parent3"]|pools["lr"]|pools["near3"])
            self.assertLessEqual(len(pools["priority"]),n*8)
            self.assertTrue(all(a<b for a,b in pools["priority"]))
            if n==100:
                self.assertEqual(work["all_pairs"],4950)
                self.assertLess(len(pools["priority"]),4950)
                fifth, = [r for r in trace if r["node"]==5]
                self.assertEqual(fifth["right"],[6])
                self.assertEqual(fifth["left"],[4])

    def test_invalid_rectangles(self):
        for b in ([-1,0,1,1],[.2,.3,.2,.8],[0,0,.8,float("nan")]):
            with self.assertRaises(ValueError):
                candidates([b],SIZE)

    def test_overlap_support_and_row(self):
        c = region([.2,.1,.4,.3],SIZE)
        self.assertEqual(geometry(c,region([0,0,.7,.5],SIZE))[1][0],0)
        self.assertEqual(geometry(c,region([.1,.32,.8,.33],SIZE))[1][0],1)
        self.assertIsNone(geometry(c,region([.1,.35,.8,.5],SIZE))[1])
        self.assertEqual(geometry(c,region([.5,.1,.6,.25],SIZE))[2][0],"right")
        self.assertIsNone(geometry(c,region([.5,.7,.6,.85],SIZE))[2])

    def test_parent_cutoff_not_detection_failure(self):
        f,g = example()
        boxes = [g["child"]["bbox"],g["parent"]["bbox"]]
        boxes.extend([[.2-i*.01,.2-i*.01,.24+i*.05,.24+i*.05] for i in range(1,6)])
        r = proposal_frame(f,g,prediction(boxes))
        edge, = r["edges"]
        self.assertEqual(edge["stage"],"available")
        self.assertEqual(edge["parent_stage"],"parent_rank_over_3")
        self.assertEqual(edge["priority_stage"],"pruned")
        self.assertEqual(aggregate([r])["links"]["all"]["via_pruned"],1)

    def test_permutation_stability(self):
        f,g = example()
        rects = [g["child"]["bbox"],g["parent"]["bbox"],[.5,.6,.8,.7],[.6,.75,.7,.9],[0,.5,.02,.99]]
        def normalized(order):
            boxes = [rects[i] for i in order]
            pools = candidates(boxes,SIZE)[0]
            return {key:{tuple(sorted((order[x],order[y]))) for x,y in v} for key,v in pools.items()}
        base = normalized(list(range(len(rects))))
        for order in itertools.permutations(range(len(rects))):
            self.assertEqual(normalized(order),base)

    def test_misses_and_blindness(self):
        f,g = example()
        for keys,expected in (([],"both_missing"),(["parent"],"child_missing"),(["child"],"parent_missing"),
                              (["child","parent"],"available")):
            p = prediction([g[k]["bbox"] for k in keys])
            r = proposal_frame(f,g,p)
            self.assertEqual(r["edges"][0]["stage"],expected)
            self.assertEqual(aggregate([r])["links"]["all"]["via_pruned"],0)
            p["edges"] = [dict(subject_id="n0",object_id="n1",predicate="inside")]
            for node in p["nodes"]:
                node.update(label="changed",kind="area",score=0)
            self.assertEqual(proposal_frame(f,g,p),r)
        self.assertNotEqual(proposal_frame(f,g,prediction([]))["cost"],proposal_frame(f,g)["cost"])

    def test_mismatched_input(self):
        f,g = example()
        for key,value in (("outcome","failed"),("frame_id","future")):
            with self.assertRaises(ValueError):
                proposal_frame(f,g,dict(prediction([]),**{key:value}))
        for name,key in (("other","0"*16),("synthetic-pilot-v1","../bad")):
            with self.assertRaises(ValueError):
                archive(name,key)


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        frames,_ = catalog()
        truth = annotations(frames)
        complete = set(truth)
        raw = {c:{} for c in CONDITIONS}
        key = frames[0]["frame_id"]
        raw["R1-Q"][key] = dict(prediction([]),frame_id=key)
        raw["R1-G"][key] = dict(frame_id=key,outcome="truncated")
        raw["R0-Q"][key] = dict(frame_id=key,outcome="ok",text="a large box")
        cls.data,cls.records = evaluate(frames,complete,raw,truth)

    def test_photo_panels(self):
        base = self.data["geometry"]["geometry/pilot8"]
        self.assertEqual(base["costs"]["all"]["frames"],8)
        self.assertEqual(base["links"]["all"]["required"],240)
        self.assertEqual(base["areas"]["small"]["regions"],29)
        self.assertEqual(base["areas"]["dense"]["items"],30)
        self.assertEqual(base["links"]["item_zone/small"]["available"],164)
        self.assertEqual(base["links"]["item_depth/5"]["required"],12)
        self.assertEqual(base["costs"]["frame/small"]["frames"],4)
        self.assertEqual(base["costs"]["frame/dense"]["frames"],4)
        self.assertEqual(self.data["geometry"]["geometry/fixed16"]["costs"]["all"]["frames"],16)
        self.assertEqual(self.data["geometry"]["geometry/all288"]["costs"]["phase/T1"]["item_refs"],0)

    def test_incomplete_and_failed_exports(self):
        q = self.data["models"]["R1-Q"]
        self.assertEqual(q["eligible"],1)
        self.assertEqual(q["empty"],1)
        self.assertEqual(q["outcomes"]["pending"],287)
        self.assertEqual(q["same_frames_geometry"]["costs"]["all"]["frames"],1)
        self.assertEqual(self.data["models"]["R1-G"]["eligible"],0)
        self.assertTrue(self.data["models"]["R0-Q"]["unsupported"])
        self.assertEqual(self.data["models"]["R2-D"]["outcomes"]["pending"],288)
        self.assertEqual(len(tables(self.data)),3)
        self.assertEqual(len(projections(self.records)),2)


if __name__=="__main__":
    unittest.main()
