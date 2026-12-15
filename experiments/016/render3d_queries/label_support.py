"""Geometric screening of *printed locations*, never a reading of their content."""
from __future__ import annotations

import argparse
from collections import Counter
import math
import numpy as np
from PIL import Image

import measure_masks as mm
from questions import HERE,save,sha
from script_reference import route

SENSOR_WIDTH_MM = 36.


def basis(camera,size):
    position,target,lens = camera
    origin = np.asarray(position,dtype=float)
    forward = np.asarray(target,dtype=float)-origin
    forward /= np.linalg.norm(forward)
    right = np.cross(forward,[0.,0.,1.])
    if np.linalg.norm(right)<1e-10:
        raise ValueError("vertical camera unsupported")
    right /= np.linalg.norm(right)
    up = np.cross(right,forward)
    focal = size[0]*lens/SENSOR_WIDTH_MM

    def project(point):
        ray = np.asarray(point,dtype=float)-origin
        distance = float(np.dot(ray,forward))
        if distance<=0:
            raise ValueError("point behind camera")
        return np.array([size[0]/2+focal*np.dot(right,ray)/distance,
                         size[1]/2-focal*np.dot(up,ray)/distance])
    return origin,project


def face(part,origin,project,mask):
    kind,index,xyz,dims,_,rotation,code = part
    if kind!="text" or tuple(rotation) not in ((0,0,0),(90,0,0)):
        raise ValueError("unexpected text object")
    top = rotation[0]==0
    normal = np.array([0.,0.,1.] if top else [0.,-1.,0.])
    vertical = np.array([0.,1.,0.] if top else [0.,0.,1.])
    p = np.asarray(xyz,dtype=float)
    facing = bool(np.dot(origin-p,normal)>0)
    x,y = project(p)
    width,height = mask.shape[1],mask.shape[0]
    within = bool(0<=x<width and 0<=y<height)
    # Use the rounded-down pixel and a one-pixel margin for sampling a projected point.
    at_center,near = False,False
    if within:
        i,j = math.floor(x),math.floor(y)
        near = bool(np.any(mask[max(0,j-1):j+2,max(0,i-1):i+2]==index))
        at_center = bool(mask[j,i]==index)
    delta = vertical*dims[0]*.5
    nominal = float(np.linalg.norm(project(p+delta)-project(p-delta)))
    return dict(code=code,side="top" if top else "front",center_xy=[round(float(x),3),round(float(y),3)],
                facing=facing,in_bounds=within,nominal_height_px=round(nominal,3),
                center_owner=at_center,near_owner=near,candidate=facing and within and near)


def placements(records):
    labels = {}
    for fid in sorted(records):
        frame = records[fid]
        prefix = fid.replace(":","_")
        spec = mm.read(mm.DATA/(prefix+".json"))
        all_objects = {o["index"]:o for o in spec["inventory"]}
        origin,project = basis(spec["camera"],spec["size"])
        with Image.open(mm.DATA/(prefix+".mask.png")) as image:
            mask = np.asarray(image)
        for part in spec["parts"]:
            if part[0]!="text":
                continue
            node = all_objects[part[1]]
            key = node["id"]
            if part[6]!=node["code"]:
                raise ValueError("unmatched marking")
            ident = fid,key
            item = labels.setdefault(ident,dict(frame_id=fid,item=key,time_ms=frame["time"],
                category=node["category"],owner_pixels=frame["objects"][key]["pixels"],faces=[]))
            item["faces"].append(face(part,origin,project,mask))
    for item in labels.values():
        faces = item["faces"]
        item.update(candidate=any(p["candidate"] for p in faces),
                    strict=any(p["facing"] and p["center_owner"] for p in faces),
                    best_nominal_height_px=max((p["nominal_height_px"] for p in faces if p["candidate"]),default=None))
        if item["candidate"] and not item["owner_pixels"]:
            raise ValueError("mask inconsistency")
    return labels


def per_question(ref,records,labels,states):
    views = mm.prior_frames(ref,records)
    task = ref["task"]
    if not views or task in ("name","alias","direct","recursive","gap"):
        return None
    outcome = dict(query_id=ref["query_id"],task=task,phase_evidence=[],
                   reading_confirmed=False,physical_absence_confirmed=False)
    for phase in sorted({v["phase"] for v in views}):
        available = [v for v in views if v["phase"]==phase]
        world = states[ref["segment"],phase]
        target = ref["object"]
        path = route(world,target)
        # Absence probes need an audit of the bounded scope in addition to the actual target.
        if task=="absence_check":
            path = list(dict.fromkeys(path+route(world,ref["scope"])))
        required = [k for k in path if world[k]["code"]]
        idx = {key:[v["frame_id"] for v in available if labels[v["frame_id"],key]["candidate"]]
               for key in required}
        outcome["phase_evidence"].append(dict(phase=phase,mark_candidates=idx,
            target_has_printed_code=bool(world[target]["code"]),
            target_mark_candidate=bool(idx[target]) if target in idx else None,
            target_has_pixels=any(v["objects"][target]["pixels"]>0 for v in available),
            all_path_marks_have_candidate=all(idx.values()) if idx else None))
    return outcome


def analyze(complete,check=False):
    states,refs = mm.source_tables()
    records = mm.data(states,complete)
    labels = placements(records)
    rows = [r for a in refs if (r:=per_question(a,records,labels,states)) is not None]
    counts = Counter()
    for r in labels.values():
        counts.update({"records":1,"owner_with_pixels":int(r["owner_pixels"]>0),
                       "center_owner":int(r["strict"]),"center_or_neighbor_owner":int(r["candidate"]),
                       "candidate_below_8px":int(r["candidate"] and r["best_nominal_height_px"]<8)})
    phases = {}
    for task in ("mark","location","last","move","closed","absence_check"):
        group = [r for r in rows if r["task"]==task]
        phases[task] = dict(questions=len(group),
           target_no_code=sum(not any(p["target_has_printed_code"] for p in r["phase_evidence"]) for r in group),
           target_mark_any_phase=sum(any(p["target_mark_candidate"] for p in r["phase_evidence"]) for r in group),
           all_path_marks_all_phases=sum(all(p["all_path_marks_have_candidate"] is True
                                            for p in r["phase_evidence"]) for r in group))
    summary = dict(complete=complete,frames=len(records),counts=counts,conditions=phases,
                   recognition_score=False,reading_confirmed=False,sensor_width_assumption_mm=SENSOR_WIDTH_MM)
    if complete:
        save(HERE/"label_evidence.jsonl",rows,check)
        save(HERE/".local"/"label_centers.jsonl",list(labels.values()),check)
        summary["hashes"] = {p:sha(HERE/p) for p in ("label_evidence.jsonl",".local/label_centers.jsonl")}
        summary["receipts_sha256"] = sha(mm.LEDGER)
        save(HERE/"label_summary.json",summary,check)
    return summary


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--publish",action="store_true")
    modes.add_argument("--check",action="store_true")
    args = parser.parse_args()
    if not args.check:
        (HERE/".local").mkdir(exist_ok=True)
    print(analyze(args.publish or args.check,args.check))
