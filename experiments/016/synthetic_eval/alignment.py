"""Evaluation-only geometric assignment and counterfactual repairs to matched observations."""
from collections import Counter,defaultdict

import numpy as np
from scipy.optimize import linear_sum_assignment

from snapshot import check
import bridge
from evaluate import iou
from history import norm


def assign(events,visible,threshold=.50):
    """Maximize assignment cardinality first, then IoU. No category or track input."""
    candidates = sorted((e for e in events if e.get("bbox")),key=lambda e:e["event_id"])
    labels = sorted(visible)
    if not candidates or not labels:
        return {}
    overlaps = np.array([[iou(e["bbox"],visible[g]["bbox"]) for g in labels] for e in candidates])
    weight = np.where(overlaps>=threshold,min(overlaps.shape)+1+overlaps,0)
    a,b = linear_sum_assignment(weight,maximize=True)
    return {candidates[i]["event_id"]:labels[j] for i,j in zip(a,b) if weight[i,j]>0}


def named(e,g):
    chars = e["features"]
    return norm(g["features"]["name"]) in {norm(chars["name"]),norm(chars.get("text",""))}


def category(identity,g):
    yield "all"
    yield g["kind"]
    if identity.endswith(".piece0"):
        yield "focus"


def sample_state(fid,selected,predictions):
    if fid not in selected:
        return "not_sampled"
    if fid not in predictions:
        return "pending"
    return "ready" if bridge.usable(predictions[fid]) else "failed"


def observations(frames,selected,predictions,events,truth,caption=False):
    """Do not count a failed or unsampled frame as a detector miss."""
    by_frame = defaultdict(list)
    for e in events:
        by_frame[e["frame_id"]].append(e)
    counts,identity,details = Counter(),{},[]
    for f in frames:
        fid = f["frame_id"]
        status = sample_state(fid,selected,predictions)
        counts["frames_"+status] += 1
        counts["items_"+status] += sum(g["kind"]=="item" for g in truth[fid].values())
        if status!="ready":
            continue
        pool = by_frame[fid]
        if caption:
            counts["caption_nonempty"] += int(bool(pool))
            for g in truth[fid].values():
                if g["kind"]=="item":
                    counts["items_visible_in_caption_frames"] += 1
                    text = norm(predictions[fid]["text"])
                    counts["item_name_substring"] += int(norm(g["features"]["name"]) in text)
            continue
        gt = truth[fid]
        matched = assign(pool,gt)
        identity.update(matched)
        reverse = {matched[e["event_id"]]:e for e in pool if e["event_id"] in matched}
        tracks = {e["entity_id"]:matched.get(e["event_id"]) for e in pool}
        check(len(tracks)==len(pool) and len(reverse)==len(matched),"duplicate frame track")
        counts["candidates"] += len(pool)
        counts["unassigned_candidates"] += len(pool)-len(matched)
        counts["empty_frames"] += int(not pool)
        counts["matched_at_30"] += len(assign(pool,gt,.30))
        counts["matched_at_70"] += len(assign(pool,gt,.70))
        for ident,g in gt.items():
            e = reverse.get(ident)
            parent = g.get("parent_id")
            row = dict(frame_id=fid,reference=ident,kind=g["kind"],event_id=None,track=None)
            if e:
                row.update(event_id=e["event_id"],track=e["entity_id"],iou=iou(e["bbox"],g["bbox"]),
                           predicted_name=e["features"]["name"],text=e["features"].get("text"),
                           named=named(e,g),kind_match=e["kind"]==g["kind"])
                if parent:
                    dest = tracks.get(e.get("parent_id"))
                    row.update(parent=parent,mapped_parent=dest,relation=g["relation"],
                               predicted_relation=e.get("relation"),both=parent in reverse,
                               correct_parent=dest==parent,edge=dest==parent and e.get("relation")==g["relation"])
            for label in category(ident,g):
                counts[label+"_visible"] += 1
                counts[label+"_matched"] += int(bool(e))
                counts[label+"_requires_parent"] += int(bool(parent))
                for opt in ("named","kind_match","both","correct_parent","edge"):
                    counts[label+"_"+opt] += int(row.get(opt,False))
            details.append(row)
    return identity,counts,details


def tracking(frames,events,truth,identity,eligible):
    """Within-clip adjacency and session endpoints are different tests."""
    out = Counter()
    lookup = {}
    owners = defaultdict(set)
    fragments = defaultdict(set)
    for e in events:
        ref = identity.get(e["event_id"])
        if not ref:
            continue
        fid = e["frame_id"]
        lookup[(fid,ref)] = e["entity_id"]
        owners[e["entity_id"]].add(ref)
        fragments[(fid.split(":")[0],ref)].add(e["entity_id"])
    out.update(mapped_tracks=len(owners),mixed_tracks=sum(len(v)>1 for v in owners.values()),
               matched_clip_entities=len(fragments),fragmented=sum(len(v)>1 for v in fragments.values()))
    def compare(left,right,mode):
        a,b = left["frame_id"],right["frame_id"]
        for k in set(truth[a])&set(truth[b]):
            if truth[a][k]["kind"]!="item":
                continue
            for scope in ([mode,mode+"_focus"] if k.endswith(".piece0") else [mode]):
                out[scope+"_visible_pairs"] += 1
                if a not in eligible or b not in eligible:
                    continue
                out[scope+"_ready_pairs"] += 1
                x,y = lookup.get((a,k)),lookup.get((b,k))
                if x and y:
                    out[scope+"_matched_pairs"] += 1
                    out[scope+("_kept" if x==y else "_split")] += 1
    for a,b in zip(frames,frames[1:]):
        if a["clip_id"]==b["clip_id"]:
            compare(a,b,"adjacent")
    by_time = {r["t_ms"]:r for r in frames}
    if 0 in by_time and 20000 in by_time:
        compare(by_time[0],by_time[20000],"across_session")
    return out


def repair(events,mapping,truth,mode):
    """All observed frames and rejected/missed candidates stay fixed, including unmatched nodes."""
    check(mode in ("id","name","relation"),"unknown oracle type")
    rename = {}
    for e in events:
        target = mapping.get(e["event_id"])
        # history.index_frames requires a stable kind per track. The ID-only
        # control cannot repair a predicted kind change, so it remains split.
        prefix = "aligned/"+(e["kind"]+"/" if mode=="id" else "")
        rename[(e["frame_id"],e["entity_id"])] = prefix+target if target else e["entity_id"]
    result = []
    available = {(k[0],track) for k,track in rename.items()}
    for e in events:
        fid = e["frame_id"]
        target = mapping.get(e["event_id"])
        item = dict(e,entity_id=rename[(fid,e["entity_id"])])
        if e.get("parent_id"):
            item["parent_id"] = rename[(fid,e["parent_id"])]
        if target and mode in ("name","relation"):
            g = truth[fid][target]
            # The mark and the alternative inventory name are not printed in the drawing.
            item.update(features={"name":g["features"]["name"]},
                        kind=g["kind"] if g["kind"]!="flash" else "item")
            if mode=="relation" and g["kind"]!="flash":
                for field in ("parent_id","relation","status"):
                    item.pop(field,None)
                dest = g.get("parent_id")
                if dest and (fid,"aligned/"+dest) in available:
                    item.update(parent_id="aligned/"+dest,relation=g["relation"])
        result.append(item)
    return result


def scripted(frames,truth,metadata):
    """Full-data positive controls, never part of a model's predictions."""
    events = []
    for f in frames:
        for g in truth[f["frame_id"]].values():
            if g["kind"]=="flash":  # Explicitly absent from scripted_events.jsonl.
                continue
            if metadata:
                events.append(g)
            else:
                events.append({k:v for k,v in dict(g,features=dict(name=g["features"]["name"]),
                            valid_until_ms=f["t_ms"]+1).items() if k!="coverage"})
    return events,{e["event_id"]:e["entity_id"] for e in events}
