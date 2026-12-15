"""CPU-only tests. No model calls, independent predictions, annotation content or frozen decisions."""
from collections import Counter
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import check
import register as reg
import isolate
import review_edges as reviewer


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,cls.scopes = reg.audit.validate_plan()

    def test_registered_timing_and_routes(self):
        routes = reg.routes(self.rows,self.scopes)
        self.assertEqual(len(routes),72)
        for phase in reg.TIMING:
            subset = [r for r in routes if r["phase"]==phase]
            self.assertEqual(Counter(r["old_ledger"] for r in subset),{"additional":30,"listed":6})
            self.assertEqual(sum(r["solo"]!="-" for r in subset),14)
        with patch.object(reg.budget,"route",return_value=["Q","G"]):
            with self.assertRaises(ValueError):
                reg.routes(self.rows,self.scopes)

    def test_pending_and_reviewed(self):
        report,info = reg.inventory(self.rows,self.scopes)
        self.assertEqual((info["parent_outputs"],info["child_outputs"]),(3180,2180))
        self.assertEqual([r["images"] for r in report if r["task"]=="V03/{id}"],[20])
        self.assertTrue(all(r["owner"]=="test-extra-v1" for r in report))
        other = dict(mode="reviewed",sample_ids=self.scopes["sample20"],detector=None,hybrid="H10-low",triple="T02")
        rows,_ = reg.inventory(self.rows,self.scopes,other)
        tasks = {r["task"]:r["images"] for r in rows}
        self.assertEqual(tasks["graph/X02-Q-tiles/{id}"],60)
        self.assertEqual(tasks["D03/{id}"],60)
        self.assertEqual(tasks["consensus/T02-QG/{id}"],20)
        self.assertEqual(tasks["graph/T02-G-GQD/{id}"],20)
        self.assertNotIn("graph/T03-Q-noD/{id}",tasks)

    def test_all_2304_synthetic_scopes(self):
        cases = reg.alternatives(self.rows)
        self.assertEqual(cases,{"none":768,"T02":768,"T03":768})
        plan = reg.ext.resolve(dict(mode="reviewed",sample_ids=["a"],detector=None,hybrid="H10-low",triple=None),
                               ["a","b"],["a"],"fixture")
        plan["records"][0]["graphs"].remove("X02-G-tiles")
        with self.assertRaises(ValueError):
            reg.decision_closure(plan,reg.lookup(self.rows))

    def test_review_roster_is_not_a_judgment(self):
        counts = reg.review_counts(self.rows,self.scopes)
        for phase,expected in (("dev40",130),("test",283)):
            chosen = [r for r in counts if r["scope"]==phase]
            self.assertEqual(sum(r["recorded"] for r in chosen),expected)
            self.assertTrue(all(r["review_pending"]+r["signed"]==r["recorded"] for r in chosen))

    def test_bad_declaration_does_not_pass(self):
        with tempfile.TemporaryDirectory(dir=reg.HERE) as temp:
            p = Path(temp)/"scope.json"
            bad = [{"test_extensions":None},{},{"test_extensions":{},"review_scope":"later"},
                   {"test_extensions":dict(mode="pending_review",sample_ids=self.scopes["sample20"],**reg.ext.PENDING),
                    "readiness_sha256":"bad"}]
            for record in bad:
                p.write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    check.verify_decision(p,self.rows,self.scopes)

    def test_queue_structure_and_changed_key(self):
        q = [[ "core","dev8-v1","dev8","linksQ","linksG","assemble" ]]
        history = [dict(job=q[0],key="old",event="done")]
        rows = check.ordinal(q,history)
        self.assertEqual(rows[0]["event"],"code_changed")
        history.append(dict(job=q[0],key=rows[0]["dispatch_key"],event="done"))
        self.assertEqual(check.ordinal(q,history)[0]["event"],"done")
        problems = check.stages(rows,{})
        self.assertTrue(any("before" in p for p in problems))
        self.assertTrue(any("timing" in p for p in problems))

    def test_core_boundary_filters_only_expected_extra_graphs(self):
        def t(code,parents=()):
            return dict(unit_id="i",condition_id=code,parent_task_ids=list(parents))
        extra = "graph/X01-Q-schema/i"
        key = "graph/C-JQ/i"
        run = SimpleNamespace(tasks={key:t("C-JQ"),extra:t("X01-Q-schema")},parents={})
        reduced,excluded = isolate.core_projection(run)
        self.assertEqual(list(reduced.tasks),[key])
        self.assertEqual(excluded,{"X01-Q-schema":1})
        self.assertEqual(len(run.tasks),2)
        for links in ({"reused_from":extra},{"parent_task_ids":[extra]}):
            run.tasks[key]=dict(t("C-JQ"),**links)
            with self.assertRaises(ValueError):
                isolate.core_projection(run)
        run.tasks[key]=t("C-JQ")
        run.tasks["graph/OTHER/i"]=t("OTHER")
        with self.assertRaises(ValueError):
            isolate.core_projection(run)

    def test_detect_solo_model_mixing(self):
        k = "solo/Q/i/X01/schema/1"
        task = dict(task_id=k,state="finished",unit_id="i",parent_task_ids=[])
        mock = SimpleNamespace(tasks={k:task},models={k:"Q"})
        self.assertEqual(isolate.check_solo_extras(mock),{"Q_requests":1})
        mock.models[k]="G"
        with self.assertRaises(ValueError):
            isolate.check_solo_extras(mock)
        mock.models[k]="Q"
        task["reused_from"]="G/objects/i"
        mock.tasks["G/objects/i"]=dict(task,task_id="G/objects/i")
        with self.assertRaises(ValueError):
            isolate.check_solo_extras(mock)

    def test_extra_review_and_blinding(self):
        nodes = [dict(uid="x",id="x",label="hat",bbox=[.1,.1,.2,.2]),dict(uid="y",id="y",label="cup",bbox=[.5,.5,.6,.6])]
        a = dict(subject_id="x",object_id="y",predicate="on")
        b = dict(subject_id="y",object_id="x",predicate="on")
        graph = dict(nodes=nodes,edges=[a],failed=[])
        src = dict(id="a",sha256="f"*64)
        parent = SimpleNamespace(config=dict(sources=[src],phase="smoke"),run_id="p",status=lambda k,f:"ok",
                                 result=lambda k,f:graph)
        result = {"graph/BUD1-Q-OM/a":dict(graph,full=dict(graph,edges=[b]),selection=[]),
                  "D00/a":graph,"V03/a":dict(edges=[a])}
        record = dict(id="a",graphs=["BUD1-Q-OM","V00-shared-D"],consensus=[],v03=True)
        child = SimpleNamespace(config=dict(source_run="p"),plan=dict(phase="smoke",decision=dict(sample_ids=["a"]),
                              records=[record]),status=lambda k,f:"ok",result=lambda k,f:result[k])
        public,origins,rows,images,status = reviewer.collect(parent,child)
        self.assertEqual((len(public),len(origins),len(rows),len(images)),(2,2,39,1))
        self.assertEqual(status["edges"],39)
        self.assertIn("BUD1-Q-OM:F",status["conditions"])
        self.assertNotIn("V00-shared-D",status["conditions"])
        self.assertNotIn("BUD1",json.dumps(public))
        self.assertNotIn("sha256",json.dumps(public))

    def test_smoke_real_saved_answers_match_existing_count(self):
        with tempfile.TemporaryDirectory(dir=reg.HERE) as temp,patch.object(reviewer,"HERE",Path(temp)):
            result = reviewer.build("blank","smoke-v1")
            self.assertEqual((result["core_images"],result["unique"],result["edges"]),(1,46,76))
            page = (reviewer.folder("blank")/"blind/index.html").read_text("utf-8")
            self.assertNotIn("/*ITEMS*/[]",page)
            self.assertNotIn("A-OQ-PQ",page)
            self.assertEqual(reviewer.tabulate("blank",[])["reviewers"],{})


if __name__=="__main__":
    unittest.main(verbosity=2)
