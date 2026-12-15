"""CPU-only controls. Artificial inputs in these tests never enter the pilot report."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from interventions import (HERE,ARMS,alter,auxiliary,alignment,blob,bridge,delta,project,retrack,
                           slots,structured,literal)
from panels import panel,paired
from snapshot import catalog,read_reference,records,completed_lines
from judge import availability
from diagnose import ask
import ablate


def imitation(f,world):
    source = [g for g in world.values() if g["kind"]!="flash"]
    keys = {g["entity_id"]:"v"+str(i) for i,g in enumerate(source)}
    nodes = [dict(id=keys[g["entity_id"]],label=g["features"]["name"],bbox=g["bbox"],
                  kind="area" if g["kind"]=="place" else g["kind"]) for g in source]
    edges = [dict(subject_id=keys[g["entity_id"]],object_id=keys[g["parent_id"]],predicate=g["relation"])
             for g in source if g.get("parent_id")]
    return dict(condition="R1-Q",frame_id=f["frame_id"],task_id="imitation",
                outcome="ok",nodes=nodes,edges=edges)


class InterventionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        frames,_ = catalog()
        gt,qs,answers = read_reference(frames)
        cls.truth,cls.questions,cls.answers = gt,qs,answers
        cls.fs = [f for f in frames if f["scene_id"]=="s01"]
        cls.subset = {f["frame_id"] for f in cls.fs}
        cls.raw = {f["frame_id"]:imitation(f,gt[f["frame_id"]]) for f in cls.fs}
        cls.qs = qs[:10]
        cls.first = cls.fs[0]["frame_id"]

    def test_slots_from_text_never_answers(self):
        self.assertEqual(sum(slots(q)==slots(structured(q)) for q in self.questions),80)
        self.assertEqual(sum(slots(literal(q))==slots(structured(q)) for q in self.questions),72)
        q = dict(self.qs[9],scope_name="unrelated",target="unrelated",mode="move")
        self.assertEqual(slots(structured(q)),slots(self.qs[9]))
        self.assertNotIn("scope",structured(q))
        self.assertEqual(slots(structured(self.qs[2]))["filter"],{"mark":"A"})
        with self.assertRaises(ValueError):
            structured(dict(q,scope="hidden"))

    def test_only_whitelisted_fields(self):
        fid = self.first
        raw = deepcopy(self.raw[fid])
        raw["nodes"][0]["label"] = "Wrong shelf"
        raw["nodes"][0]["bbox"] = [0,0,1,1]
        raw["edges"] = []
        events,_,_ = bridge.convert([self.fs[0]],{fid:raw},"features")
        mapping,rows = alignment(self.fs[:1],self.truth,events,{fid},{fid:raw})
        self.assertEqual(rows[0]["correct_pairs"],0)
        channels = project(events,mapping,self.truth)
        for arm in ("box","id","window","coverage","history","parent"):
            edits = alter(events,channels,arm,900)
            report = delta(events,edits,arm)
            self.assertGreater(report["events"],0)
            self.assertEqual(edits[0]["features"]["name"],"Wrong shelf")
            self.assertEqual(len(edits),len(events))
            for a,b in zip(events,edits,strict=True):
                if arm!="parent":
                    self.assertFalse(b.get("parent_id"))
                if arm!="id":
                    self.assertEqual(a["entity_id"],b["entity_id"])
                if arm!="box":
                    self.assertEqual(a["bbox"],b["bbox"])
                if arm in ("window","history"):
                    self.assertEqual(b["valid_until_ms"],901)
                if arm in ("coverage","history"):
                    self.assertEqual(b["coverage"],"complete")
        with self.assertRaisesRegex(ValueError,"unexpected field"):
            delta(events,alter(events,channels,"id",0),"box")

    def test_no_new_detections_and_no_unmatched_parent(self):
        f = self.fs[0]
        event = dict(event_id="a",entity_id="track_a",frame_id=self.first,
                     bbox=[.1,.1,.2,.2],features={"name":"wrong"},kind="item")
        spare = dict(event,event_id="b",entity_id="track_b")
        mapping = {"a":"s01.piece0"}
        channels = project([event,spare],mapping,self.truth)
        self.assertFalse(channels["parent"])
        for arm in ("parent","box","window","history","id"):
            result = alter([event,spare],channels,arm,f["t_ms"])
            self.assertEqual(len(result),2)
            self.assertNotIn("parent_id",result[0])
            self.assertEqual(result[1],spare)

    def test_early_box_can_change_association_only(self):
        frames = self.fs[:2]
        left,right = [f["frame_id"] for f in frames]
        rows = {}
        for fid,x in ((left,.05),(right,.30)):
            rows[fid] = dict(frame_id=fid,outcome="ok",condition="R1-Q",task_id="test",edges=[],
                     nodes=[dict(id="a",label="item",bbox=[x,.1,x+.5,.8])])
        orig,_,_ = bridge.convert(frames,rows,"features")
        boxes = {fid+".a":{"bbox":[.18,.1,.68,.8]} for fid in rows}
        after = retrack(frames,rows,boxes)
        counts = delta(orig,after,"box_retrack")
        self.assertEqual(counts["fields"],{"bbox":2,"entity_id":1})
        self.assertNotEqual(orig[0]["entity_id"],orig[1]["entity_id"])
        self.assertEqual(after[0]["entity_id"],after[1]["entity_id"])

    def test_auxiliary_gate_is_separate(self):
        fs = [f for f in self.fs if f["t_ms"]==900]
        selected = {fs[0]["frame_id"]}
        original,_ = panel(self.fs,selected,self.raw,self.truth,self.qs,self.answers)
        q,a = auxiliary(self.fs,self.truth,self.qs,self.answers)
        aux,_ = panel(fs,selected,self.raw,self.truth,q,a)
        self.assertEqual({r["gate"] for r in original["base"]},{"not_sampled"})
        self.assertEqual({r["gate"] for r in aux["base"]},{"ready"})
        self.assertEqual(sum(r["ok"] for r in aux["base"]),2)
        self.assertEqual(sum(r["ok"] for r in aux["window"]),2)
        self.assertEqual(sum(r["ok"] for r in aux["coverage"]),5)
        self.assertEqual(self.answers["s01-q01"]["at_ms"],0)
        self.assertEqual(a["s01-q01"]["acceptable"][0]["seen"],[900,900])

    def test_prefix_same_baseline_as_existing_judge(self):
        result,_ = panel(self.fs,self.subset,self.raw,self.truth,self.qs,self.answers)
        events,_,_ = bridge.convert(self.fs,self.raw,"features")
        mapping,_ = alignment(self.fs,self.truth,events,self.subset,self.raw)
        gates = {q["query_id"]:availability(q,self.answers[q["query_id"]],self.fs,self.subset,self.raw)
                 for q in self.qs}
        original = ask(self.fs,self.qs,self.answers,self.truth,events,mapping,gates)
        current = {r["query_id"]:r for r in result["base"]}
        for r in original:
            self.assertEqual({k:current[r["query_id"]][k] for k in r},r)
        self.assertEqual(paired(result["base"],result["parsed"])["counts"]["changed_decision"],0)
        self.assertEqual(paired(result["base"],result["box"])["counts"]["changed_decision"],0)
        id_only = {r["family"]:r for r in result["id"]}
        self.assertTrue(id_only["q08"]["ok"])
        self.assertFalse(current["s01-q08"]["ok"])
        self.assertTrue(next(r for r in result["history"] if r["family"]=="q09")["ok"])

    def test_incomplete_export_and_future_exclusion(self):
        now = {k:v for k,v in self.raw.items() if k==self.first}
        summary,log = panel(self.fs,self.subset,now,self.truth,self.qs,self.answers)
        self.assertEqual({r["gate"] for r in summary["base"]},{"ready","pending"})
        self.assertEqual({r["at_ms"] for r in log},{0})
        self.assertEqual(len(log),len(ARMS))
        missing = {k:v for k,v in self.raw.items() if k!=self.fs[1]["frame_id"]}
        stages,_ = panel(self.fs,self.subset,missing,self.truth,self.qs,self.answers)
        self.assertTrue(any(r["gate"]=="incomplete_prefix" for r in stages["base"]))
        failed = {self.first:dict(now[self.first],outcome="truncated")}
        loss,_ = panel(self.fs,self.subset,failed,self.truth,self.qs,self.answers)
        self.assertEqual({r["gate"] for r in loss["base"]},{"failed","pending"})
        with self.assertRaises(ValueError):
            paired(summary["base"],loss["base"])

    def test_archive_and_partial_line_safety(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            f = Path(tmp)/"rows"
            f.write_bytes(b'{"n":1}\n{"incomplete"')
            self.assertEqual(list(completed_lines(f)),[{"n":1}])
            with self.assertRaises(ValueError):
                records(f.read_bytes())
        with self.assertRaises(ValueError):
            ablate.archive("synthetic-pilot-v1","../abc")
        with self.assertRaises(ValueError):
            ablate.run("synthetic-pilot-v1",report="../test")

    def test_all_288_artificial_inputs_separate_from_measurement(self):
        # Here the visible predictions are deliberately perfect. They are never written to a run.
        fs,_ = catalog()
        raw = {f["frame_id"]:imitation(f,self.truth[f["frame_id"]]) for f in fs}
        self.assertEqual(len(raw),288)
        intended = {"q01","q04","q07"}
        for sid in sorted({f["scene_id"] for f in fs}):
            frames = [f for f in fs if f["scene_id"]==sid]
            qs = [q for q in self.questions if q["scene_id"]==sid]
            result,_ = panel(frames,set(raw),raw,self.truth,qs,self.answers)
            for arm,rows in result.items():
                expected = intended
                if arm=="id":
                    expected = intended|{"q08"}
                elif arm in ("coverage","history"):
                    expected = intended|{"q05","q06","q09","q10"}
                self.assertEqual({r["gate"] for r in rows},{"ready"})
                self.assertEqual({r["family"] for r in rows if r["ok"]},expected)


if __name__=="__main__":
    unittest.main()
