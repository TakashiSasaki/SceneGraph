"""CPU A16. The evaluator maps boxes once. Each arm starts afresh from the same observations."""
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"synthetic_eval"))
from snapshot import check, blob
from alignment import assign, sample_state
from judge import Judge,availability
from evaluate import iou
import bridge
import history

# No dependency on the generated answers or scene graph when parsing the question.
FORMS = (("はどこ","find"),("の場所","find"),("の直下","contents"),("の全階層","recursive"),
         ("を最後に見た場所","last"),("の移動","move"))
AUX = ("q01","q04","q05","q06","q10")
ARMS = ("base","box","box_retrack","window","coverage","history","parsed","literal","id","parent")
ALLOWED = dict(base=(),box=("bbox",),window=("valid_until_ms",),coverage=("coverage",),
               history=("valid_until_ms","coverage"),id=("entity_id","parent_id","adjacent"),
               parent=("parent_id","relation"),box_retrack=("bbox","entity_id","parent_id","adjacent"),
               parsed=(),literal=())


def literal(q):
    # Explicit time interval and the non-verbal mark qualifier are common inputs.
    check(set(q)<={"query_id","scene_id","segment","text","at_ms","from_ms","filter",
                   "scope_name","target","mode"},"unrecognized query fields")
    return {k:v for k,v in q.items() if k not in ("scope_name","target","mode")}


def structured(q):
    result = literal(q)
    text = q["text"]
    if text.endswith("はあるか"):
        scope,sep,target = text.removesuffix("はあるか").partition("に")
        check(scope and sep and target,"unrecognized scope syntax")
        return dict(result,mode="find",scope_name=scope,target=target)
    for suffix,mode in FORMS:
        if text.endswith(suffix):
            target = text.removesuffix(suffix)
            check(target and (mode=="move")==("from_ms" in result),"invalid target or period")
            return dict(result,mode=mode,target=target)
    raise ValueError("question is outside the frozen grammar")


def slots(q):
    values = history.parsed(q)
    return dict(mode=values["mode"],target=values["target"],scope_name=history.norm(q.get("scope_name","")),
                filter=q.get("filter",{}),from_ms=q.get("from_ms"),at_ms=q["at_ms"])


def auxiliary(frames,truth,questions,answers):
    """A new panel at 900 ms. Never score a prediction from t=900 against a question at t=0."""
    instants = {f["t_ms"]:truth[f["frame_id"]] for f in frames if f["t_ms"] in (0,900)}
    def layout(world):
        return {k:{p:v.get(p) for p in ("features","kind","parent_id","relation","coverage")}
                for k,v in world.items()}
    check(layout(instants[0])==layout(instants[900]),"layout changed before the auxiliary instant")
    rows,targets = [],{}
    for q in questions:
        key = q["query_id"]
        if key.split("-")[1] not in AUX:
            continue
        g = deepcopy(answers[key])
        check(q["at_ms"]==g["at_ms"]==0 and "from_ms" not in q,"unexpected auxiliary task")
        g["at_ms"] = 900
        for a in g.get("acceptable",[]):
            check(a["seen"]==[0,0] and "before" not in a,"not a single instant")
            a["seen"] = [900,900]
            for e in a["evidence"]:
                check(e["start_ms"]==e["end_ms"]==0,"evidence time drift")
                e.update(start_ms=900,end_ms=900)
        rows.append(dict(q,at_ms=900))
        targets[key] = g
    check(len(targets)==len(rows)==len(AUX),"unexpected auxiliary questions")
    return rows,targets


def alignment(frames,truth,events,selected,raw):
    """Fix correspondences before changing any event. No identity or names influence assignment."""
    grouped = defaultdict(list)
    for e in events:
        grouped[e["frame_id"]].append(e)
    mapping = {}
    rows = []
    for f in frames:
        fid = f["frame_id"]
        gate = sample_state(fid,selected,raw)
        info = dict(frame_id=fid,scene=f["scene_id"],t_ms=f["t_ms"],gate=gate)
        if gate!="ready":
            rows.append(info)
            continue
        world = truth[fid]
        matched = assign(grouped[fid],world,.50)
        reverse = {matched[e["event_id"]]:e for e in grouped[fid] if e["event_id"] in matched}
        check(len(matched)==len(reverse),"unpaired events")
        mapping.update(matched)
        linked = [(e,world[k]) for k,e in reverse.items()]
        overlaps = [iou(e["bbox"],g["bbox"]) for e,g in linked]
        n = len(linked)
        info.update(predicted=len(grouped[fid]),visible=len(world),matched=n,missing=len(world)-n,
                    matched_iou70=sum(v>=.7 for v in overlaps),box_iou70=n,
                    visible_items=sum(g["kind"]=="item" for g in world.values()),
                    matched_items=sum(g["kind"]=="item" for _,g in linked),
                    parent_pairs=sum(g.get("parent_id") in reverse for _,g in linked),
                    correct_pairs=sum(g.get("parent_id") in reverse and
                        e.get("parent_id")==reverse[g["parent_id"]]["entity_id"] and
                        e.get("relation")==g["relation"] for e,g in linked))
        rows.append(info)
    return mapping,rows


def project(events,mapping,truth):
    """Pair via the evaluator and keep separate channels. Only predicted track tokens label nodes."""
    current = {(e["frame_id"],mapping[e["event_id"]]):e["entity_id"] for e in events if e["event_id"] in mapping}
    check(len(current)==len(mapping),"changed assignment")
    channels = {key:{} for key in ("box","window","coverage","id","parent")}
    # The ID control supplies equivalence classes, with no inventory string exposed to lookup.
    names = {}
    lookup = {}
    for e in events:
        eid,fid = e["event_id"],e["frame_id"]
        key = mapping.get(eid)
        if key is None:
            track = e["entity_id"]
        else:
            g = truth[fid][key]
            track = names.setdefault((key,e["kind"]),"aligned-"+eid)
            channels["box"][eid] = dict(bbox=g["bbox"])
            if g.get("valid_until_ms") is not None:
                channels["window"][eid] = dict(valid_until_ms=g["valid_until_ms"])
            if "coverage" in g:
                channels["coverage"][eid] = dict(coverage=g["coverage"])
            parent = g.get("parent_id")
            if g["kind"]!="flash":
                if not parent:
                    channels["parent"][eid] = dict(parent_id=None,relation=None)
                elif (fid,parent) in current:
                    channels["parent"][eid] = dict(parent_id=current[fid,parent],relation=g["relation"])
        lookup[fid,e["entity_id"]] = track
    check(len(lookup)==len(events),"duplicate observation within frame")
    for e in events:
        fid = e["frame_id"]
        patch = dict(entity_id=lookup[fid,e["entity_id"]])
        if e.get("parent_id"):
            patch["parent_id"] = lookup[fid,e["parent_id"]]
        if e.get("adjacent"):
            patch["adjacent"] = [[p,lookup[fid,k]] for p,k in e["adjacent"]]
        channels["id"][e["event_id"]] = patch
    return channels


def alter(events,channels,arm,cutoff):
    check(arm in ARMS and arm!="box_retrack","invalid intervention")
    parts = ("window","coverage") if arm=="history" else () if arm in ("base","parsed","literal") else (arm,)
    edited = []
    for e in events:
        row = dict(e)
        for part in parts:
            for field,value in channels[part].get(e["event_id"],{}).items():
                if field=="valid_until_ms":
                    # A later closure time cannot leak into the current prefix.
                    value = min(value,cutoff+1)
                if value is None:
                    row.pop(field,None)
                else:
                    row[field] = value
        edited.append(row)
    return edited


def retrack(fs,raw,boxes):
    """Change only matched input coordinates and propagate the effect through the ordinary tracker."""
    batch = {}
    for f in fs:
        fid = f["frame_id"]
        if fid not in raw:
            continue
        row = raw[fid]
        nodes = [dict(n,**boxes.get(fid+"."+str(n["id"]),{})) for n in row.get("nodes",[])]
        batch[fid] = dict(row,nodes=nodes)
    events,_,_ = bridge.convert(fs,batch,"features")
    return events


def delta(original,edited,arm):
    """Audit all changed columns. Preserve endpoint event IDs when tracks are relabeled."""
    diff = Counter()
    fields = set(ALLOWED[arm])
    changed = []
    check(len(original)==len(edited),"changed event inventory")
    links = {}
    for old,new in zip(original,edited,strict=True):
        check(old["event_id"]==new["event_id"],"event order changed")
        links[old["frame_id"],old["entity_id"]] = new["entity_id"]
    for old,new in zip(original,edited,strict=True):
        keys = sorted(k for k in set(old)|set(new) if k not in old or k not in new or old[k]!=new[k])
        check(set(keys)<=fields,"unexpected field change")
        if arm in ("box_retrack","id") and old.get("parent_id"):
            check(links[old["frame_id"],old["parent_id"]]==new["parent_id"],"parent event changed")
        if keys:
            diff.update(keys)
            changed.append(dict(event_id=old["event_id"],before={k:old[k] for k in keys if k in old},
                               after={k:new[k] for k in keys if k in new}))
    return dict(fields=diff,events=len(changed),changes=changed)
