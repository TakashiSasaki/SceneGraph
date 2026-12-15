"""CPU tests for incomplete JSON, ambiguous decode failures, paired views and status accounting."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import diagnose as d
from inspect_raw import inspect_graph, edge_facts, projection, t

SCHEMA = dict(root=["edges","nodes"],fields={})
ERROR = "duplicate id or malformed label"


def node(i, label="box", bbox=None):
    return dict(id=f"n{i}",label=label,kind="item",text="",color="",
                bbox=bbox if bbox is not None else [10,20,100,200])


def edge(i, j):
    return dict(subject_id=f"n{i}",predicate="on",object_id=f"n{j}")


def scan(nodes, edges=(), *, outcome="ok", error=None):
    return inspect_graph("G",json.dumps(dict(edges=edges,nodes=nodes)),SCHEMA,outcome,"baseline",error)


class Raw(unittest.TestCase):
    def test_read_only_complete_items(self):
        text = '{"edges":[' + json.dumps(edge(1,1)) + ',{"object_id":"n'
        diag = inspect_graph("Q",text,SCHEMA,"truncated","baseline")
        self.assertEqual(diag["raw"]["complete_edges"],1)
        self.assertEqual(diag["raw"]["self_count"],1)
        self.assertEqual(diag["raw"]["complete_nodes"],0)
        self.assertIsNone(diag["missing_edges"])
        self.assertNotIn("decoded",diag)
        tail = '{"nodes":['+json.dumps(node(1))+'],"edges":['
        diag = inspect_graph("G",tail,dict(root=["nodes","edges"],fields={}),"truncated","root")
        self.assertEqual(diag["raw"]["valid_raw_nodes"],1)
        self.assertNotIn("decoded",diag)

    def test_sequence_tail(self):
        last = len(t.r.NAMES)
        repeated = [edge(last,last)]*36
        for name,step in (("chain",1),("self",0)):
            seq = [edge(min(i+step,last),i) for i in range(1,last+1)] + repeated
            facts = edge_facts(seq)
            self.assertEqual((facts["pattern"],facts["longest_run"],facts["tail96"]),(name,37,37))
        self.assertEqual(edge_facts([])["pattern"],"other")
        self.assertEqual(edge_facts(repeated)["pattern"],"other")

    def test_decoding_error_cannot_identify_cause(self):
        blank = scan([node(1),node(2," ")],outcome="invalid",error=ERROR)
        repeat = scan([node(1),node(1)],outcome="invalid",error=ERROR)
        both = scan([node(1),node(1,"")],outcome="invalid",error=ERROR)
        self.assertEqual(blank["flags"],{"blank_label":1})
        self.assertEqual(repeat["flags"],{"duplicate_id":1})
        self.assertEqual(both["flags"],{"duplicate_id":1,"blank_label":1})
        self.assertEqual(blank["first_bad"],2)
        self.assertNotIn("decoded",blank)
        self.assertEqual(repeat["raw"]["valid_raw_nodes"],2)
        self.assertEqual(repeat["raw"]["distinct_valid_ids"],1)
        with self.assertRaises(ValueError):
            scan([node(1,"")],outcome="invalid",error="degenerate bbox")

    def test_other_defects(self):
        a = scan([node(1,bbox=[-1,0,100,200])],outcome="invalid",error="invalid box or id")
        b = scan([node(1,bbox=[0,100,20,100])],outcome="invalid",error="degenerate bbox")
        c = scan([dict(node(1),kind="unlisted")],outcome="invalid",error=ERROR)
        self.assertEqual(a["flags"],{"bbox_values":1})
        self.assertEqual(b["flags"],{"degenerate":1})
        self.assertEqual(c["flags"],{"kind":1})

    def test_order_is_not_uniqueness(self):
        reversed_ids = scan([node(2),node(1)])
        self.assertTrue(reversed_ids["sequence_set"])
        self.assertFalse(reversed_ids["sequence_order"])
        self.assertEqual(reversed_ids["same_box"],1)
        self.assertEqual(len(reversed_ids["decoded"]["nodes"]),2)
        gap = scan([node(2)],[edge(2,1)])
        self.assertFalse(gap["sequence_set"])
        self.assertEqual(gap["missing_edges"],1)
        self.assertEqual(gap["decoded"]["edges"],[])
        self.assertEqual(gap["decoded"]["issues"],[edge(2,1)])

    def test_finished_empty_is_not_truncated(self):
        diag = scan([])
        self.assertEqual(diag["decoded"]["nodes"],[])
        with self.assertRaises(ValueError):
            scan([],outcome="invalid",error=ERROR)
        with self.assertRaises(ValueError):
            scan([node(1,"")],outcome="ok")


class Summary(unittest.TestCase):
    def test_pair_and_failure_leak(self):
        docs = {"x":dict(sha256="i",quantity=1,tag="wisdom",view="low-res",scene=1,
                         selection="fewest",width=640,height=480)}
        a = dict(id="x",image="i",outcome="ok",seconds=1,usage=dict(prompt_tokens=5,completion_tokens=4))
        rows = []
        for m in "QG":
            rows.append(dict(a,condition="C-"+m,counts={"direct":{"count":1}}))
            status = "ok" if m=="Q" else "invalid"
            diag = scan([]) if m=="Q" else scan([node(1,"")],outcome=status,error=ERROR)
            row = dict(a,condition="R1-"+m,outcome=status,nodes=[],edges=[],diag=diag,kept_nodes=0,
                       kept_edges=0,accepted_edges=[],rejected_edges=0)
            row["counts"] = d.raw.derive(row)
            rows.append(row)
        cases = d.join(rows,docs)
        self.assertEqual([r["state"] for r in cases],["empty","invalid"])
        self.assertEqual([r["graph_all"] for r in cases],[0,None])
        self.assertTrue(all(r["direct_exact"] and r["inside"] is None for r in cases))
        rows[-1]["counts"]["all"]["count"] = 0
        with self.assertRaises(ValueError):
            d.join(rows,docs)
        with self.assertRaises(ValueError):
            d.join(rows[:-1],docs)

    def test_view_pairing_by_scene(self):
        high = dict(model="Q",source="wisdom",scene=380,id="a",view="high-res",selection="most_instances",
                    expected=11,state="empty",direct=9,direct_error=2,inside_state="parent_unavailable",inside=None)
        low = dict(high,id="b",view="low-res",expected=12,direct_error=3)
        a, = list(d.paired_views([low,high]))
        self.assertEqual((a["expected_high"],a["expected_low"]),(11,12))
        with self.assertRaises(ValueError):
            list(d.paired_views([low,dict(high,scene=1)]))
        with self.assertRaises(ValueError):
            list(d.paired_views([low,low]))

    def test_dependent_status_is_not_a_model_call(self):
        cases = [dict(id=i,model=m,state=s) for i,pair in enumerate([("truncated","invalid"),
                 ("empty","invalid"),("empty","nonempty"),("truncated","nonempty")])
                 for m,s in zip("QG",pair)]
        rows = {r["condition"]:r for r in d.dependencies(cases)}
        self.assertEqual(rows["R3-Q"]["blocked"],0)
        self.assertEqual(rows["R4-Q"]["blocked"],2)
        self.assertEqual(rows["R4-G"]["blocked"],2)
        for name in ("R6-noD-Q","R6-withD-G"):
            self.assertEqual(rows[name]["blocked"],3)
            self.assertEqual(rows[name]["both"],1)

    def test_projection_excludes_unrelated_append(self):
        class Fake:
            tasks = {"t":dict(state="finished",cacheable=False,selected_attempt_id="a",
                              request_sha256="q",output_artifact_ids=["p"])}
            art = {"p":{"sha256":"a"}}
            pred = {"t":dict(outcome="ok")}
            attempts = [dict(task_id="t",attempt_id="a",event=e,request_sha256="q") for e in ("start","end")]
            def rows(self,name):
                return iter(self.attempts)
        arc = Fake()
        pin = projection(arc,{"t"})
        arc.attempts.append(dict(task_id="another"))
        self.assertEqual(projection(arc,{"t"}),pin)
        arc.art["p"]["sha256"] = "different"
        self.assertNotEqual(projection(arc,{"t"}),pin)
        arc.tasks["t"]["state"] = "running"
        with self.assertRaises(ValueError):
            projection(arc,{"t"})


if __name__=="__main__":
    unittest.main()
