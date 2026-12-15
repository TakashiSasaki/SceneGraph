"""Small CPU fixtures. No scene files, survey questions or model calls."""
import unittest
import paired
import predict as p
import assess as a


def frame(t, boxes, clip="clip"):
    fid = str(t)
    nodes = []
    for i,box in enumerate(boxes):
        key = str(i)
        nodes.append(dict(uid=fid+"."+key, key=key, bbox=box, label="box", kind="container",
                          t=t, clip=clip, frame=fid, text="", parent=None, rgb=[100]*48))
    return dict(clip_id=clip, frame_id=fid, t_ms=t, nodes=nodes)


def point(t, event, pixels=30, x=0, parent="one", closed=False, index=1):
    return dict(frame=str(t), t=t, event=event, pixels=pixels, xyz=[x,0,0], anchor_shape=["box"],
                parent=parent, closed_by=["lid"] if closed else [], outcome="ok", mask_index=index,
                category="box", role="container", support=20 if event else None, alternatives=1)


A = [.01,.01,.20,.19]
B = [.71,.51,.98,.85]


class PredictionTests(unittest.TestCase):
    def test_time_windows_and_motion(self):
        frames = [frame(0,[A]),frame(700,[A]),frame(60000,[B]),frame(60700,[B])]
        sols = p.predict(frames)
        self.assertEqual(len(sols["independent"]["links"]),0)
        self.assertEqual(len(sols["position"]["links"]),2)
        self.assertEqual(len(sols["long_position"]["links"]),2)
        self.assertEqual(len(sols["long_reid"]["links"]),3)
        self.assertEqual(sols["long_reid"]["joins"][0]["elapsed_ms"],59300)

    def test_one_to_one_across_gap(self):
        frames = [frame(0,[A]),frame(60000,[A,A])]
        s = p.predict(frames)["long_position"]
        self.assertEqual(s["links"], [["0.0","60000.0"]])
        self.assertEqual(len(set(s["tracks"].values())),2)

    def test_no_annotations_or_other_clips(self):
        frames = [frame(0,[A]),frame(60000,[A])]
        original = p.predict(frames)
        for f in frames:
            f.update(phase=1, question="unused", inventory=["unused"], view=0)
        self.assertEqual(p.predict(frames), original)
        frames[0]["nodes"][0]["text"] = "hint"
        with self.assertRaises(ValueError):
            p.predict(frames)
        with self.assertRaises(ValueError):
            p.predict([frame(0,[A]),frame(100,[A],"other")])
        with self.assertRaises(ValueError):
            p.predict([frame(0,[A]),frame(0,[B])])

    def test_label_change_and_missing_frame(self):
        frames = [frame(0,[A]),frame(700,[]),frame(60000,[A])]
        frames[-1]["nodes"][0]["label"] = "book"
        self.assertFalse(any(v["links"] for v in p.predict(frames).values()))


class EvaluationTests(unittest.TestCase):
    def test_hidden_move_and_reappearance(self):
        frames = [frame(0,[A]),frame(60000,[]),frame(120000,[A])]
        rows = [point(0,"0.0"),point(60000,None,0,1,closed=True),point(120000,"120000.0",parent="two",index=9)]
        truth = a.bind("clip",frames,[{"id":r} for r in rows])
        ceiling = a.ceilings(truth)
        self.assertEqual(ceiling["storage"]["moves_observed_or_hidden"],2)
        self.assertEqual(ceiling["container"]["closed_hidden"],1)
        for tag in ("all","long","moved","out_and_back","closed_gap","parent_changed","reappeared"):
            self.assertEqual(ceiling["container/"+tag]["matched"],1)
        self.assertEqual(set(truth["mapping"].values()), {"clip/id"})
        base = p.predict(frames)
        local = a.evaluate_links(truth,base["position"])[0]
        self.assertEqual(local["storage"]["split_ids"],1)
        self.assertEqual(local["storage/closed_gap"]["split"],1)
        restored = a.evaluate_links(truth,base["long_rgb"])[0]
        self.assertEqual(restored["storage/closed_gap"]["retained"],1)

    def test_same_identity_mixed_track(self):
        frames = [frame(0,[A]),frame(700,[A]),frame(60000,[A])]
        rows = [{"one":point(0,"0.0"),"two":point(0,None)},
                {"one":point(700,"700.0"),"two":point(700,None)},
                {"one":point(60000,None),"two":point(60000,"60000.0")}]
        truth = a.bind("clip",frames,rows)
        report = a.evaluate_links(truth,p.predict(frames)["long_position"])[0]
        self.assertEqual(report["storage"]["mixed_tracks"],1)
        self.assertEqual(report["storage"]["mixed_ids"],2)
        self.assertEqual(report["storage/all"]["mixed"],1)
        self.assertEqual(report["storage/all"]["retained"],0)
        self.assertEqual(report["storage"]["links_wrong"],1)
        self.assertEqual(report["storage"]["links_same"],1)

    def test_unassigned_and_failures(self):
        frames = [frame(0,[A]),frame(700,[A]),frame(60000,[])]
        truth = a.bind("clip",frames,[{"x":point(0,"0.0")},{"x":point(700,None)},
                                     {"x":dict(point(60000,None), outcome="failed")}])
        c = a.ceilings(truth)
        self.assertEqual(c["item"]["located"],0)
        self.assertEqual(c["storage/all"]["unavailable"],1)
        self.assertEqual(c["storage/all"]["last_missing"],1)
        s = p.predict(frames)["position"]
        r = a.evaluate_links(truth,s)[0]["any_role"]
        self.assertEqual(r["links_unknown"],1)
        self.assertEqual(r["links_wrong"],0)
        with self.assertRaises(ValueError):
            a.evaluate_links(truth,dict(s,links=[]))

    def test_assignment_blind_to_class_and_one_to_one(self):
        vis = [dict(id="target",category="phone",bbox=A)]
        assigned = a.scoring.assignment(frame(0,[A,A])["nodes"], vis)
        self.assertEqual(list(assigned), ["target"])
        self.assertEqual(assigned["target"]["label"],"box")

    def test_supplementary_nonconsecutive_pairs(self):
        frames = [frame(0,[A]),frame(700,[]),frame(60000,[A])]
        rows = [{"x":point(0,"0.0")},{"x":point(700,None)},{"x":point(60000,"60000.0")}]
        truth = a.bind("clip",frames,rows)
        self.assertEqual(a.ceilings(truth)["storage/all"]["matched"],0)
        stats = paired.all_pairs(truth,p.predict(frames))["storage"]
        self.assertEqual(stats["visible"],3)
        self.assertEqual(stats["matched"],1)
        self.assertEqual(stats["long_position"],1)
        self.assertEqual(stats["position"],0)

    def test_supplementary_refusal_if_different_inventory(self):
        base = dict(condition="R2-D",reference="aa",scope="all")
        low = dict(base,condition="R2-low",reference="bb")
        with self.assertRaisesRegex(ValueError,"unpaired"):
            paired.compare((base,{},[]),(low,{},[]))


if __name__ == "__main__":
    unittest.main()
