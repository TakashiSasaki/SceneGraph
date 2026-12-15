"""Exploratory view coverage after the frozen q10 deadline, never retroactive evidence."""
from __future__ import annotations

import argparse
from collections import defaultdict

from questions import HERE,layout,segment,sha,save
import measure_masks as mm
from measure_masks import required


RUNS = {5:("overhead-v1",18,6),7:("second-pass-v1",36,3)}


def extra_records(states,scene):
    run,expected_rows,n = RUNS[scene]
    folder = mm.DATA.parent/run
    plan_path,ledger = folder/"plan.json",folder/"receipts.jsonl"
    complete = mm.read(folder/"complete.json")
    plan = mm.read(plan_path)
    required(plan["parent"]==mm.compact_digest(mm.read(mm.DATA/"plan.json")),"wrong parent")
    required(complete==dict(receipts=sha(ledger),plan=sha(plan_path),total=expected_rows),
             "extra ledger changed")
    meta = {row["id"]:row for row in plan["frames"]}
    receipts = mm.lines(ledger)
    required(len(receipts)==len(meta)==expected_rows and {r["id"] for r in receipts}==set(meta),
             "unexpected number of later views")
    groups = defaultdict(list)
    for r in receipts:
        m = meta[r["id"]]
        if (m["scene"],m["phase"])!=(scene,2):
            continue
        clip,view = segment(scene,m["variant"]),m["view"]
        idx = (6 if scene==5 else 24)+view-2
        required(m["clip_id"]==clip and m["frame_id"]==f"{clip}:{idx:08d}"
                 and m["id"]==m["frame_id"].replace(":","_")
                 and m["t_ms"]==120000+view*700 and 2<=view<2+n,"unexpected extra camera ID or time")
        path = folder/m["id"]
        required(mm.read(path.with_suffix(".receipt.json"))==r,"different individual receipt")
        original = layout.make(scene,m["variant"],2,0)
        actual = mm.read(path.with_suffix(".json"))
        # T2 is held fixed for this separate follow-up. Reject any change of inventory or geometry.
        expected = dict(original,camera=actual["camera"],view=view,size=[832,832])
        record = mm.verify_files(r,m,states[clip,2],plan,folder,expected)
        groups[clip].append(dict(record,inspected=m["inspected"]))
    required(set(groups)=={segment(scene,v) for v in range(3)},"missing clip")
    for records in groups.values():
        required(len(records)==n and {r["inspected"] for r in records}=={f"bin{i}" for i in range(n)},
                 "missing bin")
        records.sort(key=lambda r:r["time"])
    return groups,sha(ledger)


def trace(ref,pixels,later):
    required(ref["task"]=="absence_check" and ref["phase"]==2 and ref["at_ms"]==120700
             and pixels["query_id"]==ref["query_id"] and ref["at_ms"]==pixels["at_ms"],
             "not a matching T2 q10")
    scope = [ref["scope"],*ref["scope_population"]]
    initial = pixels["phases"][0]["missing_scope_items"]
    missing = set(initial)
    records = []
    previous,first = ref["at_ms"],None
    for shot in later:
        fid = shot["frame_id"]
        required(fid.startswith(ref["segment"]+":") and fid not in pixels["consulted_frames"]
                 and shot["time"]>previous and shot["phase"]==2,"future comparison violates order or clip")
        previous = shot["time"]
        projected = {k:shot["objects"][k]["pixels"] for k in scope if shot["objects"][k]["pixels"]}
        added = sorted(missing.intersection(projected))
        missing.difference_update(added)
        records.append(dict(frame_id=fid,t_ms=shot["time"],inspected=shot["inspected"],
                            in_scope_pixels=projected,newly_projected=added,still_missing=sorted(missing)))
        if not missing and first is None and initial:
            first = fid
    return dict(base_query_id=ref["query_id"],base_deadline_ms=ref["at_ms"],
                base_frames=pixels["consulted_frames"],base_scope=ref["scope"],scope_ids=scope,
                initially_missing=initial,later_frames=records,missing_after_survey=sorted(missing),
                first_recovery_frame=first,followup_deadline_ms=previous)


def evaluate(check=False):
    states,refs = mm.source_tables()
    base = mm.read(HERE/"pixel_summary.json")
    required(base["complete"] and base["receipts_sha256"]==sha(mm.LEDGER)
             and base["evidence_sha256"]==sha(HERE/"pixel_evidence.jsonl"),"unmatched original records")
    pixels = {r["query_id"]:r for r in mm.lines(HERE/"pixel_evidence.jsonl")}
    hashes,records = {},{}
    for scene,(run,_,_) in RUNS.items():
        groups,hashes[run] = extra_records(states,scene)
        records.update(groups)
    result = [trace(r,pixels[r["query_id"]],records[r["segment"]]) for r in refs
              if r["slot"]==10 and r["segment"] in records]
    required(len(result)==6,"wrong set of q10 follow-ups")
    save(HERE/"later_scope.json",dict(source="separate_later_views",base_results_unchanged=True,
        base_evidence_sha256=base["evidence_sha256"],later_receipts_sha256=hashes,
        recognition_score=False,physical_absence_confirmed=False,
        scopes_missing_before=sum(bool(r["initially_missing"]) for r in result),
        scopes_missing_after=sum(bool(r["missing_after_survey"]) for r in result),queries=result),check)
    print([(r["base_query_id"],r["initially_missing"],r["first_recovery_frame"],
            r["missing_after_survey"]) for r in result])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    evaluate(parser.parse_args().check)
