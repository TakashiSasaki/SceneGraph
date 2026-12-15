"""Regression tests for synthetic reference and independent pixel gates."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import unittest
import numpy as np

import questions as q
import script_reference as s
import measure_masks as m
import label_support as labels
import inspect_questions as viewer
import review
import later_views


def images(clip,worlds):
    # A deliberately tiny, artificial presence fixture. Never saved as a measurement.
    records = {}
    for t,world in enumerate(worlds):
        for i,frame in enumerate(q.frames(clip,t)):
            rows = {}
            for k in world:
                hidden = any(world[a]["closed"] for a in s.route(world,k)[:-1])
                rows[k] = dict(id=k,pixels=int(not hidden),bbox=None if hidden else [0,0,1,1])
            records[frame["frame_id"]] = dict(frame_id=frame["frame_id"],time=frame["t_ms"],
                                            phase=t,view=i,objects=rows)
    return records


class Script(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orig,cls.other,states,answers,cls.stat = s.build()
        cls.states = {(r["segment"],r["phase"]):r["objects"] for r in states}
        cls.refs = {a["query_id"]:a for a in answers}

    def test_public_inputs_only(self):
        self.assertEqual(len(self.orig),240)
        self.assertEqual(len(self.other),240)
        self.assertEqual(len(self.refs),240)
        for a,b in zip(self.orig,self.other,strict=True):
            for row in (a,b):
                self.assertEqual(set(row),{"segment","at_ms","text","query_id"})
                self.assertNotRegex(row["text"],"focus|USB|海の図鑑")
                self.assertEqual({k:row[k] for k in ("query_id","at_ms","segment")},
                                 {k:self.refs[a["query_id"]][k] for k in ("query_id","at_ms","segment")})
            self.assertNotEqual(a["text"],b["text"])
        self.assertEqual(self.stat["unique_script_entities"],654)

    def test_exact_clock_and_missing_gaps(self):
        for a in self.refs.values():
            for group in a["evidence_groups"]:
                phase = group["phase"]
                for k,frame in enumerate(group["views"]):
                    self.assertEqual(frame["t_ms"],phase*60000+700*k)
                    self.assertEqual(frame["frame_id"],f'{a["segment"]}:{2*phase+k:08d}')
                    self.assertLessEqual(frame["t_ms"],a["at_ms"])
            if a["task"]=="gap":
                self.assertEqual(a["at_ms"],30000)
                self.assertEqual(a["paths"],[])
                self.assertEqual(a["evidence_groups"],[])
                self.assertFalse(a["answerable_from_frames"])
            if a["task"]=="closed":
                self.assertTrue(a["paths"][0]["closed_ancestors"])
                self.assertEqual([g["phase"] for g in a["evidence_groups"]],[1])
                self.assertFalse(a["answerable_from_frames"])
            self.assertIsNone(a["observation_answer"])

    def test_labels_and_ambiguous_items(self):
        self.assertEqual(self.refs["r10-q03"]["printed"],"A4")
        self.assertIsNone(self.refs["r10-q04"]["target_label"])
        self.assertEqual(self.refs["r13-q03"]["printed"],"III")
        self.assertEqual(len(self.refs["r13-q03"]["if_mark_unreadable"]),44)
        for cid in ("r01","r13","r19"):
            self.assertGreater(len(self.refs[cid+"-q01"]["paths"]),1)
        a = q.define(0,0,[self.states["r01",i] for i in range(3)])[2][2]
        world = deepcopy(self.states["r01",0])
        other = next(o for k,o in world.items() if o["category"]=="bottle" and k!="focus")
        other["code"] = a["printed"]
        with self.assertRaisesRegex(ValueError,"ambiguous"):
            s.reference(a,[world])

    def test_all_lists_and_routes_with_independent_traversal(self):
        for a in self.refs.values():
            if a["phase"] is None:
                continue
            w = self.states[a["segment"],a["phase"]]
            for p in a["paths"]:
                self.assertEqual(p["path"][0],"room")
                self.assertEqual(p["path"][-1],p["item"])
                for i,child in enumerate(p["path"][1:]):
                    self.assertEqual(w[child]["parent"],p["path"][i])
                    self.assertEqual(w[child]["relation"],p["edges"][i])
            if a["task"] not in ("direct","recursive","absence_check"):
                continue
            children = {key for key,o in w.items() if o["parent"]==a["scope"]}
            current = set(children)
            while current:
                current = {key for key,o in w.items() if o["parent"] in current}
                children.update(current)
            self.assertEqual(children,set(a["scope_population"]))
            if a["task"]=="absence_check":
                self.assertNotIn(a["object"],children)
                self.assertIn(a["object"],w)
                self.assertFalse(a["coverage_attested"])
                self.assertEqual(a["count"],0)
                continue
            expected = ({key for key in children if w[key]["parent"]==a["scope"]}
                        if a["task"]=="direct" else {key for key in children if w[key]["category"]==a["category"]})
            self.assertEqual(expected,{p["item"] for p in a["paths"]})
            self.assertEqual(a["count"],len(expected))
            self.assertEqual(Counter(w[k]["category"] for k in expected),a["counts_by_kind"])
        self.assertEqual(self.refs["r04-q05"]["count"],30)
        self.assertEqual(self.refs["r22-q05"]["count"],1)
        self.assertEqual(self.refs["r22-q06"]["paths"][0]["path"],["room","desk","bin1","inner1","small1","focus"])

    def test_movement_is_between_samples_only(self):
        counts = Counter()
        for a in self.refs.values():
            if a["task"]!="move":
                continue
            self.assertEqual(len(a["transitions"]),2)
            for i,r in enumerate(a["transitions"]):
                counts[r["kind"]] += 1
                self.assertIsNone(r["exact_move_ms"])
                self.assertEqual(r["unobserved_after_ms"],i*60000+700)
                self.assertEqual(r["first_next_ms"],(i+1)*60000)
                if r["kind"]=="container_moved":
                    self.assertEqual(r["source_path"],r["destination_path"])
                    self.assertNotEqual(r["source_xyz"],r["destination_xyz"])
                    self.assertTrue(r["common_moved_ancestors"])
        self.assertEqual(counts,{"different_path":27,"container_moved":9,"same_endpoints":12})

    def test_detection_of_cycles(self):
        objects = deepcopy(self.states["r22",0])
        objects["inner0"]["parent"] = "focus"
        with self.assertRaisesRegex(ValueError,"cycle"):
            s.route(objects,"focus")

    def test_pixels_not_readability_or_absence(self):
        records = images("r22",[self.states["r22",t] for t in range(3)])
        bounded = m.evaluate(self.refs["r22-q10"],self.states,records)
        self.assertEqual(bounded["gate"],"absence_needs_review")
        self.assertFalse(bounded["coverage_attested"])
        self.assertIsNone(bounded["observed_answer"])
        for k in ("r22:00000004","r22:00000005"):
            records[k]["objects"]["n0"]["pixels"] = 0
        self.assertEqual(m.evaluate(self.refs["r22-q10"],self.states,records)["gate"],
                         "scope_has_zero_pixel_objects")
        item = m.evaluate(self.refs["r22-q03"],self.states,records)
        self.assertFalse(item["label_readability_verified"])
        self.assertIsNone(item["observed_answer"])

    def test_last_projection_excludes_closed_and_future(self):
        records = images("r22",[self.states["r22",t] for t in range(3)])
        q = self.refs["r22-q07"]
        before = m.evaluate(q,self.states,records)
        self.assertEqual(before["last_pixel_ms"],700)
        self.assertEqual(before["last_pixel_path"],["room","desk","bin0","inner0","small0","focus"])
        self.assertIsNone(before["last_identified_ms"])
        self.assertEqual(m.evaluate(self.refs["r22-q08"],self.states,records)["phases_without_target"],[1])
        self.assertEqual(m.evaluate(self.refs["r22-q09"],self.states,records)["observed_answer"],"unknown")
        del records["r22:00000005"]
        self.assertEqual(m.evaluate(q,self.states,records),before)
        self.assertEqual(m.evaluate(self.refs["r22-q08"],self.states,records)["gate"],"missing_render")
        records["r22:00000002"]["objects"]["focus"]["pixels"] = 1
        with self.assertRaisesRegex(ValueError,"leak"):
            m.evaluate(self.refs["r22-q09"],self.states,records)

    def test_projection_geometry_and_sampling(self):
        origin,project = labels.basis([(0,-5,0),(0,0,0),36],(100,80))
        part = ["text",1,[0,0,0],(1,1,1),"000000",(90,0,0),"A1"]
        mask = np.zeros((80,100),dtype=np.uint16)
        center = labels.face(part,origin,project,mask)
        self.assertEqual(center["center_xy"],[50,40])
        self.assertEqual(center["nominal_height_px"],20)
        self.assertFalse(center["candidate"])
        mask[39,51] = 1
        self.assertFalse(labels.face(part,origin,project,mask)["center_owner"])
        self.assertTrue(labels.face(part,origin,project,mask)["candidate"])
        mask[40,50] = 1
        self.assertTrue(labels.face(part,origin,project,mask)["center_owner"])
        part[5] = (0,0,0)
        self.assertFalse(labels.face(part,origin,project,mask)["facing"])
        self.assertFalse(labels.face(part,origin,project,mask)["candidate"])
        part[2] = [5,0,0]
        self.assertFalse(labels.face(part,origin,project,mask)["in_bounds"])
        with self.assertRaisesRegex(ValueError,"behind"):
            project([0,-6,0])

    def test_projection_is_not_readability(self):
        records = images("r22",[self.states["r22",t] for t in range(3)])
        codes = {(fid,k):dict(candidate=(obj["pixels"]>0 and k!="inner0"))
                 for fid,r in records.items() for k,obj in r["objects"].items()}
        before = labels.per_question(self.refs["r22-q07"],records,codes,self.states)
        self.assertFalse(before["reading_confirmed"])
        self.assertEqual([p["phase"] for p in before["phase_evidence"]],[0,1])
        t0,t1 = before["phase_evidence"]
        self.assertTrue(t0["target_mark_candidate"])
        self.assertFalse(t0["all_path_marks_have_candidate"])
        self.assertEqual(t0["mark_candidates"]["inner0"],[])
        self.assertFalse(t1["target_mark_candidate"])
        self.assertEqual(t1["mark_candidates"]["bin0"],["r22:00000002","r22:00000003"])
        del records["r22:00000004"]
        self.assertEqual(before,labels.per_question(self.refs["r22-q07"],records,codes,self.states))
        self.assertIsNone(labels.per_question(self.refs["r22-q08"],records,codes,self.states))

    def test_viewer_time_bounds_and_blind_panel(self):
        records = {}
        for n in range(1,25):
            cid = f"r{n:02d}"
            records.update(images(cid,[self.states[cid,t] for t in range(3)]))
        slot = viewer.prepare(records,self.states,list(self.refs.values()))
        self.assertEqual(len(slot),240)
        for row in slot:
            allowed = {frame["id"] for frame in row["images"]}
            self.assertTrue(set(row["marks"])<=allowed)
            self.assertTrue(all(f["t"]<=row["t"] and f["ready"] for f in row["images"]))
            self.assertEqual(len(allowed),{7:4,8:6}.get(row["slot"],2))
            if row["gate"]=="closed_zero_pixels":
                self.assertEqual([f["t"] for f in row["images"]],[60000,60700])
            if row["gate"]=="unobserved_interval":
                self.assertEqual([f["t"] for f in row["images"]],[0,700])
                self.assertFalse(row["marks"])
        with self.assertRaisesRegex(ValueError,"future"):
            future = deepcopy(self.refs["r22-q07"])
            future["evidence_groups"][0]["views"] = q.frames("r22",2)
            m.prior_frames(future,records)

    def test_mask_exclusive_bounds_and_unknown_id(self):
        objects = self.states["r01",0]
        v = objects["focus"]["index"]
        z = np.array([[0,0,v],[0,v,0]],dtype=np.uint16)
        value = m.mask_objects(z,objects)
        self.assertEqual(value["focus"],dict(id="focus",pixels=2,bbox=[1,0,3,2]))
        self.assertEqual(value["room"]["pixels"],0)
        self.assertIsNone(value["room"]["bbox"])
        z[0,0] = 999
        with self.assertRaisesRegex(ValueError,"unknown object"):
            m.mask_objects(z,objects)
        world = self.states["r22",1]
        z[0,0] = world["focus"]["index"]
        z[z!=z[0,0]] = 0
        with self.assertRaisesRegex(ValueError,"closed container"):
            m.mask_objects(z,world)

    def test_review_categories_synthetic_fixture(self):
        evidence,code_map = {},{}
        for qrow,ref in zip(self.orig,self.refs.values(),strict=True):
            cid,key = ref["segment"],ref["query_id"]
            records = images(cid,[self.states[cid,t] for t in range(3)])
            codes = {(fid,k):dict(candidate=(obj["pixels"]>0))
                     for fid,r in records.items() for k,obj in r["objects"].items()}
            p = evidence[key] = m.evaluate(ref,self.states,records)
            c = labels.per_question(ref,records,codes,self.states)
            if c:
                code_map[key] = c
            row = review.review_row(qrow,ref,p,c,self.states)
            self.assertEqual(row["設問"],key)
            self.assertTrue(row["判定保留・要確認"])
        self.assertEqual(len(code_map),135)
        summary = review.summarize(list(self.refs.values()),evidence,code_map)
        self.assertEqual(summary["q07"]["mark_at_last_pixel"],{"unmarked":3,"same_frame":21})
        self.assertEqual(summary["q08"]["transitions"]["container_moved"],
                         {"intervals":9,"target_pixels_both":0,"path_pixels_both":0})
        self.assertEqual(summary["q10"]["whole_scope_ids_with_pixels"],24)
        self.assertEqual(summary["q10"]["visually_verified_scopes"],0)

    def test_parent_projection_cannot_shorten_time_gap(self):
        a = self.refs["r22-q08"]
        records = images("r22",[self.states["r22",t] for t in range(3)])
        data = review.time_brackets(a,m.evaluate(a,self.states,records),self.states)
        span, = data["intervals"]
        hidden, = data["hidden"]
        self.assertEqual(hidden["ancestor_code"],"A1")
        self.assertTrue(hidden["ancestor_closed"])
        self.assertEqual(span["elapsed_ms"],119300)
        self.assertEqual(span["skipped_phases"],[1])
        self.assertTrue(span["script_paths_differ"])
        self.assertFalse(span["script_anchors_differ"])
        self.assertIsNone(data["exact_move_ms"])
        records["r22:00000001"]["objects"]["focus"]["pixels"] = 0
        span, = review.time_brackets(a,m.evaluate(a,self.states,records),self.states)["intervals"]
        self.assertEqual(span["elapsed_ms"],120000)

    def test_later_views_do_not_overwrite_base(self):
        ref = self.refs["r24-q10"]
        original = images("r24",[self.states["r24",t] for t in range(3)])
        shot = deepcopy(original["r24:00000005"])
        shot.update(frame_id="r24:00000024",time=121400,inspected="bin2",view=2)
        for v in original.values():
            if v["phase"]==2:
                v["objects"]["n2"]["pixels"] = 0
        base = m.evaluate(ref,self.states,original)
        self.assertEqual(base["gate"],"scope_has_zero_pixel_objects")
        result = later_views.trace(ref,base,[shot])
        self.assertEqual(result["first_recovery_frame"],"r24:00000024")
        self.assertEqual(result["initially_missing"],["n2"])
        self.assertEqual(result["missing_after_survey"],[])
        self.assertEqual(base,m.evaluate(ref,self.states,original))
        with self.assertRaisesRegex(ValueError,"violates"):
            later_views.trace(ref,base,[dict(shot,time=120700)])
        with self.assertRaisesRegex(ValueError,"violates"):
            later_views.trace(ref,base,[dict(shot,frame_id="r22:00000024")])

    def test_actual_mask_inventory_available(self):
        if not (m.DATA/"plan.json").is_file():
            self.skipTest("no v2 render plan")
        published = m.LEDGER.exists() and (q.HERE/"pixel_summary.json").exists()
        rows,stats = m.measure(published,published)
        self.assertEqual(len(rows),240)
        self.assertTrue(all(not r["recognition_score"] for r in rows))
        self.assertEqual(sum(stats["gates"].values()),240)
        if published:
            self.assertEqual(stats["frames"],144)
            self.assertEqual(stats["gates"]["closed_zero_pixels"],15)
            self.assertEqual(stats["gates"]["unobserved_interval"],9)


if __name__=="__main__":
    unittest.main()
