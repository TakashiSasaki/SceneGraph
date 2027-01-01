"""Keep failure denominators and directed R6 changes separate from graph accuracy."""
import gzip
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from refine_pairs import compare, invalid_reasons, shared_frames, table, KINDS
from box_refinement import paired_counts,matched_r6
from box_paths import geometry,properties


def graph(nodes, edges, d=(), status="ok"):
    pool = {n:("R1-Q",n) for n in "1234"}
    pool.update({n:("R2-D",n) for n in d})
    return dict(status=status, pool=pool, nodes=set(nodes), edges=set(edges), d=set(d), content="foo")


class Test(unittest.TestCase):
    def test_r6_compare_like_for_like(self):
        def case(before,after):
            return {key+"_"+field:value for key,n in (("R6-noD",before),("R6-withD",after))
                    for field,value in (("input","eligible" if n is not None else "no_candidates"),
                                        ("outcome","ok" if n is not None else "no_candidates"),
                                        ("edges",n if n is not None else "-"))}
        counts=matched_r6([case(None,3),case(0,2),case(2,0),case(1,5),case(0,0)])
        self.assertEqual((counts["paired"],counts["both_ok"],counts["withD_only_called_linked"]),(4,4,1))
        self.assertEqual((counts["linked_noD"],counts["linked_withD"],counts["edges_withD"]),(2,2,7))
        self.assertEqual(matched_r6([case(None,1)])["linked_withD"],"-")

    def test_strict_center_in_smallest_larger_container(self):
        def box(i,b,kind="container"):
            return dict(id=i,bbox=b,kind=kind)
        rows=[box("a",[4,4,6,6],"item"),box("b",[3,3,7,7]),box("c",[0,0,10,10]),
              box("d",[4,4,5,6])]
        edges=geometry(rows)
        self.assertEqual([(e["subject_id"],e["object_id"]) for e in edges],[("a","b"),("b","c"),("d","b")])
        self.assertFalse(geometry([box("x",[4,4,6,6],"item"),box("y",[5,3,8,7])]))

    def test_parent_chains(self):
        def case(*edges):
            return properties([dict(id=x) for x in "abcd"],
                              [dict(subject_id=s,predicate=p,object_id=t) for s,p,t in edges])
        c=case(("a","inside","b"),("a","on","b"),("b","inside","c"),("c","held_by","d"))
        self.assertEqual([c[k] for k in ("two_hops","nested","parents","multi_parent","cycle")],[1,1,3,0,0])
        c=case(("a","inside","b"),("b","inside","a"),("a","on","d"))
        self.assertEqual((c["cycle"],c["nested"],c["multi_parent"]),(1,0,1))
        self.assertTrue(case(("a","on","b"),("b","part_of","c"),("c","located_in","a"))["cycle"])
        with self.assertRaisesRegex(ValueError,"invalid accepted"):
            case(("d","inside","d"))

    def test_box_coverage_is_not_accuracy(self):
        def row(a,b,c,d):
            return dict(direct_outcome=a,direct_edges=b,R3_outcome=c,R3_edges=d,
                        R3_input=c if c in ("upstream_failed","no_candidates") else "eligible")
        data=[row("ok",0,"ok",1),row("invalid","-","ok",2),row("truncated","-","ok",1),
              row("ok",1,"upstream_failed","-"),row("ok",1,"ok",1),row("ok",1,"pending","-"),
              row("ok",0,"no_candidates","-")]
        c=paired_counts(data,"R3")
        self.assertEqual((c["sealed"],c["both_ok"],c["guided_only"],c["direct_only"]),(6,2,3,1))
        self.assertEqual((c["guided_linked"],c["direct_linked"],c["pending"],c["neither"]),(4,2,1,1))
        with self.assertRaisesRegex(ValueError,"unknown count"):
            paired_counts([row("invalid",0,"ok",0)],"R3")

    def test_gap_without_any_eligible_pairs(self):
        with tempfile.TemporaryDirectory() as root, patch("edge_repetition.HERE",Path(root)):
            folder=Path(root)
            (folder/"paired").mkdir()
            source=SimpleNamespace(number=482,refinement=folder,frames=1)
            keys="frame clip id R3_nodes R4-Q_nodes R6-noD_nodes R6-withD_nodes same_R3_R4-Q same_R6-noD_R6-withD".split()
            (folder/"merged.tsv").write_text("\t".join(keys)+"\n1\ta\tx"+"\t-"*6+"\n",encoding="utf-8")
            table(True,source)
            with gzip.open(folder/"verifyQ-0001-0001.jsonl.gz","wt",encoding="utf-8") as f:
                print(json.dumps(dict(model="Q",first=1,through=1)),file=f)
                for k in KINDS:
                    tid=k+"-Q/x"
                    print(json.dumps(dict(task=dict(task_id=tid),artifacts=[],
                        prediction=dict(condition=k+"-Q",id="x",task_id=tid,outcome="upstream_failed"))),file=f)
            table(True,source)
            table(False,source)
            paths=sorted((folder/"paired").glob("box-gap-refinement-*.tsv"))
            self.assertEqual(len(paths),5)
            for p in paths:
                content=p.read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(content),5 if p.name.endswith("-counts.tsv") else 1)

    def test_shared_frames(self):
        def obs(m,unit,ok):
            return dict(model=m,id=unit,clip="a"),dict(both_ok=ok,D_in=3,left_nodes=2)
        rows = [obs("Q",1,1),obs("G",1,1),obs("Q",2,1),obs("G",2,0),obs("Q",3,1)]
        d = {x["model"]:x for x in shared_frames(rows,["left_nodes"]) if x["clip"]=="TOTAL"}
        self.assertEqual([d["Q"][k] for k in ("observed","own_pair_ok","four_ok","left_nodes")],[2,2,1,2])
        self.assertEqual(d["G"]["own_pair_ok"],1)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            shared_frames(rows+rows,["left_nodes"])

    def test_invalid_overlap(self):
        nodes = [dict(id="n5",kind="item",label=x) for x in ("box"," ")]
        result = dict(error="duplicate id or malformed label",data=dict(nodes=nodes))
        self.assertEqual(invalid_reasons(result),
                         dict(blank_label=1,duplicate_id=1,unknown_kind=0,unclassified_invalid=0))
        self.assertEqual(invalid_reasons({"error":"bad data"})["unclassified_invalid"],1)

    def test_edges(self):
        a = graph("1234", [("1","on","2"),("4","inside","3"),("3","on","2")])
        b = graph("1235", [("1","on","5"),("2","on","1"),("3","on","2"),("5","on","2")], "5")
        c = compare(a,b,True)
        self.assertEqual([c[k] for k in ["D_in","D_edges","lost_nodes","lost_edges","lost_endpoint",
                                        "lost_kept_endpoints","lost_kept_to_D","gained_edges"]], [1,2,1,2,1,1,1,1])

    def test_shared_ids(self):
        a,b = graph("1",[]), graph("1",[])
        b["pool"]["1"] = ("R1-G","1")
        with self.assertRaisesRegex(ValueError,"identity"):
            compare(a,b,True)
        self.assertNotIn("lost_edges",compare(a,b,False))

    def test_failed_vs_empty(self):
        a = graph("",[],status="truncated")
        b = graph("",[],"5")
        c = compare(a,b,True)
        self.assertEqual((c["pairs"],c["only_right_ok"],c["both_ok"]),(1,1,0))
        self.assertNotIn("D_in",c)
        a["status"]="ok"
        self.assertEqual(compare(a,b,True)["D_in"],1)


if __name__=="__main__":
    unittest.main()
