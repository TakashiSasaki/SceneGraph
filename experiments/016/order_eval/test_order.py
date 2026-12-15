"""No writes to runs. Small artificial responses plus read-only audit of the real r22 archive."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import evaluate as ev
from evaluate import src
from source import base


def instance():
    return {"nodes":[dict(id="n1",kind="container",label="box",text="A1",color="blue",
                          bbox=[100,200,300,450])],"edges":[]}


def simulate(data,model="Q",outcome="ok",stop="stop"):
    text = json.dumps(data)
    payload = dict(finish_reason=stop,http_status=200,text=text,data=data)
    raw = dict(choices=[dict(finish_reason=stop,message=dict(content=text))])
    if outcome=="ok":
        try:
            payload.update(base.decode(model,data))
        except (KeyError,ValueError,TypeError,AttributeError):
            pass
    return src.interpret(model,outcome,payload,raw)


class Status(unittest.TestCase):
    def test_pending_and_no_selected_result_never_count(self):
        for reason in (*src.PENDING,"failed","interrupted","http_error"):
            s = src.interpret("Q",reason,{},None)
            self.assertEqual(s["status"],reason)
            self.assertEqual(s["nodes"],[])
        self.assertEqual(src.interpret("Q","ok",{},None)["status"],"missing_response")

    def test_strict_response_rules(self):
        self.assertEqual(simulate(instance(),stop="length")["status"],"truncated")
        self.assertEqual(simulate(instance(),outcome="invalid")["status"],"invalid")
        self.assertEqual(simulate({"edges":[],"nodes":[]})["status"],"empty_graph")
        self.assertEqual(simulate({"nodes":[]})["status"],"invalid_schema")
        bad = instance()
        bad["nodes"].append(deepcopy(bad["nodes"][0]))
        self.assertEqual(simulate(bad)["status"],"invalid")
        for key,value in (("label","  "),("bbox",[1,3,1,4]),("bbox",[1,2,3,1001]),
                          ("color",False),("text",None),("kind","foo"),("id","n99")):
            wrong = instance()
            wrong["nodes"][0][key] = value
            self.assertTrue(simulate(wrong)["status"].startswith("invalid"))
        for target in ("n1","n2"):
            broken = instance()
            broken["edges"] = [dict(subject_id="n1",predicate="inside",object_id=target)]
            discarded = simulate(broken)
            self.assertEqual(discarded["status"],"invalid_edges")
            self.assertEqual(discarded["nodes"],[])

    def test_duplicate_keys_and_malformed_json(self):
        for text in ('{"nodes":[],"nodes":[],"edges":[]}',"{"):
            raw = dict(choices=[dict(finish_reason="stop",message=dict(content=text))])
            result = src.interpret("Q","ok",dict(http_status=200,text=text,finish_reason="stop"),raw)
            self.assertEqual(result["status"],"invalid_json")

    def test_decode_normalization_for_each_model(self):
        for model,expected in (("Q",[.1,.2,.3,.45]),("G",[.2,.1,.45,.3])):
            result = simulate(instance(),model)
            self.assertEqual(result["status"],"usable")
            self.assertEqual(result["nodes"][0]["bbox"],expected)

    def test_sent_bytes_and_hash_are_both_checked(self):
        req = dict(wire_sha256="sent",origin=dict(wire="canonical"))
        wire = dict(sha256="sent",root=["nodes","edges"])
        files = {"wire.json":"hash"}
        answer = dict(wire=wire,payload_sha256="canonical")
        with patch.object(src,"read",return_value=wire):
            src.verify_wire(req,req,"test",wire,files,Path("."),answer)
            for wrong in (dict(answer,payload_sha256="sent"),dict(answer,wire={})):
                with self.assertRaises(ValueError):
                    src.verify_wire(req,req,"test",wire,files,Path("."),wrong)
        with patch.object(src,"read",return_value=dict(wire,root=["edges","nodes"])):
            with self.assertRaisesRegex(ValueError,"serialization"):
                src.verify_wire(req,req,"test",wire,files,Path("."),answer)


class Actual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.units,cls.rows = src.collected()
        cls.history = ev.routes()
        cls.first = cls.units["r22_00000000"]

    def score(self,n,answer=None):
        unit = self.units[f"r22_{n:08d}"]
        if answer is None:
            oracle = ev.scoring.oracle(unit)
            answer = dict(status="usable",nodes=oracle["nodes"],edges=oracle["edges"])
        return ev.score_frame(dict(model="Q",arm="test",**answer),unit,self.history)

    def test_pinned_baselines_and_scope(self):
        self.assertEqual(len(self.rows),48)
        scored = [ev.score_frame(r,self.units[r["id"]],self.history) for r in self.rows]
        for model,status in (("Q",{"truncated":3,"empty_graph":3}),("G",{"invalid":6})):
            arm = [r for r in scored if r["model"]==model and r["arm"]=="baseline"]
            z = ev.summary(arm)
            self.assertEqual(z["statuses"],status)
            self.assertEqual(z["hits"]["matched"],0)
            self.assertEqual(z["usable"],0)
            self.assertEqual(z["planned_truth"],dict(visible=72,items=20,boxes=40,coded=44,valid_edges=66,
                focus_visible=4,focus_hidden=2,nested_visible=4,full_visible=4))
        for r in scored:
            if r["status"]!="usable":
                self.assertEqual(sum(r["hit"].values()),0)
            self.assertEqual(r["meta"]["clip_id"],"r22")
            self.assertEqual(r["order"]["root"][0],"nodes" if r["arm"].startswith("root") else "edges")
            self.assertEqual(r["order"]["fields"]["nodes"][0],
                             "id" if r["arm"].endswith("fields") else "bbox")

    def test_control_matches_all_projected_objects(self):
        for i in range(6):
            row = self.score(i)
            t,h = row["truth"],row["hit"]
            for pred,truth in (("named","visible"),("items_named","items"),("boxes_named","boxes"),
                               ("box_kind_code","boxes"),("exact_code","coded"),("correct_edge","valid_edges"),
                               ("full_route","full_visible"),("nested_route","nested_visible")):
                self.assertEqual(h[pred],t[truth])
            self.assertEqual(h["focus_read"],int(i not in (2,3)))

    def test_correct_role_and_code_with_wrong_name(self):
        oracle = ev.scoring.oracle(self.first)
        node, = [n for n in oracle["nodes"] if n["text"]=="A1"]
        node["label"] = "A1"
        r = self.score(0,dict(status="usable",nodes=oracle["nodes"],edges=oracle["edges"]))
        self.assertEqual(r["hit"]["box_kind_code"],r["truth"]["boxes"])
        self.assertEqual(r["hit"]["boxes_named"],r["truth"]["boxes"]-1)
        self.assertEqual(r["hit"]["nested_route"],0)
        self.assertEqual(r["hit"]["focus_read"],1)

    def test_path_requires_all_edges_and_labels(self):
        for child,expected in (("A1",1),("N1",0),("S1",0),("P7",0)):
            oracle = ev.scoring.oracle(self.first)
            n, = [n for n in oracle["nodes"] if n["text"]==child]
            reduced = [e for e in oracle["edges"] if e["subject_id"]!=n["id"]]
            row = self.score(0,dict(status="usable",nodes=oracle["nodes"],edges=reduced))
            self.assertEqual(row["hit"]["full_route"],0)
            self.assertEqual(row["hit"]["nested_route"],expected)
        bad = ev.scoring.oracle(self.first)
        focus, = [n for n in bad["nodes"] if n["text"]=="P7"]
        focus["text"] = "H3"
        row = self.score(0,dict(status="usable",nodes=bad["nodes"],edges=bad["edges"]))
        self.assertEqual(row["hit"]["focus_named"],1)
        self.assertEqual(row["hit"]["focus_read"],0)
        self.assertEqual(row["hit"]["nested_route"],0)

    def test_closed_scope_cannot_receive_credit(self):
        noisy = instance()
        noisy["nodes"][0].update(label="bottle",kind="item",text="P7")
        for idx in (2,3):
            result = self.score(idx,simulate(noisy))
            self.assertEqual(result["hit"]["spurious_bottle_frame"],1)
            self.assertEqual(result["hit"]["focus_box"],0)
            self.assertEqual(result["hit"]["focus_read"],0)

    def test_no_partial_publish_or_indirect_credit(self):
        empty = self.score(0,simulate(dict(nodes=[],edges=[])))
        planned = self.score(1,src.interpret("Q","planned",{},None))
        pairs = ev.paired([empty,planned],[self.score(0),self.score(1)])
        self.assertEqual(pairs["complete_pairs"],1)
        self.assertEqual(pairs["both_usable"],0)
        self.assertEqual(pairs["mutual_differences"],{})
        self.assertEqual(pairs["differences"]["full_route"],1)
        self.assertRaisesRegex(ValueError,"different frame",ev.paired,[planned],[self.score(0)])
        with self.assertRaisesRegex(ValueError,"incomplete"):
            ev.publish(dict(complete=False,pending=1),[],b"")
        with self.assertRaisesRegex(ValueError,"partial credit"):
            self.score(0,dict(status="invalid",nodes=simulate(instance())["nodes"],edges=[]))

    def test_render_complete_report_in_memory(self):
        # A finished shape test, with fixture responses assigned only in memory. No results are saved.
        fake = []
        for r in self.rows:
            replacement = simulate(instance() if r["arm"]=="fields" else dict(nodes=[],edges=[]))
            fake.append(dict(r,**replacement))
        with patch.object(src,"collected",return_value=(self.units,fake)):
            report,rows,output = ev.build()
        self.assertTrue(report["complete"])
        self.assertEqual(len(output.splitlines()),48)
        self.assertEqual(report["paired"]["G"]["baseline→fields"]["differences"]["usable"],6)
        self.assertEqual(json.loads(ev.packed(report))["conditions"]["Q"]["baseline"]["usable"],0)
        md = ev.report_md(report,rows).decode()
        self.assertIn("baseline→root",md)
        self.assertIn("正しい親子関係",md)
        for group in md.split("\n\n"):
            if group.startswith("|"):
                self.assertEqual(len({line.count("|") for line in group.strip().splitlines()}),1)


if __name__=="__main__":
    unittest.main()
