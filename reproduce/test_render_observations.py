"""Check visibility denominators and sensitivity to unavailable predictions on the synthetic scenes."""
import unittest

import render_observations as o


def frame(ready):
    def object_row(key,pixels,parent,role):
        return dict(truth_id=key,instance="r01/"+key,role=role,pixels=pixels,
                    eligible=bool(ready and pixels),parent=parent,code="X" if role=="item" else None,
                    prediction="n"+key if ready and pixels else None)
    return dict(ready=ready,meta={"clip_id":"r01","id":"one"},
                details=[object_row("parent",10,None,"container"),object_row("visible",1,"parent","item"),
                         object_row("hidden",0,"parent","item"),object_row("peer",4,"hidden","item")])


class Audit(unittest.TestCase):
    def test_failure_is_in_visible_denominator(self):
        x = dict(o.observations(frame(False)))
        self.assertEqual(len(x),3)
        self.assertFalse(any(r["box"] or r["eligible"] for r in x.values()))
        self.assertEqual(sum(r["edge"] is not None for r in x.values()),1)
        self.assertEqual(sum(r["code"] is not None for r in x.values()),2)

    def test_no_shared_success_is_not_zero_accuracy(self):
        good,bad = [dict(o.observations(frame(b))) for b in (True,False)]
        totals,pairs = o.compare({o.CONTROL:good,"A":good,"B":bad},["A","B"])
        rows = [r for r in pairs if r["scene"]=="all" and r["role"]=="item" and r["metric"]=="box"]
        self.assertEqual([(r["n"],r["only_a"]) for r in rows],[(2,2),(0,"")])
        self.assertTrue(any(r["visible"]==2 and r["eligible"]==0 for r in totals))

    def test_different_object_ids_are_rejected(self):
        x = dict(o.observations(frame(True)))
        with self.assertRaisesRegex(ValueError,"mixed IDs"):
            o.compare({o.CONTROL:x,"A":{}},["A"])

    def test_unknown_parent_is_not_an_edge_miss(self):
        x = dict(o.observations(frame(True)))
        self.assertIsNone(x["one","peer"]["edge"])
        self.assertFalse(x["one","visible"]["edge"])
        self.assertNotIn(("one","hidden"),x)

    def test_camera_changes_do_not_add_observation_times(self):
        rows = o.supplements("dino")
        self.assertEqual(len(rows),16)
        self.assertEqual({x["time"] for x in rows},{"T0","T2"})
        for x in rows:
            for k in ("pixels","position","category"):
                self.assertEqual(x[k+"_before"]+x[k+"_new"],x[k+"_union"])


if __name__=="__main__":
    unittest.main()
