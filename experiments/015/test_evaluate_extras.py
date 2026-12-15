"""Temporary one-image journal, mocked CPU-only predictions and real assemblers."""
import contextlib
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import combinations as combo
import detector
import evaluate_extras as ex
import sg_log
import solo_extras as solo
import vision
from test_combinations import SimulatedD, SimulatedVLM
from test_detector import stub_prediction
from test_evaluate_core import fixture
from test_solo_extras import Simulated, mock_dual


def simulate(j, source):
    ident = source["id"]
    raw = combo._read(source)
    for i, query in enumerate(detector.QUERIES):
        tid = f"D00/{ident}/{i}"
        j.plan(tid, "D00", "dino_query", ident)
        j.execute(tid, dict(key=tid), lambda f:stub_prediction(raw,query))
    for variant in ("D03-020","D07-full-tiles"):
        family = variant[:3]
        tid = family+"/"+ident
        j.plan(tid, family, "dino_postprocess", ident)
        value = j.result("D00/"+ident)["nodes"]
        j.execute(tid, dict(key=tid), lambda f:{variant:dict(status="ok",nodes=value)})
    with patch.object(vision, "Server", Simulated), patch.object(solo, "_dual", mock_dual):
        for m in "QG":
            solo.infer(j,[source],m)
        solo.assemble(j,[source])
    with patch.object(vision, "Server", SimulatedVLM), patch.object(detector,"Detector",SimulatedD):
        combo.local_d(j,[source])
        for m in "QG":
            combo.infer(j,[source],m,[ident])
        combo.assemble(j,[source],[ident])


class Evaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)/"diagnostics"
        with contextlib.redirect_stdout(io.StringIO()), patch("sg_log.os.fsync"):
            cls.j = fixture(cls.folder)
            cls.source = sg_log.read(cls.folder/"manifest.json")["config"]["sources"][0]
            cls.ident = cls.source["id"]
            cls.empty = ex.evaluate(cls.folder,t02_ids=[])
            simulate(cls.j,cls.source)
        def files():
            return {p:p.stat().st_mtime_ns for p in cls.folder.rglob("*") if p.is_file()}
        cls.before = files()
        cls.report = ex.evaluate(cls.folder,t02_ids=[cls.ident])
        cls.after = files()

    def test_inventory(self):
        self.assertEqual(self.before,self.after)
        self.assertTrue(sg_log.packed(self.report))
        self.assertFalse(self.empty["complete"])
        self.assertTrue(self.report["complete"])
        self.assertEqual(self.empty["coverage"]["graphs"]["families"]["T02"]["expected"],0)
        self.assertEqual(self.report["coverage"]["graphs"]["families"]["T02"]["expected"],8)
        self.assertEqual(self.report["coverage"]["consensus"]["expected"],12)
        self.assertFalse(self.report["coverage"]["unexpected"])
        self.assertNotIn("BUD3",self.report["coverage"]["graphs"]["families"])
        self.assertNotIn("D00",self.report["coverage"]["graphs"]["families"])
        self.assertNotIn("V03",self.report["coverage"]["graphs"]["families"])
        self.assertEqual(self.report["bud3"]["Q"]["status"],"missing_isolated_S3")
        self.assertFalse(any(r["delta_ci95"] for r in self.empty["first"]["comparisons"]))

    def test_missing_and_retry(self):
        selected = self.report["selected"]["conditions"]
        first = self.report["first"]["conditions"]
        self.assertEqual(first["X01-G-schema"]["states"],{"upstream_failed":1})
        self.assertEqual(first["X01-G-schema"]["dependency_failures"],{"failed":1})
        self.assertEqual(selected["X01-G-schema"]["hits"],1)
        self.assertEqual(self.report["retry_changes"]["X01-G-schema"]["added"],[self.ident])
        self.assertEqual(selected["X01-Q-plain"]["missing"],{"invalid":1})
        self.assertEqual(selected["X01-Q-plain"]["normal_empty"],0)
        self.assertEqual(selected["X11-G-desc4096"]["missing"],{"truncated":1})
        self.assertEqual(selected["X11-G-desc4096"]["normal_empty"],0)
        self.assertEqual(selected["X09-G-full"]["dependency_failures"]["upstream_failed"],1)
        self.assertEqual(selected["X03-Q-pad5"]["normal_empty"],1)

    def test_scope(self):
        conditions = self.report["selected"]["conditions"]
        self.assertEqual(conditions["X02-Q-single"]["both"],1)
        self.assertNotIn("hits",conditions["X02-Q-single"])
        self.assertNotIn("hits",conditions["V00-shared-D"])
        self.assertEqual(conditions["V00-shared-D"]["factors"]["spatial_pairs"],2)
        self.assertEqual(conditions["X05-Q-group4"]["reasons"],{"target_outside_sample":1})
        self.assertEqual(conditions["X05-Q-group4"]["can_judge"],0)
        self.assertEqual(conditions["X06-Q-direction4"]["factors"]["answer_forward"],12)
        self.assertEqual(conditions["X07-Q-reverse-options:binary8"]["factors"]["answer_no"],24)
        self.assertEqual(conditions["X12-Q-S1-fixed"]["factors"]["edge_votes_3"],1)
        self.assertEqual(conditions["X12-Q-S1-fixed"]["factors"]["identical_edge_sets"],3)
        self.assertEqual(conditions["T02-QG:intersection"]["images"],1)
        self.assertEqual(conditions["T02-QGD:union"]["images"],1)
        self.assertEqual(conditions["BUD1-Q-D:F"]["groups_evaluated"],1)
        self.assertEqual(conditions["BUD2-Q-union"]["groups_evaluated"],1)

    def test_paired_and_shared(self):
        results = self.report["selected"]
        comparisons = {(r["base"],r["other"]):r for r in results["comparisons"]}
        self.assertEqual(comparisons["X06-Q-list","X07-Q-swap-id"]["identical_edge_sets"],1)
        self.assertEqual(comparisons["X02-Q-tiles","H10-Q-tiles"]["metric"],"both_endpoints")
        self.assertIn(("A-OQ-PQ","H03-Q-plus2"),comparisons)
        self.assertIn(("T02-QG:union","T02-QGD:union"),comparisons)
        self.assertIn(("T03-G-noD:F-agree","T03-G-noD"),comparisons)
        self.assertIn(("BUD1-Q-OM:F","BUD1-Q-D:F"),comparisons)
        cost = self.report["cost"]
        self.assertGreater(cost["combined"]["reused_inference_tasks"],0)
        self.assertGreater(cost["combined"]["retries"],0)
        self.assertGreater(cost["shared_dependency_tasks"],0)
        self.assertEqual(cost["conditions"]["X12-Q-S1-fixed1"]["reused_inference_tasks"],0)

    def test_count_and_cache_checks(self):
        s = ex.Snapshot(self.folder)
        tid = "graph/BUD2-Q-OM/"+self.ident
        g = s.result(tid,False)
        with self.assertRaisesRegex(ValueError,"pair budget"):
            ex.check_counts(s,tid,dict(g,selection={"b":99}))
        tid = f"solo/Q/{self.ident}/X12/S1-fixed1/0"
        s.tasks[tid]["cacheable"] = True
        with self.assertRaisesRegex(ValueError,"cached repeat"):
            ex.inventory(s,[self.ident],[self.ident])

    def test_keep_other_pair_after_recovery(self):
        gt = dict(id="x",group="holding",predicate="holding",
                  subject=dict(label="person",bbox=[0.,0.,.4,.7]),
                  object=dict(label="cup",bbox=[.4,.2,.6,.6]))
        nodes = [dict(gt["subject"],uid="a"),dict(gt["object"],uid="b"),
                 dict(uid="c",label="hat",bbox=[0.,0.,.1,.1])]
        tid = "graph/X06-Q-list/x"
        graph = dict(nodes=nodes,issues=[],failed=[],sample=[["a","b"],["a","c"]],
                     edges=[dict(task_id="t1",subject_id="a",object_id="b",predicate="holding"),
                            dict(task_id="t2",subject_id="a",object_id="c",predicate="wearing")])
        tasks = {tid:dict(parent_task_ids=["t1","t2"]),
                 "t1":dict(stage="pair",meta={"display":{"A":"a","B":"b"}}),
                 "t2":dict(stage="pair",meta={"display":{"A":"a","B":"c"}})}
        def status(t,first):
            return {tid:"upstream_failed","t2":"failed"}.get(t,"ok") if first else "ok"
        s = SimpleNamespace(tasks=tasks,status=status,result=lambda t,first:graph)
        first = ex.score(s,gt,tid,"",set(tasks),True)
        self.assertTrue(first["hit"])
        self.assertEqual(first["e"],1)
        self.assertEqual(first["missing_target"],[])
        self.assertEqual(first["missing"],{"failed":1})
        self.assertEqual(ex.score(s,gt,tid,"",set(tasks),False)["e"],2)
        graph["edges"] = graph["edges"][1:]
        absent = ex.score(s,gt,tid,"",set(tasks),True)
        self.assertNotIn("target_missing",absent["reasons"])
        self.assertFalse(absent["normal_empty"])

    def test_saved_core_inputs_only_censor_the_view_that_needs_them(self):
        """A stored core graph may look successful despite a recovered nested call."""
        for code, base in [("X09-Q-full","C-TQ"), ("X10-Q-revised","A-OQ-FQ"),
                           ("H05-Q-D-static","A-OQ-PQ"), ("T03-Q-noD","A-OQ-PQ")]:
            tid = "graph/" + code + "/x"
            parent = "graph/" + base + "/x"
            tasks = {tid:dict(parent_task_ids=[parent]), parent:dict(parent_task_ids=[]),
                     "request":dict(stage="P" if "-P" in base else "F")}
            graph = dict(nodes=[],edges=[],failed=[],issues=[])
            s = SimpleNamespace(tasks=tasks,core={base:True},closure=lambda keys:set(keys)|{"request"},
                                status=lambda k,first:"ok",result=lambda k,first:graph)
            with self.subTest(code=code):
                self.assertEqual(ex.response_view(s,tid,"",True,{"request":"failed"}),
                                 ("upstream_failed",None))
                self.assertEqual(ex.response_view(s,tid,"",False,{})[0],"ok")
                self.assertEqual(ex.response_view(s,tid,"",True,{})[0],"ok")
        # T03 reruns P only for disputed proposals. No other P should disable the graph.
        graph["checked"] = ["unrelated"]
        self.assertEqual(ex.response_view(s,tid,"",True,{"request":"failed"})[0],"ok")
        graph["checked"] = ["request"]
        self.assertEqual(ex.response_view(s,tid,"",True,{"request":"failed"})[0],"upstream_failed")

    def test_h11_controls_use_distinct_rechecks(self):
        tid = "graph/H11-Q-S2-recheck/x"
        parent = {"graph/A-OQ-FQ/x":"base","graph/A-D-PQ/x":"d","graph/A-OQ-PQ/x":"own"}
        tasks = {tid:dict(parent_task_ids=list(parent)), "d":dict(stage="P"),
                 "own":dict(stage="P"), "base":dict(stage="F")}
        s = SimpleNamespace(tasks=tasks, core={k.split("/")[1] for k in parent},
                            closure=lambda keys:{parent[k] for k in keys})
        recovered = {"base","d","own"}
        self.assertEqual(ex.recovered_core_inputs(s,tid,"",dict(checked=["d"]),recovered),["base","d"])
        self.assertEqual(ex.recovered_core_inputs(s,tid,"own",dict(checked=["d"]),recovered),["base","own"])


if __name__ == "__main__":
    unittest.main()
