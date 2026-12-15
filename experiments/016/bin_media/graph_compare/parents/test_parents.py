"""No model imports required in the caller. Tests run entirely on CPU."""
import random
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import diagnose as d
import roots as r


def node(k,label="item",kind="item",box=(.1,.1,.2,.2)):
    return dict(id=k,label=label,kind=kind,bbox=list(box))


def edge(a,b,kind="inside"):
    return dict(subject_id=a,predicate=kind,object_id=b)


ROOT = node("r","bin","container",(0,0,1,1))
ITEM = node("x")
OTHER = node("y","package","container",(.2,.3,.7,.9))


class Parents(unittest.TestCase):
    def test_original_rule_across_graphs(self):
        rng = random.Random(20261215)
        nodes = [ROOT,ITEM,OTHER]+[node(str(i)) for i in range(5)]
        for _ in range(120):
            edges = []
            for _ in range(rng.randint(3,20)):
                a,b = rng.sample(nodes,2)
                e = edge(a["id"],b["id"],rng.choice(["inside","on","part_of","located_in","next_to"]))
                if e not in edges:
                    edges.append(e)
            for mode in ("native","flip_inside","flip_all"):
                oriented = r.orient(edges,mode)
                selected = rng.choice(nodes)["id"]
                with patch.object(r.counts,"main_bin",return_value=[selected]):
                    old = r.counts.by_edge(nodes,[edge(x,y,p) for x,p,y in oriented])
                now = r.resolve(oriented,selected)
                self.assertEqual((now["direct"],now["conflicts"],now["support"]),
                                 (old["direct_edges"],old["conflicts"],old["inside"]))

    def test_mixed_edge_cycle_and_multiple(self):
        edges = [edge("x","r"),edge("r","y","on"),edge("y","x","on"),edge("x","y")]
        result = r.resolve(r.orient(edges,"native"),"r")
        self.assertEqual(result["conflicts"],{"x":"cycle"})
        self.assertEqual(result["multiple"],["x"])
        self.assertEqual(result["support"],[])
        self.assertEqual(r.resolve(r.orient(edges[:1]+edges[3:],"native"),"r")["conflicts"],
                         {"x":"multiple_parents"})

    def test_reverse_rechecks_conflicts(self):
        edges = [edge("r","x"),edge("x","y","on"),edge("x","y","next_to")]
        self.assertEqual(r.resolve(r.orient(edges,"native"),"r")["support"],[])
        partial = r.resolve(r.orient(edges,"flip_inside"),"r")
        self.assertEqual(partial["conflicts"],{"x":"multiple_parents"})
        flipped = r.orient(edges,"flip_all")
        self.assertEqual(r.resolve(flipped,"r")["support"],["x"])
        self.assertIn(("x","next_to","y"),flipped)

    def test_root_votes_and_missing_peer(self):
        pool = {n["id"]:n for n in (ROOT,ITEM,OTHER)}
        options = ["r","y"]
        links = [("x","inside","r"),("r","inside","y"),("y","inside","x"),("r","inside","x")]
        self.assertEqual(r.choose(pool,links,options,None,"vote"),"r")
        self.assertEqual(r.choose(pool,links,options,None,"unrestricted"),"x")
        self.assertEqual(r.choose(pool,[],options,None,"unrestricted"),"r")
        self.assertEqual(r.choose(pool,[],options,"y","peer"),"y")
        self.assertIsNone(r.choose(pool,[],options,"z","peer"))
        self.assertIsNone(r.resolve(links,None)["support"])

    def test_decode_rejections_do_not_reappear(self):
        raw = [edge("x","r"),edge("x","r"),edge("x","x"),edge("y","r")]
        pool = {n["id"]:n for n in (ROOT,ITEM,OTHER)}
        graph = dict(condition="R3-G",outcome="ok",nodes=[ROOT,ITEM],edges=raw[:1],evidence=dict(issues=raw[1:]))
        graph["counts"] = r.counts.derive(graph)
        result = r.analyze(graph,dict(nodes=[OTHER]),raw,pool)
        self.assertEqual([e["reason"] for e in result["edges"]],["accepted","duplicate","self","missing_node"])
        self.assertEqual(result["variants"]["native"]["support"],["x"])
        self.assertIsNone(result["variants"]["peer_flip"]["support"])
        self.assertEqual([x["reason"] for x in result["candidates"] if not x["kept"]],["omitted"])
        with self.assertRaises(ValueError):
            r.analyze(graph,dict(nodes=[OTHER]),raw[:-1],pool)

    def test_root_missing_is_not_zero(self):
        xs = [ITEM]
        links = [edge("x","r")]
        self.assertEqual(r.counts.main_bin(xs),[])
        self.assertIsNone(r.resolve(r.orient(links,"native"),None)["support"])
        self.assertEqual(r.resolve([],"r")["support"],[])
        self.assertEqual(r.candidate_reason("x",r.resolve([],None),[],{"x"}),"no_root")

    def test_counts_id_replacement_separately(self):
        rows = [dict(old="x",new="x"),dict(old="z",new="u"),
                dict(old=None,new="x"),dict(old="u",new=None),dict(old=None,new=None)]
        result = d.paired(rows,"old","new")
        self.assertEqual(result,dict(instances=5,base_matched=3,test_matched=3,
                                     kept=2,same_node=1,changed_node=1,gain=1,loss=1))

    def test_same_rectangles_and_area_checks(self):
        self.assertTrue(r.plausible(ITEM,ROOT))
        self.assertFalse(r.plausible(ROOT,ITEM))
        self.assertFalse(r.plausible(ROOT,ROOT))
        self.assertEqual(d.root_state(None,None),"neither")
        self.assertEqual(d.root_state("r","a"),"different")
        self.assertEqual(d.root_state("r","r"),"same")


if __name__=="__main__":
    unittest.main()
