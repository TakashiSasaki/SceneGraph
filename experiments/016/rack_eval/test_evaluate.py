"""CPU-only tests. Tiny artificial records plus a LOCO self-consistency control."""
from pathlib import Path
import tempfile
import unittest

import archive
from archive import rack
from evaluate import score, report, retain, keep_lines
from match import (CARRIER, PROFILES, assign, localization, answer, grade, iou, threshold,
                   category, valid)
from reference import load, verify_targets


def ref(ident,box,cat=CARRIER):
    return dict(id=ident, category=cat, bbox=box)


def pred(ident,box,label="box"):
    return dict(id=ident, label=label, bbox=box)


def trial(d,mode="control"):
    nodes=[pred(g["id"],g["bbox"],g["category"]) for g in d["objects"]] if mode=="control" else []
    outcome="invalid" if mode=="failure" else "ok"
    return dict(group="test",condition="self",id=d["id"],frame_id=d["frame_id"],image_sha256=d["sha256"],
                nodes=nodes,outcome=outcome,answers={p:answer(nodes,p,outcome) for p in PROFILES})


class Matching(unittest.TestCase):
    def test_maximum_count_can_reject_highest_iou(self):
        # Greedy would select (a,1) and strand b. Both cross-pairs reach the threshold.
        gt=[ref("a",[.2,0,.7,1]),ref("b",[.35,0,.85,1])]
        nodes=[pred("1",[.2,0,.7,1]),pred("2",[.05,0,.55,1])]
        got=assign(gt,nodes)
        self.assertEqual([(m["target"],m["candidate"]) for m in got],[("a","2"),("b","1")])
        self.assertEqual(got,assign(gt[::-1],nodes[::-1]))

    def test_inclusive_half_and_one_to_one(self):
        a=[0,0,.2,.6]
        b=[0,0,.1,.6]
        self.assertTrue(threshold(iou(a,b)))
        self.assertFalse(threshold(iou(a,[0,0,.099,.6])))
        result=localization([ref("x",a)],[pred("a",b),pred("b",b)],"expanded")
        self.assertEqual(len(result["matches"]),1)
        self.assertEqual(result["unmatched_candidates"][0]["reason"],"competing_box")
        self.assertNotIn("false_positive",result)

    def test_best_overlap_and_reassignment_for_label(self):
        box=[0,0,1,1]
        refs=[ref("a",box)]
        nodes=[pred("a",box,"shelf"),pred("z",[0,0,1,.5],"plastic crate")]
        self.assertEqual(assign(refs,nodes)[0]["candidate"],"a")
        self.assertFalse(assign(refs,nodes,"standard"))
        self.assertEqual(assign(refs,nodes,"expanded")[0]["candidate"],"z")

    def test_no_substrings_or_shelf_as_stillage(self):
        for name in ("rack","shelf","bookshelf","box of tools","wooden pallet box","stillage rack"):
            self.assertIsNone(category(dict(label=name),"expanded"))
        self.assertEqual(category(dict(label="Small_load-CARRIER."),"standard"),CARRIER)
        self.assertEqual(category(dict(label="wooden pallet"),"standard"),"pallet")
        self.assertEqual(category(dict(label="wire cage"),"expanded"),"stillage")
        self.assertIsNone(category(dict(label="wire cage"),"standard"))

    def test_invalid_geometry_and_duplicate_ids_stop(self):
        a=pred("a",[.1,0,.2,.3])
        with self.assertRaises(ValueError):
            valid([a,a])
        with self.assertRaises(ValueError):
            valid([pred("b",[0,0,1,float("nan")])])


class Query(unittest.TestCase):
    def test_centers_and_ties(self):
        nodes=[pred("a",[.3,.1,.7,.2]),pred("left",[0,.1,.8,.6]),
               pred("z",[.1,.6,.2,.8],"pallet"),pred("a2",[.5,.6,.6,.8],"pallet")]
        got=answer(nodes,"expanded","ok")
        self.assertEqual(got["left"],["left"])
        self.assertEqual(got["pallet"],"a2")
        self.assertEqual(got["count"],1)

    def test_failed_is_not_zero(self):
        self.assertIsNone(answer([],"expanded","invalid")["count"])
        self.assertEqual(answer([],"expanded","ok")["count"],0)

    def test_correct_count_does_not_imply_correct_set(self):
        wanted=[ref("c",[0,0,.1,.1])]
        pallet=ref("p",[.4,.65,.8,.8],"pallet")
        nodes=[pred("n",[0,.8,.1,.9]),pred("p0",pallet["bbox"],"pallet"),
               pred("p1",[0,.91,.5,.98],"wooden pallet")]
        result=answer(nodes,"expanded","ok")
        count,loc=grade(nodes,result,wanted,pallet,"expanded",[])
        self.assertTrue(count["count_exact"])
        self.assertFalse(count["support_exact"])
        self.assertFalse(loc["exact"])
        self.assertTrue(loc["candidate_available"])
        self.assertEqual(loc["outcome"],"other_pallet_lower")

    def test_selected_pallet_scored_directly(self):
        g=ref("a",[0,0,.4,.2],"pallet")
        n=pred("n",g["bbox"],"pallet")
        _,loc=grade([n],answer([n],"standard","ok"),[],g,"standard",[])
        self.assertTrue(loc["exact"])
        self.assertFalse(loc["also_global_match"])

    def test_visual_draft_ids_rejected(self):
        doc=dict(id="x",objects=[ref("a",[0,0,.2,.2],"pallet")])
        with self.assertRaises(ValueError):
            verify_targets(doc,[{"query_id":"x-q03","source":"AI_visual_proposal"},{}])


class Corpus(unittest.TestCase):
    def test_self_match_and_exclusion_of_review_questions(self):
        docs,_=load()
        records=[trial(t) for t in docs.values()]
        frames,summary,_=score(records,"artificial test control")
        self.assertEqual(len(frames),6)
        counts=summary["groups"]["test/self"]
        for mode,result in counts["localization"].items():
            self.assertEqual((result["matched"],result["unmatched_candidates"]),(299,0))
        for q in counts["questions"].values():
            self.assertEqual((q["exact"],q["left_supported"],q["count_and_all_boxes"]),(12,71,6))
        self.assertEqual(len(summary["question_ids"]),12)
        self.assertTrue(all(x.endswith(("q01","q02")) for x in summary["question_ids"]))
        self.assertIn(b"test/self",report(summary))

    def test_failures_do_not_inflate_accuracy_or_mae(self):
        docs,_=load()
        records=[trial(t,"failure") for t in docs.values()]
        summary=score(records,"artificial test control")[1]
        metrics=summary["groups"]["test/self"]
        self.assertEqual(metrics["localization"]["geometry"]["unmatched_targets"],299)
        q=metrics["questions"]["standard"]
        self.assertEqual((q["questions"],q["exact"],q["count_errors_n"]),(12,0,0))
        self.assertIsNone(q["count_mae"])

    def test_incomplete_or_swapped_photo_stops(self):
        docs,_=load()
        records=[trial(t,"empty") for t in docs.values()]
        with self.assertRaises(ValueError):
            score(records[:5],"artificial test control")
        records[1]["frame_id"]=records[2]["frame_id"]
        with self.assertRaises(ValueError):
            score(records,"artificial test control")

    def test_immutable_evidence(self):
        with tempfile.TemporaryDirectory(dir=archive.HERE) as d:
            p=Path(d)/"rows.gz"
            keep_lines(p,[{"x":1}],True)
            keep_lines(p,[{"x":1}],False)
            with self.assertRaises(ValueError):
                keep_lines(p,[{"x":2}],True)
            with self.assertRaises(ValueError):
                retain(p,b"replacement",True)


class Stub:
    """Archived records only, no model or live detector."""
    def __init__(self):
        self.tasks={}
        self.export={}
        self.payload={}
        self.cfg={"assets":"weights"}

    def row(self,key):
        return self.export[key]

    def evidence(self,key):
        return *self.payload[key],"evidence",0


class Chain(unittest.TestCase):
    def test_d_query_hash_and_reduction(self):
        a=Stub()
        s={"id":"x","sha256":"abc"}
        parent="D/x/0"
        task="R2-D/x"
        a.export[task]=dict(outcome="ok",nodes=[],edges=[],t_ms=0)
        a.tasks[task]=dict(parent_task_ids=[parent])
        a.tasks[parent]=dict(parent_task_ids=[],outcome="ok",response_artifact_id="ref")
        a.payload[parent]=(dict(image_sha256="abc",query="pallet.",device="cpu",model="Grounding DINO Tiny",
                                weights_manifest_sha256="weights"),
                           dict(image_sha256="abc",query="pallet.",raw_sha256="hash",rows=[]))
        a.payload[task]=(dict(condition="R2-D",threshold=.30,cap=None,inputs=["ref"]),dict(trace=[]))
        archive.verify_detector(a,s,"R2-D",["pallet."],"cpu2")
        with self.assertRaises(ValueError):
            archive.verify_detector(a,s,"R2-D",["box."],"cpu2")
        a.payload[task][0]["threshold"]=.2
        with self.assertRaises(ValueError):
            archive.verify_detector(a,s,"R2-D",["pallet."],"cpu2")

    def test_graph_replay_and_wrong_parent(self):
        a=Stub()
        raw=b"test"
        s=dict(id="x")
        tid="R1-Q/x"
        response=dict(nodes=[dict(id="n1",label="pallet",kind="item",bbox=[0,0,500,500],text="",color="")],
                      edges=[])
        decoded=rack.r.decode("Q",response)
        a.export[tid]=dict(outcome="ok",nodes=decoded["nodes"],edges=[],t_ms=0)
        a.tasks[tid]=dict(parent_task_ids=[])
        a.payload[tid]=(rack.r.graph_request("Q",raw),dict(data=response,response_sha256="hash",**decoded))
        observed,_=archive.verify_graph(a,s,"R1-Q",raw,{})
        self.assertEqual(observed["nodes"][0]["bbox"],[0,0,.5,.5])
        with self.assertRaises(ValueError):
            archive.verify_graph(a,s,"R1-Q",b"other",{})
        a.tasks[tid]=dict(parent_task_ids=["R2-D/x"])
        with self.assertRaises(ValueError):
            archive.verify_graph(a,s,"R1-Q",raw,{})

    def test_empty_refine_and_upstream_failure(self):
        a=Stub()
        tid="R3-G/x"
        parents=["R2-D/x"]
        a.export[tid]=dict(outcome="ok",nodes=[],edges=[],t_ms=0)
        a.tasks[tid]=dict(parent_task_ids=parents)
        a.payload[tid]=(dict(no_candidates=True,parents=parents),dict(trace=[]))
        prev={"R2-D":dict(nodes=[],outcome="ok")}
        archive.verify_graph(a,dict(id="x"),"R3-G",b"x",prev)
        prev["R2-D"]["outcome"]="invalid"
        with self.assertRaises(ValueError):
            archive.verify_graph(a,dict(id="x"),"R3-G",b"x",prev)
        a.export[tid]["outcome"]="upstream_failed"
        archive.verify_graph(a,dict(id="x"),"R3-G",b"x",prev)


if __name__=="__main__":
    unittest.main()
