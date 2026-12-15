"""CPU-only tests for visibility, matching, ID joins, controls and failures."""
import unittest
import numpy as np

from reference import RUNS, catalog, inventory, part, partition, pixel_stats, sample
from scoring import assignment, identity, mask_hits, oracle, score
from audit import evaluate, paired


def fixture():
    mask = np.array([[1,1,1,1,1,1], [1,2,2,3,3,1], [1,2,2,3,3,4]], dtype=np.uint16)
    raw = [
        ("room", "room", None, None, None),
        ("focus", "book", "room", "A1", None),
        ("book2", "book", "room", "A2", None),
        ("locker", "box", "room", "L1", True),
        ("hidden", "battery", "locker", None, None),
    ]
    inv = {k: dict(id=k, index=i+1, category=cat, parent=parent, code=code, closed=closed,
                   relation="inside" if k == "hidden" else "on" if parent else None)
           for i,(k,cat,parent,code,closed) in enumerate(raw)}
    return dict(mask=mask, objects=pixel_stats(mask, inv), meta=dict(clip_id="test", phase=1))


class Geometry(unittest.TestCase):
    def test_last_pixel(self):
        a = fixture()
        g = a["objects"]["locker"]
        self.assertEqual(g["rect"], [5, 2, 6, 3])
        self.assertEqual(mask_hits(a["mask"],g["bbox"],4), 1)
        self.assertEqual(mask_hits(a["mask"],[0,0,5/6,1],4), 0)
        self.assertIsNone(a["objects"]["hidden"]["bbox"])
        self.assertEqual(a["objects"]["hidden"]["closed_ancestors"], ["locker"])

    def test_pixel_not_in_inventory_or_closed(self):
        a = fixture()
        for value in (5,6):
            a["mask"][0,0] = value
            with self.assertRaises(ValueError):
                pixel_stats(a["mask"], a["objects"])

    def test_cycle(self):
        q = list(fixture()["objects"].values())
        q[1]["parent"] = q[2]["id"]
        q[2]["parent"] = q[1]["id"]
        with self.assertRaises(ValueError):
            inventory(dict(inventory=q, parts=[]))

    def test_normal_and_missing(self):
        a = fixture()
        data = oracle(a)
        z = score(a,data)["breakdown"]
        self.assertEqual(z["all"]["matched"],4)
        self.assertEqual(z["all"]["edge_correct"],3)
        self.assertEqual(z["all"]["zero_closed"],1)
        self.assertEqual(z["all"]["coded"],3)
        self.assertEqual(z["same_category"]["matched"],2)
        self.assertEqual(score(a,None)["breakdown"]["all"]["pending_visible"],4)
        bad = score(a,dict(data,outcome="truncated"))["breakdown"]["all"]
        self.assertEqual(bad["eligible"],0)
        self.assertEqual(bad["failed_visible"],4)
        empty = score(a,dict(data,nodes=[],edges=[]))
        self.assertEqual(empty["counts"]["empty_success"],1)
        self.assertEqual(empty["breakdown"]["all"]["eligible"],4)
        cap = score(a,dict(data,condition="R0-G",text="A10 A2 L1"))["breakdown"]["all"]
        self.assertEqual(cap["caption_code_present"],2)
        self.assertEqual(cap["eligible"],0)

    def test_code_swap_does_not_change_assignment(self):
        a = fixture()
        r = oracle(a)
        r["nodes"][1]["text"],r["nodes"][2]["text"] = "A2","A1"
        z = score(a,r)["breakdown"]["same_category"]
        self.assertEqual(z["matched"],2)
        self.assertEqual(z["named"],2)
        self.assertEqual(z["code_exact"],0)
        self.assertEqual(z["code_of_peer"],2)

    def test_common_success_only(self):
        s = fixture()
        ok = dict(score(s, oracle(s)), meta=s["meta"])
        blank = dict(score(s, dict(oracle(s), nodes=[], edges=[])), meta=s["meta"])
        pending = dict(score(s,None), meta=s["meta"])
        records = {"left":[ok, blank, pending], "right":[blank, ok, ok]}
        r = paired(records)["left/right"]
        self.assertEqual(r["outcomes"]["ok/ok"],2)
        self.assertEqual(r["position"],{"left":4,"right":4})
        self.assertEqual(r["item_position"],{"left":2,"right":2})

    def test_name_distinct_from_position(self):
        a = fixture()
        r = oracle(a)
        r["nodes"][1]["label"] = "monitor"
        r["nodes"].append(dict(r["nodes"][1], id="extra", label="book"))
        z = score(a,r)
        self.assertEqual(z["counts"]["unassigned"],1)
        self.assertEqual(z["breakdown"]["all"]["matched_typed_assignment"],4)
        self.assertEqual(z["breakdown"]["all"]["matched"],4)
        r["nodes"].append(r["nodes"][1])
        with self.assertRaises(ValueError):
            score(a,r)

    def test_ambiguous_parent(self):
        a = fixture()
        r = oracle(a)
        r["edges"].append(dict(subject_id="p1", predicate="inside", object_id="p2"))
        z = score(a,r)["breakdown"]["focus"]
        self.assertEqual(z["parent_any"],1)
        self.assertEqual(z["parent_correct"],0)
        self.assertEqual(z["edge_correct"],0)
        self.assertEqual(z["conflicting"],1)
        r = oracle(a)
        r["edges"][0]["predicate"] = "inside"
        z = score(a,r)["breakdown"]["focus"]
        self.assertEqual(z["parent_correct"],1)
        self.assertEqual(z["edge_correct"],0)

    def test_instance_denominator(self):
        records = []
        for phase in (0,0,1,1):
            a = fixture()
            records.append(dict(score(a,oracle(a)),meta={"phase":phase}))
        z = identity(records)["all"]
        self.assertEqual(z["physical"],5)
        self.assertEqual(z["ever_visible"],4)
        self.assertEqual(z["view_pairs"],8)

    def test_assignment_cardinality(self):
        gt = [dict(id="a",bbox=[0,0,.6,1]),dict(id="b",bbox=[.2,0,.8,1])]
        pred = [dict(id="p1",bbox=[.05,0,.65,1]),dict(id="p2",bbox=[0,0,.4,1])]
        matched = assignment(pred,gt)
        self.assertEqual([matched[k]["id"] for k in ("a","b")], ["p2","p1"])


class RenderPilot(unittest.TestCase):
    def test_catalogue_join(self):
        frames, specs = catalog()
        pilot, rest = [sorted(part(frames,r)) for r in RUNS]
        self.assertEqual((len(pilot),len(rest)),(6,138))
        self.assertEqual(partition(frames,list(zip(RUNS,[pilot,rest]))), set(frames))
        with self.assertRaises(ValueError):
            partition(frames,[(RUNS[0],pilot),(RUNS[1],rest[:-1]+[pilot[0]])])
        with self.assertRaises(ValueError):
            partition(frames,[(RUNS[1],rest+[rest[0]])])
        with self.assertRaises(ValueError):
            sample(frames[pilot[0]], specs[pilot[1]])

    def test_positive_control(self):
        report, records = evaluate("pilot", [], verify_exr=True)
        z = report["results"]["visible-oracle"]["groups"]["all"]
        self.assertEqual([z[k] for k in ("visible","zero","edge_correct","code_exact")],[72,36,66,44])
        self.assertEqual([next(e["pixels"] for e in r["details"] if e["truth_id"]=="focus")
                          for r in records["visible-oracle"]],[635,2218,0,0,635,2218])

    def test_detector_raw_and_replay(self):
        report, _ = evaluate("pilot",["R2-D"])
        z = report["results"]["R2-D"]["groups"]["all"]
        self.assertEqual([z["matched"],z["matched_typed_assignment"]],[47,4])
        pins = dict(report["selected"])
        pins.pop(next(iter(pins)))
        before, _ = evaluate("pilot",["R2-D"],snapshot=pins)
        self.assertEqual(before["results"]["R2-D"]["outcomes"]["pending"],1)
        pins[next(iter(pins))] = "modified"
        with self.assertRaises(ValueError):
            evaluate("pilot",["R2-D"],snapshot=pins)


if __name__ == "__main__":
    unittest.main()
