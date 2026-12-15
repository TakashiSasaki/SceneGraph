"""Offline checks. The saved arrays are replayed with no encoder or recognition model."""
import copy
import json
import gzip
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sources import D,EXP,np,combine,read_run,digest,read
from candidates import partition,encoder_input,ranked,make_partitions
from run_rank import address,REPORTS,replay,rerank,check_vectors
from cut_rank import choose
from summary import generate,tsv,check,HERE


def frame(t):
    return dict(frame_id=f"c:{t:08d}",selected=["K2"],scene_id="scene",clip_id="c",t_ms=t,
                split="development",sources_sha256="unit",number=t)


def pred(t,name="box",outcome="ok"):
    return dict(id=f"c_{t:08d}",condition="R2-geo",frame_id=frame(t)["frame_id"],task_id=f"obs/{t}",
                source_run="unit",outcome=outcome,nodes=[] if not name else [
                    dict(id="n",label=name,bbox=[.1,.1,.3,.4])],edges=[])


def part(records,end):
    return partition([frame(i) for i in range(len(records))],records,
                     [dict(query_id="question",segment="c",text="箱を最後に見た場所",at_ms=end)],len(records))


def dummy(g):
    src={"frames":{f"c_{i:08d}":{"id":f"c_{i:08d}","frame_id":frame(i)["frame_id"],"sha256":"unit"}
                   for i in range(4)}}
    plan=encoder_input(src,[g])
    vec={}
    for kind,items in plan["inputs"].items():
        x=np.zeros((len(items),384 if kind=="e5" else 768),dtype=np.float32)
        x[:,0]=1.
        vec[kind]=x
    return plan,vec


class CandidateTest(unittest.TestCase):
    def test_late_mutation(self):
        records=[pred(0),pred(1),pred(2,"cable")]
        first=part(records,1)
        records[2]["nodes"]=None
        late=part(records,1)
        self.assertEqual(first,late)
        self.assertEqual(first["regions"][0]["previous_ms"],0)
        plan,vec=dummy(first)
        self.assertEqual({r["id"] for r in plan["inputs"]["images"]},{"c_00000000","c_00000001"})
        answers=rerank([first],plan,vec)
        self.assertEqual(answers[0]["native_state"],"unsupported")
        self.assertEqual(answers[0]["lexical"],[0])
        self.assertEqual(answers[1]["method"]["e5"]["t_ms"],1)

    def test_empty_and_errors_distinct(self):
        for obs,end,reason in [(pred(0,None),0,"all_empty"),(pred(0,None,"upstream_failed"),0,"all_failed"),
                               (pred(0),-1,"before_first_frame")]:
            g=part([obs],end)
            self.assertEqual(g["info"]["note"],reason)
            plan,vec=dummy(g)
            self.assertEqual(plan["inputs"]["images"],[])
            for r in rerank([g],plan,vec):
                self.assertFalse(any(r["orders"].values()))
                self.assertIsNone(r["method"]["fusion"]["top"])

    def test_unknown_parent_and_bad_node(self):
        a=pred(0)
        a["nodes"]+=[dict(a["nodes"][0],id=i,label="tray") for i in ("x","y")]
        a["edges"]=[dict(subject_id="n",object_id=i,predicate="inside") for i in ("x","y")]
        g=part([a],0)
        self.assertEqual(g["info"]["problems"]["multiple_parents"],1)
        self.assertEqual(len(g["regions"]),2)
        self.assertEqual(g["queries"][0]["lexical"],[])
        invalid=pred(0)
        invalid["nodes"]*=2
        self.assertEqual(part([invalid],0)["info"]["note"],"no_eligible_entities")

    def test_ties_and_vector_without_name(self):
        a=pred(0,"desk")
        a["nodes"].append(dict(a["nodes"][0],id="m",label="book",bbox=[.5,.5,.6,.6]))
        g=part([a],0)
        plan,vec=dummy(g)
        row,other=rerank([g],plan,vec)
        self.assertEqual(row["lexical"],[])
        self.assertEqual(row["method"]["e5"]["tied"],2)
        self.assertEqual(row["orders"]["fusion"],[0,1])
        self.assertEqual(other["pool"],row["pool"])
        vec["e5"][0,0]=np.nan
        with self.assertRaises(ValueError):
            check_vectors(plan,vec)

    def test_r6_alternatives(self):
        q=dict(pred(0,"box"),condition="R6-noD-Q")
        g=dict(pred(0,"bag"),condition="R6-noD-G")
        pool=[dict(q["nodes"][0],origin=["q","g"])]
        both=combine(q,g,pool,"both")
        self.assertEqual(both["nodes"][0]["names"],["bag","box"])
        self.assertTrue(part([both],0)["regions"][0]["conflict"])
        self.assertTrue(part([both],0)["queries"][0]["lexical"])
        self.assertEqual(combine(q,dict(g,outcome="truncated",nodes=[]),pool,"union")["outcome"],"upstream_failed")
        with self.assertRaises(ValueError):
            combine(q,dict(g,frame_id="wrong"),pool,"both")

    def test_mutated_pool_rejected(self):
        g=part([pred(0)],0)
        plan,vec=dummy(g)
        g["regions"][0]["bbox"]=[0.,0.,.5,.4]
        with self.assertRaises(ValueError):
            list(ranked(g,plan,vec))

    def test_prefix_selection_discards_late_differences(self):
        clip=dict(kind="video")
        rows=[dict(frame(i),difference=0.1,sharpness=i) for i in range(50)]
        a=choose(rows,clip,22)
        for x in rows[23:]:
            x["difference"]=1e12
            x["sharpness"]=1e12
        self.assertEqual(a,choose(rows,clip,22))
        self.assertTrue(all(x["t_ms"]<=22 for x in a[0].values()))

    def test_source_limits(self):
        for bad in ("..","../bad","C:/tmp","/abc","a/b"):
            with self.assertRaises(ValueError):
                address(bad)


class StoredTest(unittest.TestCase):
    def test_real_boundary(self):
        old,g,r=replay("prefix-v1")
        now,g2,r2=replay("causal-v1")
        self.assertEqual(g[0]["info"]["offered"],23)
        self.assertEqual(g2[0]["info"]["offered"],28)
        self.assertEqual(len(set(g[0]["info"]["retained_frames"])&set(g2[0]["info"]["retained_frames"])),22)
        for cfg,name in ((old,"prefix-v1"),(now,"causal-v1")):
            cuts=cfg["provenance"]["frames"]
            plan=json.loads(gzip.decompress((REPORTS/name/"plan.json.gz").read_bytes()))
            self.assertTrue(all(cuts[x["id"]]["t_ms"]<=9483 for x in plan["inputs"]["images"]))
        late=copy.deepcopy(g[0])
        late["events"][0]["knowledge_ms"]=9484
        with self.assertRaisesRegex(ValueError,"late observation"):
            check(late,[row for row in r if row["condition"]==late["info"]["condition"]],old)

    def test_saved_tables_and_scope(self):
        tables=generate()
        for name,rows in tables.items():
            self.assertEqual((HERE/"tables"/name).read_bytes(),tsv(rows))
        self.assertEqual(len(tables["conditions.tsv"]),104)
        self.assertEqual(sum(r["status"]=="ranking_only" for r in tables["conditions.tsv"]),36)
        self.assertEqual(sum(r["queries_indexed"] for r in tables["studies.tsv"]),3320)
        self.assertEqual(sum(r["attempts"] for r in tables["studies.tsv"]),110)

    def test_overlap_is_not_an_extra_recording(self):
        a=read(REPORTS/"ego-v1"/"registry.json")["provenance"]["frames"]
        b=read(REPORTS/"box-v1"/"registry.json")["provenance"]["frames"]
        common,=a.keys() & b.keys()
        self.assertEqual(a[common],b[common])
        self.assertFalse(read(REPORTS/"tum-v1"/"registry.json")["provenance"]["complete_set"])

    @unittest.skipUnless((EXP/"runs/box-k2-v1/predictions.jsonl").is_file(),"needs the archived source")
    def test_original_late_outputs_do_not_change_any_inputs(self):
        snapshot=read(REPORTS/"prefix-v1"/"registry.json")
        run=read_run("box-k2-v1",D)
        mutated=0
        for obs in run["observed"]:
            if run["metadata"][obs["frame_id"]]["t_ms"]>9483:
                obs.update(nodes=None,edges=None,outcome="unavailable_after_cut")
                mutated+=1
        self.assertEqual(mutated,74)
        groups=make_partitions(run,True)
        self.assertEqual(digest(groups),snapshot["groups"])
        self.assertEqual(digest(encoder_input(run,groups)),snapshot["plan"])
        with self.assertRaisesRegex(ValueError,"not all K2"):
            read_run("box-k2-v1",D,require_full=True)


if __name__=="__main__":
    unittest.main()
