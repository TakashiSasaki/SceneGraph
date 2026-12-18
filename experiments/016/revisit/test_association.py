import unittest
from track_infer import infer, restore, check_plan, MODES


def toy(colors, locations=None, near=False):
    frames=[]
    visits={}
    for i,color in enumerate(colors):
        for j in range(2 if near else 1):
            frame_id="f"+str(i)+"-"+str(j)
            visits[frame_id]=i
            t=i*60000+700*j
            x=locations[i] if locations else .2
            nodes=[] if color is None else [dict(uid=frame_id+".n",clip="c",t=t,frame=frame_id,key="n",
                  label="cup",kind="item",text="",parent=None,rgb=[color]*48,bbox=[x,.1,x+.2,.8])]
            frames.append(dict(frame_id=frame_id,t_ms=t,clip_id="c",nodes=nodes))
    return frames,visits


class TestAssociation(unittest.TestCase):
    def test_plan(self):
        plan=check_plan()
        self.assertEqual(len(plan["conditions"]),54)
        self.assertEqual(len(plan["tasks"]),1296)
        self.assertEqual(sum(len(s["all"]) for s in plan["selections"].values()),160)

    def test_no_views(self):
        data=infer(*toy([None,None]))
        self.assertTrue(all(not v["tracks"] and not v["links"] for v in data.values()))

    def test_unchanged(self):
        for near in (False,True):
            data=infer(*toy([112,112,112],near=near))
            self.assertEqual(len(data["independent"]["links"]),0)
            self.assertEqual(len(data["position"]["links"]),3 if near else 0)
            for m in MODES[3:]:
                self.assertEqual(len(set(data[m]["tracks"].values())),1)

    def test_same_position_different_color(self):
        data=infer(*toy([10,160]))
        self.assertEqual(len(data["long_position"]["links"]),1)
        self.assertEqual(len(data["long_rgb"]["links"]),1)
        self.assertEqual(len(data["reject_gap"]["links"]),1)
        self.assertEqual(len(data["reject_rgb"]["links"]),0)
        self.assertEqual(len(data["reject_either"]["links"]),0)
        self.assertTrue(data["reject_rgb"]["removed"][0]["weak_rgb"])

    def test_missed_visit(self):
        data=infer(*toy([15,None,15,15],near=True))
        self.assertEqual(len(data["long_position"]["links"]),5)
        self.assertEqual(len(data["reject_gap"]["links"]),4)
        self.assertEqual(len(data["reject_rgb"]["links"]),5)
        self.assertEqual(len(set(data["reject_either"]["tracks"].values())),2)
        self.assertEqual(data["reject_gap"]["removed"][0]["skipped"],1)

    def test_motion(self):
        data=infer(*toy([26,27],[.1,.7]))
        self.assertEqual(len(data["long_position"]["links"]),0)
        self.assertEqual(len(data["long_reid"]["links"]),1)

    def test_assessment(self):
        from track_score import identity, metrics
        def make_frame(fid,key):
            return dict(meta={"frame_id":fid},objects={key:dict(pixels=50,typed=True,typed_node="n")})
        a,b=make_frame("t0","old"),make_frame("t1","new")
        def assess(key="new",uid="t1.n",assigned=True):
            actual={"t1.n":key}
            if assigned:
                actual["t1.m"]="other"
            f=b if key=="new" else make_frame("t1",key)
            return identity(a,f,"old",key,"typed",{"tracks":{"t0.n":"tid"}},actual,
                            {"t1":{"tid":uid}})
        self.assertEqual(assess()["status"],"replacement")
        self.assertEqual(assess(key="old")["status"],"correct")
        self.assertEqual(assess(uid=None)["status"],"no_link")
        self.assertEqual(assess(uid="t1.m")["status"],"wrong")
        self.assertEqual(assess(uid="t1.m",assigned=False)["status"],"unassigned")
        self.assertEqual(metrics(assess())["both"],1)
        b["objects"]["new"]["pixels"]=0
        b["objects"]["new"]["typed"]=False
        self.assertEqual(assess()["status"],"unseen")

    def test_reject_bad_time_or_branches(self):
        nodes={"a":{"t":0},"b":{"t":1},"c":{"t":2}}
        for links in [[("b","a")],[("a","b"),("a","c")],[("a","c"),("b","c")],[("a","x")]]:
            with self.assertRaises(ValueError):
                restore(nodes,links)


if __name__=="__main__":
    unittest.main()
