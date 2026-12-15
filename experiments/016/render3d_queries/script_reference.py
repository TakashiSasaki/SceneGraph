"""Physical script and expected answers. No access to render receipts or predictions."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re

from questions import HERE,RENDER,all_questions,cutoff,frames,save,sha

NOTICE = {"source":"synthetic_script","recognition_score":False,"visibility_measured":False}


def route(world,key):
    out = []
    while key is not None:
        if key in out or key not in world:
            raise ValueError("cycle or unknown parent")
        out.append(key)
        key = world[key]["parent"]
    if out[-1]!="room":
        raise ValueError("unrooted path")
    return list(reversed(out))


def path(world,item):
    ids = route(world,item)
    return dict(item=item,parent=world[item]["parent"],category=world[item]["category"],
                path=ids,edges=[world[k]["relation"] for k in ids[1:]],
                labels=[world[k]["code"] for k in ids],
                closed_ancestors=[k for k in ids[:-1] if world[k]["closed"] is True])


def members(world,scope,direct=False):
    if scope not in world:
        raise ValueError("unknown scope")
    return sorted(k for k in world if (world[k]["parent"]==scope if direct else scope in route(world,k)[:-1]))


def validate_world(series):
    baseline = None
    for t,world in enumerate(series):
        signatures = {k:(o["name"],o["code"],o["category"]) for k,o in world.items()}
        if baseline is not None and baseline!=signatures:
            raise ValueError("inventory or marking changed")
        baseline = signatures
        indices = {r["index"] for r in world.values()}
        if indices!=set(range(1,len(world)+1)):
            raise ValueError("unexpected object indices")
        if world["room"]["relation"] is not None:
            raise ValueError("root relation")
        for k,o in world.items():
            route(world,k)
            if k!="room" and o["relation"] not in {"on","inside","part_of","located_in"}:
                raise ValueError("unknown edge")
        if "focus" not in world:
            raise ValueError("missing target")
        if any(x["closed"] for x in world.values()) and t!=1:
            raise ValueError("unexpected phase with closed container")


def movement(series,key):
    changes = []
    for t in (0,1):
        a,b = series[t:t+2]
        left,right = path(a,key),path(b,key)
        changed = left["path"]!=right["path"]
        moved = a[key]["anchor_xyz"]!=b[key]["anchor_xyz"]
        through = [k for k in left["path"][:-1] if k in right["path"][:-1]
                   and a[k]["anchor_xyz"]!=b[k]["anchor_xyz"]]
        kind = ("different_path" if changed else
                "container_moved" if through and moved else
                "anchor_moved" if moved else "same_endpoints")
        # Equality of endpoint poses does not rule out a move and return.
        changes.append(dict(source_phase=t,destination_phase=t+1,kind=kind,
                            common_moved_ancestors=through,source_path=left["path"],destination_path=right["path"],
                            source_xyz=a[key]["anchor_xyz"],destination_xyz=b[key]["anchor_xyz"],
                            unobserved_after_ms=cutoff(t),first_next_ms=(t+1)*60000,
                            changed_endpoints=changed or moved,exact_move_ms=None))
    return changes


def reference(plan,series):
    op,t,cid = plan["task"],plan["phase"],plan["segment"]
    key = plan.get("object")
    scope = plan.get("scope")
    result = dict(**NOTICE,**plan,observation_answer=None,script_absent=False)
    if op=="gap":
        return dict(result,script_state="unknown_between_captures",paths=[],count=None,
                    evidence_groups=[],last_prior_frames=frames(cid,0),
                    gap_after_ms=cutoff(0),next_capture_ms=60000,answerable_from_frames=False)
    w = series[t]
    groups = [0,1,2] if op=="move" else ([0,1] if op=="last" else [t])
    result["evidence_groups"] = [dict(phase=i,views=frames(cid,i)) for i in groups]
    result["script_state"] = "at_capture"
    if op in ("name","alias"):
        ids = sorted(k for k,v in w.items() if v["category"]==plan["category"]
                     and not (v["category"]=="box" and v["closed"] is not None))
        result.update(accept="any_one",same_kind_candidates=ids)
    elif op in ("mark","location","last","move","closed","absence_check"):
        ids = [key]
        focus = w[key]
        same = sorted(k for k,v in w.items() if v["category"]==focus["category"])
        match = [k for k in same if w[k]["code"]==focus["code"]]
        if match!=[key]:
            raise ValueError("ambiguous marked target")
        result.update(accept="specific_identity",target_label=focus["code"],
                      same_kind_candidates=same,if_mark_unreadable=same if focus["code"] else [])
        if op=="mark" and (not focus["code"] or plan["printed"]!=focus["code"]):
            raise ValueError("marker mismatch")
        if op=="last":
            result.update(script_state="requires_visibility",last_observed_ms=None,
                          history=[dict(phase=i,**path(series[i],key)) for i in groups])
        if op=="move":
            result.update(transitions=movement(series,key),
                          history=[dict(phase=i,**path(series[i],key)) for i in groups])
        if op=="closed":
            if scope not in route(w,key)[:-1] or w[scope]["closed"] is not True:
                raise ValueError("expected physically present but covered")
            result.update(script_state="present_in_closed_scope",answerable_from_frames=False)
        if op=="absence_check":
            if key in members(w,scope):
                raise ValueError("queried item is not absent")
            result.update(script_state="absent_in_script_scope_only",script_absent=True,
                          scope_path=route(w,scope),scope_population=members(w,scope),
                          elsewhere=path(w,key),coverage_attested=False,accept="bounded_absence_if_verified")
            ids = []
    elif op in ("direct","recursive"):
        ids = members(w,scope,direct=op=="direct")
        if op=="recursive":
            ids = [k for k in ids if w[k]["category"]==plan["category"]]
        result.update(scope_path=route(w,scope),scope_population=members(w,scope),
                      accept="all_members",counts_by_kind=Counter(w[k]["category"] for k in ids),
                      counts_by_parent=Counter(w[k]["parent"] for k in ids),coverage_attested=False)
    else:
        raise ValueError("unknown task")
    if not ids and op!="absence_check":
        raise ValueError("empty expected positive "+plan["query_id"])
    result["paths"] = [path(w,k) for k in ids]
    result["count"] = len(ids) if op in ("direct","recursive","absence_check") else None
    return result


def build():
    queries,paraphrases,plans,worlds = all_questions()
    if (len(worlds)!=24 or len(queries)!=240 or len({q["query_id"] for q in queries})!=240
            or Counter(p["slot"] for p in plans)!={i:24 for i in range(1,11)}):
        raise ValueError("unexpected question inventory")
    states,answers = [],[]
    for cid,periods in worlds.items():
        validate_world(periods)
        for t,w in enumerate(periods):
            states.append(dict(**NOTICE,segment=cid,phase=t,frames=frames(cid,t),objects=w))
    for q,b,p in zip(queries,paraphrases,plans,strict=True):
        cid = p["segment"]
        world = worlds[cid]
        available = {obj["code"] for t,w in enumerate(world) if t*60000<=q["at_ms"] for obj in w.values()}
        for row in (q,b):
            if set(row)!={"query_id","segment","at_ms","text"} or any(
                    row[k]!=p[k] for k in ("query_id","segment","at_ms")):
                raise ValueError("leak in question")
            printed = re.findall("「([^」]+)」",row["text"])
            if any(code not in available for code in printed) or any(
                    token in row["text"] for token in ("focus","level","USB","海の図鑑")):
                raise ValueError("unrendered identifier")
        if q["text"]==b["text"]:
            raise ValueError("identical paraphrase")
        a = reference(p,world)
        if any(r["t_ms"]>p["at_ms"] for g in a["evidence_groups"] for r in g["views"]):
            raise ValueError("future frame")
        answers.append(a)
    summary = dict(**NOTICE,clips=len(worlds),phases=len(states),frames=len(states)*2,
        questions=len(queries),phrasing_variants=len(paraphrases),
        task_counts=Counter(a["task"] for a in answers),script_states=Counter(a["script_state"] for a in answers),
        multiple_name_matches=sum(a["task"] in ("name","alias") and len(a["paths"])>1 for a in answers),
        transitions=Counter(t["kind"] for a in answers for t in a.get("transitions",[])),
        direct_members=sum(a["count"] for a in answers if a["task"]=="direct"),
        recursive_members=sum(a["count"] for a in answers if a["task"]=="recursive"),
        unique_script_entities=sum(len(periods[0]) for periods in worlds.values()),
        layout=sha(RENDER/"layout.py"))
    return queries,paraphrases,states,answers,summary


def main(check=False):
    prompts,alternate,states,answers,summary = build()
    names = ("queries.jsonl","paraphrases.jsonl","inventory.jsonl","script_answers.jsonl")
    for name,rows in zip(names,(prompts,alternate,states,answers),strict=True):
        save(HERE/name,rows,check)
    summary["hashes"] = {n:sha(HERE/n) for n in names}
    save(HERE/"script_summary.json",summary,check)
    print(summary)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
