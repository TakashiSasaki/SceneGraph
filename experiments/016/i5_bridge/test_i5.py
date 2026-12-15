"""CPU checks on the saved plan. Optional --live replays actual source images without a server."""
from copy import deepcopy
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

import plan
sys.path.insert(0,str(plan.HERE))
import run
import survey

LIVE = "--live" in sys.argv
if LIVE:
    sys.argv.remove("--live")
SAMPLE = plan.HERE/"reports/pilot-v1"


class Saved(unittest.TestCase):
    def test_survey(self):
        summary = survey.validate(SAMPLE)
        self.assertEqual(summary["states"],dict(absent=240,failed=180,pilot_no_seed=249,pilot_window=51))
        self.assertEqual((summary["direct_anchors"],summary["queries_with_windows"]),(65,15))
        self.assertEqual((summary["requests"],summary["distinct_requests"]),(18462,5430))
        self.assertEqual(summary["raw_frames_checked"],1086)
        self.assertEqual(sum(int(k)*n for k,n in summary["multiplicity"].items()),18462)
        self.assertEqual(plan.read(SAMPLE/"control.json")["conditions"]["R2-geo"]["frames"],156)

    def test_gates(self):
        for status in ("absent","failed","incomplete","pilot"):
            meta = dict(status=status,required=10,usable=1)
            with self.assertRaises(ValueError):
                plan.authorize(meta,False)
            if status!="pilot":
                with self.assertRaises(ValueError):
                    plan.authorize(meta,True)
        plan.authorize(dict(status="pilot",required=10,usable=1),True)
        plan.authorize(dict(status="full",required=10,usable=10),False)
        with self.assertRaises(ValueError):
            run.path("../other")
        self.assertEqual(plan.eligible("Q-D-Q","local"),["R5-Q-D-Q-local"])
        with self.assertRaises(ValueError):
            plan.eligible("Q+G","local")

    def test_r6_contradiction(self):
        pool = [dict(id=k,label=k,origin="R1-Q",bbox=[0.,0.,1.,1.]) for k in ("desk","shelf","book")]
        graph = dict(nodes=[dict(x,text="a",kind="item",color="red") for x in pool],
                     edges=[dict(subject_id="book",object_id="desk",predicate="on")])
        second = deepcopy(graph)
        second["edges"][0]["object_id"] = "shelf"
        second["nodes"][-1]["text"] = "b"
        nodes,data = plan.combine(pool,graph,second)
        self.assertEqual(nodes[-1]["text"],"")
        self.assertEqual(len(data["edges"]),2)
        self.assertEqual(data["nodes"][-1]["readings"]["Q"]["text"],"a")
        self.assertEqual(data["nodes"][-1]["readings"]["G"]["text"],"b")
        self.assertEqual(len(data["conflicts"]["multiple_parents"]),1)

    def test_no_future_or_other_clip(self):
        q = dict(segment="c",query_id="c-q03",at_ms=3000,text="箱を最後に見た場所")
        prefix = [dict(frame_id="c:0",clip_id="c",t_ms=2000)]
        first = dict(links=[dict(frame_id="c:0",t_ms=2000,bbox=[0,0,1,1])],entity_id="x")
        seed = dict(result=dict(ranked=[first]*5))
        case = plan.rq.plan_question(q,prefix,plan.METHODS,seed)
        self.assertEqual([a["stop"] for a in case["anchors"]],[3000]*3)
        self.assertEqual(len(list(plan.rq.tasks(case,plan.METHODS))),2)
        for bad in [dict(prefix[0],t_ms=3001),dict(prefix[0],clip_id="other")]:
            with self.assertRaises(ValueError):
                plan.rq.plan_question(q,[bad],plan.METHODS,seed)
        with self.assertRaises(ValueError):
            plan.rq.plan_question(q,[],plan.METHODS,seed)


@unittest.skipUnless(LIVE,"local TUM files required")
class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = plan.archive("tum-pilot-v1")
        cls.seg = plan.Segment("tum","freiburg1_desk")

    def test_question_and_evidence(self):
        q, = self.seg.select(["箱を最後に見た場所"])
        self.assertEqual(self.seg.select(["q03"]),[q])
        for invalid in (["q03",q["text"]],["q11"],["freiburg1_desk2-q01"]):
            with self.assertRaises(ValueError):
                self.seg.select(invalid)
        setup = plan.seed(self.src,self.seg,"Q-one")
        question = plan.question(self.seg,setup,q)
        self.assertEqual(len(question["windows"]),181)
        self.assertEqual(setup[1]["usable"],1)
        self.assertEqual(len(setup[1]["missing"]),88)
        self.assertEqual(setup[1]["status"],"pilot")
        self.assertEqual(plan.seed(self.src,self.seg,"G-staged")[1]["status"],"absent")
        with self.assertRaises(ValueError):
            plan.question(self.seg,setup,dict(q,at_ms=q["at_ms"]+1))
        with self.assertRaises(ValueError):
            plan.configure(self.src,self.seg,"Q-one","global",["q03"],False,plan.METHODS)
        with self.assertRaises(ValueError):
            plan.configure(self.src,self.seg,"Q-one","global",["q03"],True,["I6-Q"])
        shortened = plan.Segment("tum","freiburg1_desk",9999)
        self.assertEqual(plan.seed(self.src,shortened,"Q-one")[1]["status"],"absent")
        self.src.check_pin()

    def test_plan_and_replay_without_models(self):
        cfg = plan.configure(self.src,self.seg,"Q+G","global",["q03"],True,plan.METHODS)
        cfg["weights"] = self.src.cfg["assets"]
        pilot = cfg["plans"][0]
        self.assertEqual(len(pilot["before"]["unions"]),1)
        with TemporaryDirectory(dir=plan.HERE) as tmp:
            root = Path(tmp)/"run"
            plan.rq.register_run(root,cfg)
            run.check(root)
            journal = plan.rq.Journal(root,plan.digest(cfg))
            self.assertEqual(len(plan.rq.stage_jobs(journal,cfg,"Q",None)),181)
            self.assertEqual(len(plan.rq.stage_jobs(journal,cfg,"G",3)),3)
            self.assertIsNone(plan.rq.result(journal,cfg,pilot,"I5-Q"))
            self.assertFalse((root/"answers.jsonl").exists())
            with self.assertRaises(FileExistsError):
                plan.rq.register_run(root,cfg)
            bad = plan.read(root/"manifest.json")
            bad["config"]["plans"][0]["windows"].pop()
            plan.rq.write(root/"manifest.json",bad)
            with self.assertRaises(ValueError):
                run.check(root)
        self.src.check_pin()


if __name__=="__main__":
    unittest.main()
