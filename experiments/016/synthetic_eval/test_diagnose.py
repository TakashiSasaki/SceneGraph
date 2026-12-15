"""CPU only. Synthetic inventory and artificial predictions. No model calls or run modifications."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from snapshot import HERE,blob,check,catalog,completed_lines,read_reference,records,audit_rows
from alignment import assign,observations,repair,scripted,tracking
from judge import Judge,availability
import diagnose
import bridge
import history


def artificial(frame,gt):
    """Visible labels, kinds, boxes and edges, with no aliases, marks or survey status."""
    world = [g for g in gt.values() if g["kind"]!="flash"]
    ids = {g["entity_id"]:"n"+str(i+1) for i,g in enumerate(world)}
    nodes,edges = [],[]
    for g in world:
        key = ids[g["entity_id"]]
        nodes.append(dict(id=key,label=g["features"]["name"],kind="area" if g["kind"]=="place" else g["kind"],
                          text="",color="",bbox=g["bbox"]))
        if g.get("parent_id"):
            edges.append(dict(subject_id=key,object_id=ids[g["parent_id"]],predicate=g["relation"]))
    return dict(frame_id=frame["frame_id"],condition="R1-Q",task_id="test",outcome="ok",nodes=nodes,edges=edges)


class AlignmentTests(unittest.TestCase):
    def test_multiple_possible_matches(self):
        # a is able to match either. b can only match left. A greedy assignment would lose one.
        truth = {"left":{"bbox":[0,0,.6,1]},"right":{"bbox":[.2,0,.8,1]}}
        candidates = [{"event_id":"a","bbox":[.05,0,.65,1]},{"event_id":"b","bbox":[0,0,.4,1]}]
        self.assertEqual(assign(candidates,truth),{"a":"right","b":"left"})
        self.assertEqual(assign(candidates[:1],truth),{"a":"left"})
        self.assertFalse(assign(candidates,truth,.95))
        self.assertFalse(assign([],truth))

    def test_snapshot_safety(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            folder = Path(tmp)
            p = folder/"rows"
            p.write_bytes(b'{"i":1}\n{"i"')
            self.assertEqual(list(completed_lines(p)),[{"i":1}])
            with self.assertRaises(ValueError):
                records(p.read_bytes())
            with self.assertRaises(ValueError):
                diagnose.output_path("../changed","1234567812345678")
            source = dict(frame_id="a",clip_id="c",time_s=0,t_ms=0,sha256="sha",id="i")
            row = dict(**source,run_id="mock",condition="R1-Q",task_id="R1-Q/i",outcome="ok",
                       source_ref="../outside",nodes=[],edges=[],text="")
            tasks = {"R1-Q/i":dict(state="finished",outcome="ok",input_artifact_ids=["sha"],
                                    response_artifact_id="ref")}
            artifacts = {"ref":dict(path="../outside",kind="response",run_id="mock")}
            with self.assertRaisesRegex(ValueError,"invalid response link"):
                audit_rows("mock",[source],[row],folder,tasks,artifacts)

    def test_common_item_denominator(self):
        a = dict(condition="R1-Q",kind="item",frame_id="a",reference="one",event_id=None)
        rows = [a,dict(a,condition="R1-G",event_id="seen"),dict(a,frame_id="other",event_id="seen")]
        pair = diagnose.paired_observations(rows)["R1-Q->R1-G"]
        self.assertEqual(pair["aligned"],{"gain":1})
        self.assertEqual((pair["items"],pair["joint_frames"]),(1,1))


class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fs,_ = catalog()
        cls.gt,qs,cls.answers = read_reference(fs)
        cls.frames = fs
        cls.questions = qs
        cls.fs = fs[:36]
        cls.qs = qs[:10]
        events,mapping = scripted(cls.fs,cls.gt,True)
        cls.idx = history.index_frames(cls.fs,events,"K3")
        cls.judge = Judge(cls.fs,cls.gt,cls.idx,mapping)

    def grade(self,number,change=lambda x:None):
        q = self.qs[number-1]
        ans = bridge.answer(self.idx,q,4)
        change(ans)
        return self.judge.evaluate(q,self.answers[q["query_id"]],ans,dict(gate="ready"))

    def test_all_oracle_controls(self):
        for metadata,expected in [(False,32),(True,80)]:
            values = []
            for i in range(8):
                values += diagnose.scene_controls(self.frames[36*i:36*(i+1)],self.questions[10*i:10*(i+1)],
                                                  self.answers,self.gt,metadata)
            self.assertEqual(len(values),80)
            self.assertEqual(sum(r["ok"] for r in values),expected)
            if not metadata:
                self.assertEqual({r["family"] for r in values if r["ok"]},{"q01","q04","q07","q08"})

    def test_clock_and_failures(self):
        q = self.qs[6]
        a = self.answers[q["query_id"]]
        fs = self.fs
        selected = {f["frame_id"] for f in fs}
        ready = {k:{"outcome":"ok"} for k in selected}
        pilot = {f["frame_id"] for f in fs if f["t_ms"]==900}
        self.assertEqual(availability(q,a,fs,pilot,ready)["gate"],"not_sampled")
        for t,status in ((2100,"pending"),(10000,"pending"),(900,"incomplete_prefix"),(20000,"ready")):
            subset = {f["frame_id"]:ready[f["frame_id"]] for f in fs if f["t_ms"]!=t}
            self.assertEqual(availability(q,a,fs,selected,subset)["gate"],status)
        ready[fs[11]["frame_id"]] = {"outcome":"truncated"}
        self.assertEqual(availability(q,a,fs,selected,ready)["gate"],"failed")

    def test_path_and_clock(self):
        self.assertTrue(self.grade(7)["ok"])
        def wrong_time(a):
            a["ranked"][0]["links"][1]["t_ms"] = 0
        def typed_name_only(a):
            a["ranked"][0]["links"][1]["bbox"] = None
        def relation(a):
            a["ranked"][0]["links"][0]["relation"] = "inside"
        def wrong_name(a):
            a["ranked"][0]["path"][0] = "different"
        def missing_before(a):
            a["ranked"][0]["before"]["links"] = []
        self.assertFalse(self.grade(7,wrong_time)["ok"])
        self.assertFalse(self.grade(1,typed_name_only)["ok"])
        self.assertFalse(self.grade(1,relation)["ok"])
        self.assertFalse(self.grade(1,wrong_name)["ok"])
        self.assertFalse(self.grade(8,missing_before)["ok"])

    def test_different_object(self):
        def other(a):
            a["ranked"][0]["links"][0]["event_id"] = self.fs[0]["frame_id"]+".piece6"
        item = self.grade(1,other)
        self.assertEqual(item["diagnosis"],"different_entity")
        self.assertFalse(item["ok"])

    def test_unverified_claims(self):
        empty = self.grade(9,lambda a:a.update(ranked=[]))
        self.assertTrue(empty["state_match"])
        self.assertEqual(empty["diagnosis"],"unknown_without_support")
        self.assertFalse(self.grade(10,lambda a:a.pop("scope_evidence"))["ok"])
        duplicate = self.grade(5,lambda a:a["members"].append(a["members"][0]))
        self.assertEqual(duplicate["fp"],1)
        self.assertFalse(duplicate["ok"])
        missing = self.grade(6,lambda a:a["members"].pop())
        self.assertEqual(missing["fn"],1)
        self.assertFalse(missing["ok"])

    def test_tracking_and_repair(self):
        raw = {f["frame_id"]:artificial(f,self.gt[f["frame_id"]]) for f in self.fs}
        events,_,_ = bridge.convert(self.fs,raw,"features")
        mapping,stats,_ = observations(self.fs,set(raw),raw,events,self.gt)
        self.assertEqual(stats["item_matched"],stats["item_visible"])
        self.assertEqual(stats["flash_matched"],0)
        tracks = tracking(self.fs,events,self.gt,mapping,set(raw))
        self.assertEqual(tracks["across_session_focus_split"],1)
        gates = {q["query_id"]:dict(gate="ready") for q in self.qs}
        def answers(obs):
            return diagnose.ask(self.fs,self.qs,self.answers,self.gt,obs,mapping,gates)
        base = answers(events)
        self.assertEqual(base[7]["diagnosis"],"session_split")
        self.assertTrue(base[0]["ok"])
        self.assertEqual(base[4]["f1"],1)
        self.assertFalse(base[4]["ok"])
        for mode in ("id","name","relation"):
            fixed = repair(events,mapping,self.gt,mode)
            self.assertEqual(len(fixed),len(events))
            self.assertTrue(answers(fixed)[7]["ok"])
            self.assertFalse(any("mark" in e["features"] for e in fixed))

    def test_end_to_end_artificial_288(self):
        predictions = {k:{} for k in diagnose.CONDITIONS}
        predictions["R1-Q"] = {f["frame_id"]:artificial(f,self.gt[f["frame_id"]]) for f in self.frames}
        report,_,_ = diagnose.analyze(self.frames,set(predictions["R1-Q"]),predictions,
                                     self.gt,self.questions,self.answers)
        summary = report["summary"]
        self.assertEqual(summary["R1-G/features"]["gates"],{"pending":80})
        self.assertEqual(summary["R1-Q/features"]["strict"],24)
        self.assertEqual(summary["R1-Q/oracle_id"]["strict"],32)
        self.assertEqual(report["paired"]["R1-Q/features->R1-Q/oracle_id"]["gain"],8)

    def test_no_future_majority_id(self):
        q = self.qs[0]
        index = deepcopy(self.idx)
        events = index["entities"]["s01.piece0"]
        other = index["entities"]["s01.piece1"]
        mapping = dict(self.judge.assignment)
        # Swap the two future frame associations without changing the first frame.
        for left,right in zip(events[1:],other[1:]):
            mapping[left["event_id"]],mapping[right["event_id"]] = "s01.piece1","s01.piece0"
        judge = Judge(self.fs,self.gt,index,mapping)
        self.assertFalse(judge.mixed("s01.piece0",0))
        self.assertTrue(judge.mixed("s01.piece0",2100))
        row = judge.evaluate(q,self.answers[q["query_id"]],bridge.answer(index,q,4),dict(gate="ready"))
        self.assertTrue(row["ok"])


if __name__=="__main__":
    unittest.main()
