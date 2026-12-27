"""Confirm the official DINO baseline and separation of misses from failed exposures."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import diagram_trials as d


class Trials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fs,cls.sm,cls.objects,cls.truth,cls.qs,cls.answers,cls.data=d.fixed_reference()
        cls.matches=d.read_rows(d.base.DEST,"matches")
        cls.units=list(d.interval_records(cls.fs,cls.objects,cls.data,cls.matches))

    def test_reconstruct(self):
        frames=list(d.status_rows(self.data,[],[]))
        scores=list(d.summarize(self.data,self.units,frames))
        with (d.base.DEST/"methods.tsv").open(encoding="utf8")as f:
            rows=list(csv.DictReader(f,delimiter="\t"))
        with (d.base.DEST/"scenes.tsv").open(encoding="utf8")as f:
            rows.extend(csv.DictReader(f,delimiter="\t"))
        self.assertEqual(len(rows),36)
        registered=d.unique(rows,"condition","scene")
        for score in scores:
            row=registered.pop((score["condition"],score["scene"]))
            self.assertEqual({k:str(score[k])for k in row},row)
            self.assertEqual(score["position"]+score["miss"]+score["unavailable"],score["visible"])

        self.assertFalse(registered)

    def test_no_output_is_not_a_miss(self):
        unit=next(u for u in self.objects if len(u["boxes"])==12)
        frames=list(unit["boxes"])
        data={"R1-G":{f:dict(outcome="invalid")for f in frames}}
        missing,=d.interval_records(self.fs,[unit],data,[])
        self.assertEqual([missing["status"],missing["failed_frames"],missing["found"]],["unavailable",12,0])
        data["R1-G"][frames[0]]["outcome"]="ok"
        with self.assertRaises(ValueError):
            list(d.interval_records(self.fs,[unit],data,[]))
        empty=dict(condition="R1-G",frame_id=frames[0],reference=missing["object"],event_id=None)
        miss,=d.interval_records(self.fs,[unit],data,[empty])
        self.assertEqual([miss["status"],miss["failed_frames"],miss["found"]],["miss",11,0])

    def test_both_ready(self):
        part=list(d.overlap_pairs(self.data,self.units,self.matches,self.objects))
        self.assertEqual(len(part),18)
        for row in part:
            self.assertEqual((row["intervals"],row["exposures"]),(388,4656))
            self.assertEqual(sum(row[k]for k in ("both","left","right","neither")),388)

    def test_common_pictures_only(self):
        data={k:dict(self.data[k])for k in ("R2-D","R2-low")}
        row=next(u for u in self.objects if len(u["boxes"])==12)
        failed=set(row["boxes"])
        for fid in failed:
            data["R2-low"][fid]=dict(outcome="invalid")
        details=[r for r in self.matches if r["condition"]in data and
                 (r["condition"]!="R2-low"or r["frame_id"]not in failed)]
        units=list(d.interval_records(self.fs,self.objects,data,details))
        rows=list(d.overlap_pairs(data,units,details,self.objects))
        left,right=[v for v in rows if v["metric"]=="position"]
        self.assertEqual(left["intervals"],388)
        self.assertLess(right["intervals"],388)
        self.assertEqual(right["exposures"],right["intervals"]*12)

    def test_all_graph_pairs_and_query_coverage(self):
        methods={k:True for k in list(d.base.METHODS)+d.selected("verifyG")}
        self.assertEqual(len(d.all_graph_pairs(methods)),91)
        rows=list(d.overlap_pairs(self.data,self.units,self.matches,self.objects,complete_grid=True))
        self.assertEqual(len(rows),36)
        matched=[r for r in rows if r["first"]=="R2-D" and r["second"]=="R2-low"and r["metric"]=="position"]
        self.assertEqual(len(matched),2)
        self.assertTrue(all((p["both"],p["left"],p["right"],p["neither"])==(29,0,84,275)for p in matched))
        answers=d.read_rows(d.base.DEST,"queries")
        questions=list(d.search_rows(self.data,answers,self.qs))
        pairs=list(d.search_pairs(questions))
        self.assertEqual(len(pairs),66)
        self.assertTrue(all(r["joint"]==r["questions"]for r in pairs))
        head=[r for r in questions if r["method"]=="R2-D/features"][0]
        head.update(gate="failed",strict="-")
        changed=list(d.search_pairs(questions))
        self.assertEqual(sum(r["joint"]==79 for r in changed),3)
        self.assertEqual(sum(r["joint"]==7 for r in changed),3)
        self.assertTrue(all(r["questions"]==r["joint"]+r["only_first_ready"]+r["only_second_ready"]+
                            r["neither_ready"]for r in changed))

    def test_caption_occurrences_and_blank_outputs(self):
        first=self.fs[0]["frame_id"]
        ref=self.truth[first]
        names=[v["features"]["name"]for v in ref.values()if v["kind"]=="item"]
        # Only one frame has a usable caption. All other observations are unavailable.
        k="R0-Q"
        rows={fid:dict(outcome="truncated",text="")for fid in self.truth}
        rows[first]=dict(outcome="ok",text=" / ".join(names))
        diag={"diagnostics":{k:{"observation":dict(items_visible_in_caption_frames=len(names),
                                                   item_name_substring=len(names))}}}
        import sys
        with patch.object(sys,"path",[str(d.base.EX),*sys.path]):
            data=list(d.caption_mentions({k:rows},self.truth,diag))
        self.assertEqual(len(data),4656)
        self.assertEqual(sum(r["mention"]=="-"for r in data),4656-len(names))
        counts=list(d.caption_summary(data))
        self.assertEqual(len(counts),9)
        self.assertEqual(counts[0]["mentions"],len(names))
        self.assertEqual(counts[0]["frames_with_name"],1)
        self.assertEqual(counts[0]["distinct_names"],len(set(names)))

    def test_viewer_rejects_foreign_frame_and_missing_candidates(self):
        import diagram_trial_view as view
        f=self.fs[0]["frame_id"]
        k="R2-D"
        info=self.data[k][f]
        clock=next(r for r in d.status_rows(self.data,[],[])if r["frame"]==f and r["condition"]==k)
        linked=[v for v in self.matches if v["frame_id"]==f and v["condition"]==k]
        result=view.frame_result(f,info,clock,linked)
        self.assertEqual(len(result["n"]),len(info["nodes"]))
        with self.assertRaises(ValueError):
            view.localized("other.n1",f)
        with self.assertRaises(ValueError):
            view.frame_result(f,dict(info,nodes=[]),clock,linked)
        with self.assertRaises(ValueError):
            view.frame_result(f,info,dict(clock,image="wrong"),linked)

    def test_separate_repeat(self):
        import repeat_diagram_trials as rep
        source,target=rep.locations("demo1")
        self.assertNotEqual(source,d.SOURCE)
        self.assertNotEqual(target,d.DEST)
        self.assertEqual(rep.schedule("demo1",["D"],[]).run,"repeat-synthetic-demo1")
        done=[dict(stage="D",event="end")]
        self.assertEqual(rep.schedule("demo1",d.ORDERS,done).dataset,"synthetic")
        for stages in (["D","Q"],["verifyG"],["Q","Q"],["G","Q"]):
            with self.assertRaises(ValueError):
                rep.schedule("demo1",stages,done)
        for k in ("../mytest","absolute/",""):
            with self.assertRaises(ValueError):
                rep.locations(k)
        records=[dict(r,run_id=source.name)for v in self.data.values()for r in v.values()]
        reconstructed=rep.predictions(records,source.name,"D",list(self.sm.values()))
        self.assertEqual(set(reconstructed),set(d.base.METHODS))
        for changed in (records[:-1],records+[records[0]],records[1:]+[dict(records[0],sha256="x")]):
            with self.assertRaises(ValueError):
                rep.predictions(changed,source.name,"D",list(self.sm.values()))

    def test_parent_causes(self):
        import diagram_edges as e
        check=e.target_status
        cases=[(False,None,None,{},"unavailable"),(True,None,None,{},"item_missing"),
               (True,"a",None,{},"parent_missing"),(True,"a","b",{},"no_link"),
               (True,"a","b",{"b":{("inside","a")}},"reversed"),
               (True,"a","b",{"a":{("inside","b")}},"wrong_relation"),
               (True,"a","b",{"a":{("on","b"),("inside","c")}},"conflict"),
               (True,"a","b",{"a":{("on","b")}},"correct")]
        self.assertEqual({v[-1]for v in cases},set(e.MISSING))
        for valid,obj,parent,rels,expected in cases:
            self.assertEqual(check(valid,obj,parent,"on",rels),expected)
        gold={"one":{"parent_id":"p","relation":"on"},"p":{"parent_id":None}}
        self.assertEqual(e.edge_status("p","one","inside",gold),"reversed")
        self.assertEqual(e.edge_status("one","p","inside",gold),"wrong_relation")
        self.assertEqual(e.edge_status("one","p","on",gold),"correct")

    def test_edge_accounting(self):
        import diagram_edges as e
        condition="R2-geo"
        parts=e.audit(condition,self.fs,self.truth,self.data[condition],self.matches,{"on","inside","part_of","located_in"})
        a,b=next(e.summary(condition,*parts))
        self.assertEqual((a["edges"],a["wrong_relation"],a["correct"]),(330,10,0))
        self.assertEqual((b["expected"],b["both"],b["parent_missing"]),(4656,0,111))
        self.assertEqual(sum(a[key]for key in e.RAW),330)
        self.assertEqual(sum(b[key]for key in e.MISSING),4656)

    def test_inputs_before_selection(self):
        import diagram_candidates as proposals
        self.assertEqual([proposals.size(n)for n in (None,0,1,5,13,25,41)],list(proposals.BINS))
        self.assertFalse(proposals.pair_possible({"x"},{"x"}))
        self.assertFalse(proposals.pair_possible(set(),{"y","z"}))
        self.assertTrue(proposals.pair_possible({"x","y"},{"x"}))
        prior=dict(self.data)
        for k in ("Q","G"):
            data,_,_=d.check_inputs(d.DEST/k,k,prior,list(self.sm.values()))
            prior.update(data)
        for k in "QG":
            sums=[]
            for method in d.METHODS["verify"+k]:
                x=list(proposals.coverage(method,self.fs,prior,self.truth))
                self.assertEqual(len(x),288)
                self.assertEqual(sum(y["objects"]for y in x),4656)
                sums.append((sum(y["status"]=="reply"for y in x),sum(y["overlap"]for y in x),
                             sum(y["pair"]for y in x)))
            self.assertEqual(sums,[(244,113,0),(224,335,217)if k=="Q"else (261,864,145),
                                   (191,677,337),(203,708,369)])

    def test_offer_loss_partition(self):
        import diagram_candidates as c
        fid="s01_t0:00000000"
        geometry=[0,0,1,1]
        candidates=[dict(id="n1",bbox=geometry)]
        truth={"a":dict(kind="item",bbox=geometry,parent_id="b"),"b":dict(kind="place",bbox=geometry)}
        matched=dict(event_id=fid+".n1")
        cases=[(None,"upstream_failed",[],None,"upstream_failed"),([],"ok",[],dict(x=1),"empty"),
               ([dict(id="n2",bbox=[0,0,.2,.2])],"ok",[],dict(x=1),"no_overlap"),
               (candidates,"invalid",[],None,"generation_failed"),(candidates,"ok",[],dict(x=1),"dropped"),
               (candidates,"ok",candidates,dict(x=1),"unassigned"),
               (candidates,"ok",candidates,dict(matched,named=False),"wrong_name"),
               (candidates,"ok",candidates,dict(matched,named=True),"named")]
        self.assertEqual([r[-1]for r in cases],list(c.REASONS))
        for pool,outcome,nodes,record,why in cases:
            q,=c.eligibility("R3-Q",fid,{},truth,dict(outcome=outcome,nodes=nodes),pool,pool is None,
                             {"a":record} if record else {})
            self.assertEqual(q["reason"],why)
            self.assertNotEqual(q["both_possible"],1)

    def test_fixed_inputs_compare_every_field_except_model(self):
        import diagram_agreement as a
        left=dict(model="Q",prompt="one",trace=[dict(kept=True,new_id="n1")])
        right=dict(left,model="G")
        self.assertEqual(a.common_request(left,right),{"n1"})
        for changed in (None,left,dict(right,prompt="two"),dict(right,trace=[])):
            with self.assertRaises(ValueError):
                a.common_request(left,changed)
        self.assertEqual(len(a.common_request(None,None)),0)

    def test_compare_choices_by_id_and_edge_direction(self):
        import diagram_agreement as a
        x=dict(id="x",bbox=[0,0,1,1],label="tray",kind="container")
        y=dict(x,id="y")
        u=dict(nodes=[x,y,dict(x,id="z")],edges=[dict(subject_id="x",predicate="on",object_id="y")])
        v=dict(nodes=[y,dict(x,label="book",kind="item")],
               edges=[dict(subject_id="y",predicate="on",object_id="x")])
        diff=a.decisions(u,v,set("xyzw"))
        self.assertEqual([diff[h]for h in a.FIELDS],[4,2,1,0,1,1,1,1,1,0])
        v["nodes"][1]["bbox"]=[.1,.1,.9,.9]
        with self.assertRaises(ValueError):
            a.decisions(u,v,set("xyzw"))

    def test_shared_frames_do_not_mix_detections(self):
        import diagram_candidates as c
        absent=dict(frame="a",both="-",matched="-",reason="generation_failed",edge="-")
        match=dict(frame="a",both=1,matched="n1",reason="named",edge=1)
        first=dict(match,frame="b",reason="wrong_name",edge=0)
        second=dict(first,reason="named")
        def score(rows):
            return {x["metric"]:x for x in c.window_comparison(rows)}
        data=score([(match,absent),(first,second)])
        self.assertEqual((data["position"]["exclusive_a"],data["named"]["exclusive_a"]),(0,1))
        self.assertEqual((data["named"]["joint_a"],data["named"]["joint_b"]),(0,1))
        self.assertEqual((data["edge"]["hits_a"],data["edge"]["shared_hits_a"]),("a","-"))
        self.assertEqual(score([(match,absent)])["named"]["joint_b"],"-")

    def test_generation_and_context_caps(self):
        check=d.time.finish_limit
        self.assertEqual(check("length","truncated",4096,4096,123,8192),"output")
        self.assertEqual(check("length","truncated",4096,4096,4096,8192),"both")
        self.assertEqual(check("length","truncated",3804,4096,4388,8192),"context")
        self.assertEqual(check("stop","ok",3000,4096,4388,8192),"stop")
        for args in (("length","truncated",3804,4096,4388,None),
                     ("length","truncated",3804,4096,4300,8192),
                     ("length","truncated",3805,4096,4388,8192),
                     ("stop","truncated",3804,4096,4388,8192),
                     ("length","ok",3804,4096,4388,8192),
                     ("unknown","invalid",2,4096,18,8192)):
            with self.assertRaises(ValueError):
                check(*args)

    def test_no_hidden_targets(self):
        self.assertEqual(sum(x["group"]=="hidden"for x in self.units),4*194)
        self.assertTrue(all(x["found"]=="-"and x["named"]=="-"and x["edge"]=="-"and x["status"]=="hidden"
                            for x in self.units if x["group"]=="hidden"))

    def test_partial_file_tail(self):
        with tempfile.TemporaryDirectory()as tmp:
            p=Path(tmp)/"local.jsonl"
            p.write_bytes(b'{"k":3}\n{"k":')
            self.assertEqual(list(d.complete(p)),[{"k":3}])
            p.write_bytes(b'{"k":3}\n{"k":\n')
            with self.assertRaises(ValueError):
                list(d.complete(p))

    def test_wrong_stage(self):
        with tempfile.TemporaryDirectory()as tmp:
            p=Path(tmp)/"synthetic-pilot-v1"
            p.mkdir()
            reg=dict(run_id=p.name,config=dict(dataset="synthetic",selection="pilot",sources=[{}]*8))
            (p/"manifest.json").write_text(json.dumps(reg),encoding="ascii")
            (p/"checks.jsonl").write_text('{"stage":"Q","event":"start"}\n',encoding="ascii")
            with patch.object(d,"PREVIOUS",p),self.assertRaisesRegex(ValueError,"incomplete"):
                d.freeze(p,"Q")

    def test_stage_order(self):
        self.assertEqual(set(d.selected("Q")),{"R0-Q","R1-Q"})
        self.assertEqual(len(d.selected("verifyG")),12)
        self.assertNotIn("R4-G",d.selected("verifyQ"))
        self.assertTrue(all(set(d.graphs.parents(c))<=set(d.selected(k))|set(d.base.METHODS)
                            for k in d.ORDERS for c in d.METHODS[k]))


if __name__=="__main__":
    unittest.main()
