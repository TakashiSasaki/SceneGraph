"""Test the G-D fusion boundary, one-to-one grouping, code transfer, closed parents and r22 replay."""
from pathlib import Path
import unittest
from unittest.mock import patch

from make_fusion import links, build, check
from score_fusion import evaluate, code_judgment, inspect_graph
from scoring import score
from test_audit import fixture


def node(k,box,label="",text=""):
    return dict(id=k,bbox=box,kind="item",label=label,text=text)


class CandidateFusion(unittest.TestCase):
    def test_geometry_only_assignment(self):
        gs = [node("g1",[0,0,.6,1],text="A1"),node("g2",[.2,0,.8,1],text="A2")]
        ds = [node("n1",[.05,0,.65,1],"cup"),node("n2",[0,0,.4,1],"cup")]
        pairs = links(gs,ds,.50)
        self.assertEqual({(e["g"],e["d"]) for e in pairs if e["accepted"]},{("g1","n2"),("g2","n1")})
        self.assertEqual(pairs,links([dict(g,text="other") for g in gs],[dict(d,label="zzz") for d in ds],.5))
        merged = build(gs,ds,[],pairs,"D-read")
        self.assertEqual([n["text"] for n in merged["nodes"]],["A2","A1"])
        self.assertEqual([n["label"] for n in merged["nodes"]],["cup","cup"])
        self.assertEqual(merged["nodes"][0]["bbox"],ds[0]["bbox"])
        self.assertEqual(links(gs,[],.5),[])

    def test_disjoint_and_duplicate(self):
        gs = [node("g0",[0,0,.2,.2],text="A1"),node("g1",[.8,.8,1,1],text="A2")]
        ds = [node("d0",[0,0,.2,.2],"box"),node("d1",[0,0,.2,.2],"battery")]
        pairs = links(gs,ds,.50)
        self.assertEqual(len(pairs),2)
        self.assertEqual(sum(e["accepted"] for e in pairs),1)
        for mode in ("agreement-D","agreement-G"):
            self.assertEqual(len(build(gs,ds,[],pairs,mode)["nodes"]),1)
        for mode in ("union-D","union-G"):
            graph = build(gs,ds,[],pairs,mode)
            self.assertEqual(len(graph["nodes"]),3)
            self.assertEqual(len(graph["overlap_pairs"]),1)
            self.assertEqual(sum(n["text"]=="A1" for n in graph["nodes"]),1)
            self.assertTrue(all(n["label"]!="A1" for n in graph["nodes"]))

    def test_invisible_and_closed(self):
        unit = fixture()
        truth = unit["objects"]
        truth["hidden"]["code"] = "Z9"
        self.assertEqual(code_judgment("Z9",truth,"book2"),"hidden_closed")
        self.assertEqual(code_judgment("L1",truth,"locker"),"exact")
        self.assertEqual(code_judgment("A1",truth,"book2"),"wrong_object")
        self.assertEqual(code_judgment("A1",truth,None),"no_assignment")
        self.assertEqual(code_judgment("AI",truth,"focus"),"not_in_inventory")
        self.assertEqual(code_judgment("A2",truth,"book2"),"exact")
        truth["hidden"]["closed_ancestors"] = []
        self.assertEqual(code_judgment("Z9",truth,"focus"),"hidden_other")
        truth["hidden"]["code"] = "A2"
        self.assertEqual(code_judgment("A2",truth,"book2"),"ambiguous")

    def test_wrong_transfer_and_closed_edge(self):
        unit = fixture()
        gs = [node("g0",unit["objects"]["book2"]["bbox"],text="A1")]
        ds = [node("n1",gs[0]["bbox"],"book"),node("n2",unit["objects"]["locker"]["bbox"],"box")]
        graph = build(gs,ds,[dict(subject_id="n1",predicate="inside",object_id="n2")],links(gs,ds,.5),"D-read")
        z, trace = inspect_graph(unit,graph,score(unit,graph),{"G.g0":"focus"},{"D.n1":"book2","D.n2":"locker"})
        self.assertEqual(z["transfer_new_wrong_target"],1)
        self.assertEqual(z["inside_closed"],1)
        self.assertEqual(z["inside_closed_coded"],1)
        self.assertEqual(z["transfer_became_unassigned"],0)
        self.assertEqual(trace["nodes"][0]["code_state"],"wrong_object")

    def test_freeze_without_truth(self):
        original = Path.open
        images = set()
        def guarded(path,*args,**kwargs):
            if "render3d-v2" in path.parts:
                self.assertRegex(path.name,r"^r22_0000000[0-5]\.png$")
                images.add(path.name)
            if "render3d_queries" in path.parts:
                self.fail("query or inventory leaked")
            return original(path,*args,**kwargs)
        with patch.object(Path,"open",guarded):
            check("r22-v1")
        self.assertEqual(len(images),6)

    def test_r22(self):
        summary, traces = evaluate("r22-v1")
        self.assertEqual(len(traces),72)
        z = summary["totals"]["R2-D/0.50"]
        self.assertEqual(z["pairs"]["matched"],25)
        self.assertEqual(z["agreement-D"]["code_exact"],8)
        self.assertEqual(z["union-D"]["matched"],50)
        self.assertEqual(z["union-D"]["new_items_vs_d"],0)
        self.assertEqual(z["G-name"]["borrowed_name_correct"],3)
        self.assertEqual(z["D-read"]["transfer_exact"],6)
        self.assertEqual(z["D-read"]["transfer_existing_error"],3)
        self.assertEqual(z["D-read"]["transfer_new_wrong_target"],0)
        self.assertEqual(z["D-read"]["transfer_unassigned_duplicate"],2)
        self.assertEqual(z["D-read"]["transfer_hidden_closed"],0)
        self.assertEqual(z["D-read"]["transfer_hidden_other"],0)


if __name__ == "__main__":
    unittest.main()
