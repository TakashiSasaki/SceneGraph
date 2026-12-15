"""Score whether the true unordered child/parent pair would reach a later relation checker."""
from collections import Counter,defaultdict
from pathlib import Path
import sys

from proposals import candidates,loss_detail,METHODS

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"synthetic_eval"))
from snapshot import RUNS,CONDITIONS,DATA,check,catalog,snapshot,blob,digest,lines
from alignment import assign


def annotations(frames):
    """The question text and answer files are not needed for this diagnostic."""
    truth = {f["frame_id"]:{} for f in frames}
    for event in lines(DATA/"scripted_events.jsonl"):
        world = truth[event["frame_id"]]
        key = event["entity_id"]
        check(key not in world,"duplicate reference")
        world[key] = {k:event[k] for k in ("kind","bbox","parent_id","relation")}
    # The one-frame tag is visible but is not part of the inventory hierarchy.
    for unit in lines(DATA/"evaluation/detection.jsonl"):
        if unit["unit_id"].endswith(".flash"):
            for fid,bbox in unit["boxes"].items():
                truth[fid]["tag"] = dict(kind="flash",bbox=bbox,parent_id=None,relation=None)
    check(sum("tag" in w for w in truth.values())==24,"missing transient tags")
    return truth


def depth(world,ident):
    visited = set()
    while world[ident]["parent_id"]:
        check(ident not in visited,"cycle in reference")
        visited.add(ident)
        ident = world[ident]["parent_id"]
    return len(visited)


def strata(n):
    return "dense" if n>20 else "small" if n else "no_item"


def normalized_preds(row):
    # Do not send the predicted labels, kinds, scores or relation list to the selector.
    seen = set()
    events = []
    for n in row["nodes"]:
        key = row["frame_id"]+"."+str(n["id"])
        check(key not in seen,"duplicate predicted ID")
        seen.add(key)
        events.append(dict(event_id=key,bbox=n["bbox"]))
    return events


def controls(world):
    # No annotation IDs or types in the geometry input. Order is solely a function of coordinates.
    keys = sorted(world,key=lambda k:tuple(world[k]["bbox"]))
    events = [dict(event_id="control-"+str(i),bbox=world[k]["bbox"]) for i,k in enumerate(keys)]
    return events,{e["event_id"]:k for e,k in zip(events,keys,strict=True)}


def proposal_frame(frame,world,row=None):
    """row=None is the explicit intervention replacing all boxes. Real empty predictions stay empty."""
    if row is None:
        events,assignment = controls(world)
    else:
        check(row["outcome"]=="ok" and row["frame_id"]==frame["frame_id"],"unusable prediction")
        events,assignment = normalized_preds(row),None
    rects = [e["bbox"] for e in events]
    pools,arcs,work,trace = candidates(rects,frame["size"])
    if assignment is None:
        assignment = assign(events,world,.50)
    mapped = {assignment[e["event_id"]]:i for i,e in enumerate(events) if e["event_id"] in assignment}
    check(len(mapped)==len(assignment),"ambiguous alignment")
    counts = {m:len(pool) for m,pool in pools.items()}
    counts["all"] = work["all_pairs"]
    items = defaultdict(list)
    for k,e in world.items():
        if e["kind"]=="item":
            items[e["parent_id"]].append(k)
    item_count = sum(map(len,items.values()))
    band = strata(item_count)
    edges = []
    for child,g in sorted(world.items()):
        parent = g["parent_id"]
        if not parent:
            continue
        a,b = mapped.get(child),mapped.get(parent)
        status = ("both_missing" if a is None and b is None else "child_missing" if a is None
                  else "parent_missing" if b is None else "available")
        edge = dict(child=child,parent=parent,child_index=a,parent_index=b,stage=status,
                    kind=g["kind"],relation=g["relation"],depth=depth(world,child),retained=[])
        if g["kind"]=="item":
            edge.update(siblings=len(items[parent]),zone=strata(len(items[parent])))
        if status=="available":
            pair = min(a,b),max(a,b)
            edge.update(loss_detail(a,b,rects,frame["size"],arcs))
            edge["retained"] = ["all"]+[m for m,pool in pools.items() if pair in pool]
            if "parent3" in edge["retained"]:
                edge["priority_stage"] = ("parent_forward" if "parent3" in edge["forward"] else
                                          "parent_reverse")
            elif "lr" in edge["retained"]:
                edge["priority_stage"] = "adjacent"
            elif "near3" in edge["retained"]:
                edge["priority_stage"] = "near"
            else:
                edge["priority_stage"] = "pruned"
        edges.append(edge)
    # This is a post-hoc projection of proposals, never a selection input.
    zone_rows = []
    for parent,children in sorted(items.items()):
        local = {mapped[k] for k in [parent,*children] if k in mapped}
        sub = [e for e in edges if e["parent"]==parent and e["kind"]=="item"]
        zone_rows.append(dict(parent=parent,items=len(children),group=strata(len(children)),
             depth=depth(world,parent)+1,assigned_nodes=len(local),all_pairs=len(local)*(len(local)-1)//2,
             selected_pairs=sum(a in local and b in local for a,b in pools["priority"]),
             available=sum(e["stage"]=="available" for e in sub),
             retained=sum("priority" in e["retained"] for e in sub)))
    return dict(frame_id=frame["frame_id"],scene=frame["scene_id"],clip=frame["clip_id"],t_ms=frame["t_ms"],
                phase=frame["session_id"],items=item_count,band=band,events=events,assignment=assignment,
                source_task=None if row is None else row["task_id"],cost=counts,work=dict(work),
                trace=trace,edges=edges,zones=zone_rows)


def aggregate(details):
    costs,links,areas = defaultdict(Counter),defaultdict(Counter),defaultdict(Counter)
    reasons = Counter()
    for r in details:
        for key in ("all","scene/"+r["scene"],"frame/"+r["band"],"phase/"+r["phase"]):
            summary = costs[key]
            summary.update(frames=1,nodes=len(r["events"]),item_refs=r["items"])
            summary.update(r["cost"])
            summary["directions"] += r["work"].get("directions",0)
            summary["priority_directed"] += r["work"].get("priority_directed",0)
        for z in r["zones"]:
            for group in ("all",z["group"]):
                val = areas[group]
                val["regions"] += 1
                val.update({k:z[k] for k in ("items","assigned_nodes","all_pairs","selected_pairs","available","retained")})
        for e in r["edges"]:
            groups = ["all","kind/"+e["kind"],"depth/"+str(e["depth"]),
                      "relation/"+e["relation"],"scene/"+r["scene"],"frame/"+r["band"]]
            if e["kind"]=="item":
                groups.extend(("item_zone/"+e["zone"],"item_depth/"+str(e["depth"]),"item_frame/"+r["band"]))
            for group in groups:
                stats = links[group]
                stats["required"] += 1
                stats[e["stage"]] += 1
                stats.update(e["retained"])
                if e["stage"]=="available":
                    stats["via_"+e["priority_stage"]] += 1
                    stats["stage_"+e["parent_stage"]] += 1
            if e["stage"]=="available" and "priority" not in e["retained"]:
                reasons[e["parent_stage"]] += 1
    for c in costs.values():
        check(c["directions"]==2*c["all"] and c["priority"]<=min(8*c["nodes"],c["all"]),
              "cost accounting error")
    for c in links.values():
        check(c["required"]==sum(c[k] for k in ("both_missing","child_missing","parent_missing","available"))
              and c["available"]==c["all"] and c["parent1"]<=c["parent3"]<=c["parent3_lr"]<=c["priority"]<=c["all"]
              and c["via_pruned"]==c["available"]-c["priority"],"inconsistent edge partition")
    return dict(costs=costs,links=links,areas=areas,loss_reasons=reasons)


def evaluate(frames,selected,predictions,truth):
    control = {f["frame_id"]:proposal_frame(f,truth[f["frame_id"]]) for f in frames}
    # Fixed from the pilot input design, not selected by model performance.
    pilot = [f["frame_id"] for f in frames if f["t_ms"]==900]
    fixed = [f["frame_id"] for f in frames if f["t_ms"] in (900,20900)]
    check(len(fixed)==16 and len(pilot)==8,"fixed panel changed")
    result = {}
    recorded = []
    for name,keys in (("geometry/pilot8",pilot),("geometry/fixed16",fixed),
                      ("geometry/all288",list(control))):
        result[name] = aggregate([control[k] for k in keys])
    recorded.extend(("geometry",r) for r in control.values())
    chosen = [f for f in frames if f["frame_id"] in selected]
    check(len(chosen)==len(selected),"wrong selection")
    groups = {}
    for name,rows in predictions.items():
        ready = []
        states = Counter()
        for f in chosen:
            key = f["frame_id"]
            row = rows.get(key)
            states[row["outcome"] if row else "pending"] += 1
            if not row or row["outcome"]!="ok" or name.startswith("R0"):
                continue
            ready.append(proposal_frame(f,truth[key],row))
        part = dict(selected=len(selected),outcomes=states,eligible=len(ready),
                    unsupported=name.startswith("R0"),empty=sum(not r["events"] for r in ready))
        if ready:
            part.update(aggregate(ready))
            part["same_frames_geometry"] = aggregate([control[r["frame_id"]] for r in ready])
            recorded.extend((name,r) for r in ready)
        groups[name] = part
    return dict(geometry=result,models=groups),recorded
