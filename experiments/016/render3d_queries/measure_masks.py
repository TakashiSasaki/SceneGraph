"""CPU-only pixel evidence diagnostic. Never reads predictions or changes the script."""
from __future__ import annotations

import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from questions import HERE,RENDER,frames,layout,save,segment,sha
from script_reference import route

ROOT = HERE.parents[2]
DATA = HERE.parent/".local"/"render3d-v2"
LEDGER = DATA/"canonical"/"receipts.jsonl"
NOTICE = dict(source="synthetic_object_index_pass",recognition_score=False,
              label_readability_verified=False,coverage_attested=False)


def lines(p):
    return [json.loads(s) for s in p.read_bytes().splitlines()]


def read(p):
    return json.loads(p.read_bytes())


def compact_digest(o):
    return hashlib.sha256(json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,
                                    separators=(",",":")).encode()).hexdigest()


def required(ok,why):
    if not ok:
        raise ValueError(why)


def frame_meta(s,v,t,i):
    cid = segment(s,v)
    f = frames(cid,t)[i]
    return dict(**f,id=f["frame_id"].replace(":","_"),clip_id=cid,scene=s,variant=v,phase=t,view=i)


def source_tables():
    fixed = read(HERE/"script_summary.json")
    required(sha(RENDER/"layout.py")==fixed["layout"],"layout changed")
    required(all(sha(HERE/key)==h for key,h in fixed["hashes"].items()),"reference changed")
    states = {(r["segment"],r["phase"]):r["objects"] for r in lines(HERE/"inventory.jsonl")}
    answers = lines(HERE/"script_answers.jsonl")
    required(len(states)==72 and len(answers)==240,"reference inventory")
    return states,answers


def mask_objects(mask,objects):
    required(mask.ndim==2 and np.issubdtype(mask.dtype,np.integer),"mask depth or type")
    required(int(mask.min())>=0 and int(mask.max())<=len(objects),"unknown object in mask")
    areas = np.bincount(mask.ravel(),minlength=len(objects)+1)
    mapped = {}
    for key,o in objects.items():
        index = o["index"]
        count = int(areas[index])
        rect = None
        if count:
            found = mask==index
            x = np.flatnonzero(found.any(axis=0))
            y = np.flatnonzero(found.any(axis=1))
            rect = [int(x[0]),int(y[0]),int(x[-1])+1,int(y[-1])+1]
            if any(objects[k]["closed"] for k in route(objects,key)[:-1]):
                raise ValueError("pixels behind closed container")
        mapped[key] = dict(id=key,pixels=count,bbox=rect)
    return mapped


def verify_one(r,meta,world,plan):
    expected = layout.make(meta["scene"],meta["variant"],meta["phase"],meta["view"])
    return verify_files(r,meta,world,plan,DATA,expected)


def verify_files(r,meta,world,plan,directory,expected):
    name = meta["id"]
    required(all(r[k]==v for k,v in meta.items()),"wrong clock, location, or view "+name)
    spec,rgb,mask = [directory/(name+ext) for ext in (".json",".png",".mask.png")]
    required(compact_digest(expected)==plan["inputs"][name]==compact_digest(read(spec)),
             "specification drift "+name)
    required(sha(spec)==r["spec"] and sha(rgb)==r["sha256"] and sha(mask)==r["mask"]
             and r["path"]==rgb.relative_to(ROOT).as_posix(),"file drift "+name)
    with Image.open(rgb) as picture:
        required(picture.mode=="RGB" and list(picture.size)==expected["size"]
                 and hashlib.sha256(picture.tobytes()).hexdigest()==r["rgb"],"RGB metadata "+name)
    with Image.open(mask) as image:
        required(list(image.size)==expected["size"],"mask dimensions "+name)
        extracted = mask_objects(np.asarray(image),world)
    required(len(r["visible"])==len(world) and {a["id"]:a for a in r["visible"]}==extracted,
             "mask table disagrees "+name)
    return dict(frame_id=r["frame_id"],time=r["t_ms"],phase=r["phase"],view=r["view"],
                objects=extracted,mask_sha256=r["mask"],rgb_sha256=r["sha256"])


def data(states,complete):
    plan = read(DATA/"plan.json")
    required(plan["program"]["layout.py"]==sha(RENDER/"layout.py"),"wrong render run")
    expected = {r["id"]:r for r in (frame_meta(s,v,t,i) for s in range(8) for v in range(3)
                                    for t in range(3) for i in range(2))}
    required(len(plan["frames"])==144 and {r["id"]:r for r in plan["frames"]}==expected,
             "unexpected render plan")
    if complete:
        receipts = lines(LEDGER)
        if (LEDGER.parent/"complete.json").exists():
            done = read(LEDGER.parent/"complete.json")
            if isinstance(done.get("receipts"),str) and len(done["receipts"])==64:
                required(done["receipts"]==sha(LEDGER),"completion record mismatch")
        required(len(receipts)==144 and {r["id"] for r in receipts}==set(expected),"bad final ledger")
        final_rows = {r["id"]:r for r in receipts}
    found = {}
    for fid,meta in expected.items():
        path = DATA/(fid+".receipt.json")
        if not path.exists() and not complete:
            continue
        r = read(path)
        if complete:
            required(r==final_rows[fid],"wrong receipt "+fid)
        found[meta["frame_id"]] = verify_one(r,meta,states[meta["clip_id"],meta["phase"]],plan)
    return found


def prior_frames(ref,records):
    wanted = [frame for g in ref["evidence_groups"] for frame in g["views"]]
    if ref["task"]=="gap":
        wanted = ref["last_prior_frames"]
    required(all(f["t_ms"]<=ref["at_ms"] and f["frame_id"].split(":")[0]==ref["segment"] for f in wanted),
             "future or unrelated evidence")
    if any(f["frame_id"] not in records for f in wanted):
        return None
    result = [records[f["frame_id"]] for f in wanted]
    required(all(r["time"]==f["t_ms"] and r["frame_id"]==f["frame_id"] for r,f in zip(result,wanted)),
             "clock mismatch")
    return sorted(result,key=lambda r:r["time"])


def exposure(key,views,objects):
    chain = route(objects,key)
    present = {v["frame_id"]:[k for k in chain if v["objects"][k]["pixels"]>0] for v in views}
    marks = [dict(frame_id=v["frame_id"],t_ms=v["time"],pixels=v["objects"][key]["pixels"],
                  bbox=v["objects"][key]["bbox"]) for v in views]
    pixels = max(m["pixels"] for m in marks)
    missing = [k for k in chain if not any(k in ids for ids in present.values())]
    return dict(item=key,path=chain,views=marks,largest_pixels=pixels,
                missing_path_objects=missing,all_path_objects_have_pixels=not missing,
                common_views=[k for k,v in present.items() if v==chain],
                printed_ids_on_path=[objects[k]["code"] for k in chain if objects[k]["code"]])


def evaluate(ref,states,records):
    qid,clip,task = ref["query_id"],ref["segment"],ref["task"]
    result = dict(**NOTICE,query_id=qid,segment=clip,task=task,at_ms=ref["at_ms"],
                  last_pixel_ms=None,last_identified_ms=None,observed_answer=None)
    views = prior_frames(ref,records)
    if views is None:
        return dict(result,gate="missing_render")
    result["consulted_frames"] = [r["frame_id"] for r in views]
    if task=="gap":
        return dict(result,gate="unobserved_interval",observed_answer="unknown")
    phases = defaultdict(list)
    for r in views:
        phases[r["phase"]].append(r)
    keys = [p["item"] for p in ref["paths"]]
    if task=="absence_check":
        keys = [ref["scope"]]
    details = []
    for t,shots in sorted(phases.items()):
        world = states[clip,t]
        targets = [exposure(k,shots,world) for k in keys]
        item_pixels = [k["item"] for k in targets if k["largest_pixels"]]
        full_paths = [k["item"] for k in targets if k["all_path_objects_have_pixels"]]
        d = dict(phase=t,items=targets,items_with_pixels=item_pixels,paths_with_pixels=full_paths)
        if task in ("direct","recursive","absence_check"):
            # Even a physically empty compartment must itself have pixels.
            region = [ref["scope"],*ref["scope_population"]]
            missing = [k for k in region if not any(v["objects"][k]["pixels"] for v in shots)]
            d["missing_scope_items"] = missing
            d["all_scope_ids_projected"] = not missing
            d["all_scope_ids_in_single_view"] = any(all(v["objects"][k]["pixels"] for k in region)
                                                     for v in shots)
        details.append(d)
    result["phases"] = details
    if task=="last":
        eligible = [r for r in views if r["objects"][ref["object"]]["pixels"]>0]
        if not eligible:
            return dict(result,gate="zero_target_pixels",observed_answer="unknown")
        r = eligible[-1]
        return dict(result,gate="last_projection_only",last_pixel_ms=r["time"],
                    last_pixel_frame=r["frame_id"],last_pixel_path=route(states[clip,r["phase"]],ref["object"]))
    if task=="closed":
        if details[0]["items_with_pixels"]:
            raise ValueError("closed-scope leak "+qid)
        return dict(result,gate="closed_zero_pixels",observed_answer="unknown")
    if task=="absence_check":
        return dict(result,gate=("absence_needs_review" if details[0]["all_scope_ids_projected"]
                                 else "scope_has_zero_pixel_objects"))
    if task=="move":
        missing = [d["phase"] for d in details if not d["items_with_pixels"]]
        return dict(result,gate="missing_target_in_phases" if missing else "transition_review",
                    phases_without_target=missing,exact_move_ms=None)
    if task in ("direct","recursive"):
        d = details[0]
        return dict(result,gate=("list_needs_review" if len(d["items_with_pixels"])==len(keys)
                                 else "list_incomplete_pixels"),
                    expected_count=ref["count"],count_with_pixels=len(d["items_with_pixels"]))
    if not details[0]["items_with_pixels"]:
        return dict(result,gate="zero_target_pixels",observed_answer="unknown")
    if not details[0]["paths_with_pixels"]:
        return dict(result,gate="path_incomplete_pixels")
    if task in ("name","alias"):
        return dict(result,gate="one_or_more_candidates_needs_review")
    return dict(result,gate="identity_needs_review")


def measure(complete=False,check=False):
    states,answers = source_tables()
    records = data(states,complete)
    results = [evaluate(r,states,records) for r in answers]
    required(len(results)==240,"question count")
    summary = dict(**NOTICE,complete=complete,frames=len(records),questions=len(results),
                   gates=Counter(r["gate"] for r in results),
                   by_task={op:Counter(r["gate"] for r in results if r["task"]==op)
                            for op in sorted({r["task"] for r in results})},
                   last_by_phase=Counter(str(r["last_pixel_ms"]) for r in results if r["task"]=="last"),
                   observations=sum(len(v["objects"]) for v in records.values()),
                   pixels_present=sum(o["pixels"]>0 for v in records.values() for o in v["objects"].values()),
                   tiny_visible_1_to_20=sum(0<o["pixels"]<=20 for v in records.values() for o in v["objects"].values()),
                   script_sha256=sha(HERE/"script_summary.json"))
    for op in ("direct","recursive"):
        usable = [r for r in results if r["task"]==op and r["gate"]!="missing_render"]
        summary[op] = dict(ready=len(usable),expected=sum(r["expected_count"] for r in usable),
                           with_pixels=sum(r["count_with_pixels"] for r in usable))
    if complete:
        required(not summary["gates"].get("missing_render"),"incomplete question support")
        summary["receipts_sha256"] = sha(LEDGER)
        save(HERE/"pixel_evidence.jsonl",results,check)
        summary["evidence_sha256"] = sha(HERE/"pixel_evidence.jsonl")
        save(HERE/"pixel_summary.json",summary,check)
    return results,summary


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--publish",action="store_true",help="requires the canonical ledger and 144 individual receipts")
    modes.add_argument("--check",action="store_true",help="compare the published measurement without writing")
    args = parser.parse_args()
    print(json.dumps(measure(args.publish or args.check,args.check)[1],sort_keys=True))
