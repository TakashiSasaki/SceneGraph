"""Offline scoring only. The index builder has no import or path to survey annotations."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from frames import lines, save
from history import norm


def iou(a,b):
    def area(r):
        return max(0,r[2]-r[0])*max(0,r[3]-r[1])
    intersection = area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
    return intersection/(area(a)+area(b)-intersection) if intersection else 0


def detection(frames, events, truth, condition):
    """One-to-one within a frame, union of hits within each observable interval."""
    frames = {f["frame_id"]:f for f in frames}
    predictions = defaultdict(list)
    for e in events:
        if e.get("bbox") and e.get("status","observed") == "observed":
            predictions[e["frame_id"]].append(e)
    targets = defaultdict(list)
    units = {}
    for g in truth:
        unit = g["unit_id"]
        if unit in units:
            raise ValueError(f"Duplicate unit {unit}")
        units[unit] = dict(unit_id=unit, observable=g["observable"], sampled=False,
                           annotated=False,hits=[], location_hits=[])
        for frame, box in g["boxes"].items():
            if frame not in frames:
                raise ValueError(f"Missing frame {frame}")
            if condition not in frames[frame]["selected"]:
                continue
            units[unit]["sampled"]=True
            if box:
                units[unit]["annotated"]=True
                targets[frame].append((unit,norm(g["name"]),box))
    for frame, expected in targets.items():
        candidates = predictions[frame]
        for field in ("hits","location_hits"):
            feasible = {}
            for unit,name,box in expected:
                matches = [(iou(box,p["bbox"]),i) for i,p in enumerate(candidates)
                           if field=="location_hits" or norm(p["features"]["name"])==name]
                feasible[unit] = [i for v,i in sorted(matches,reverse=True) if v>=.5]
            assign = {}
            def augment(unit,seen):
                for i in feasible[unit]:
                    if i not in seen:
                        seen.add(i)
                        if i not in assign or augment(assign[i],seen):
                            assign[i]=unit
                            return True
                return False
            for unit in sorted(feasible):
                augment(unit,set())
            for i,unit in assign.items():
                units[unit][field].append(candidates[i]["event_id"])
    counts=Counter()
    for u in units.values():
        counts["inventory"]+=1
        if not u["observable"]:
            u["stage"]="not_visible"
        elif not u["sampled"]:
            u["stage"]="not_sampled"
        elif not u["annotated"]:
            u["stage"]="needs_review"
        elif not u["hits"]:
            u["stage"]="class_or_localization"
        else:
            u["stage"]="hit"
        counts[u["stage"]]+=1
    return dict(condition=condition, counts=dict(counts), units=list(units.values()))


def unique(rows):
    result={}
    for row in rows:
        key=row["query_id"]
        if key in result:
            raise ValueError(f"Duplicate query_id {key}")
        result[key]=row
    return result


def correct(candidate, acceptable):
    if candidate.get("issues") or candidate["entity_id"] not in acceptable["ids"]:
        return False
    if candidate.get("path")!=acceptable["path"]:
        return False
    if "before" in acceptable and candidate.get("before",{}).get("path")!=acceptable["before"]:
        return False
    if "seen" in acceptable:
        a,b=acceptable["seen"]
        if not a<=candidate["last_seen_ms"]<=b:
            return False
    links=candidate.get("links",[])
    if not links or not acceptable.get("evidence"):
        return False
    # A required interval is tied to a particular entity (including each parent).
    return all(any(r["entity_id"] in group["ids"] and group["start_ms"]<=r["t_ms"]<=group["end_ms"]
                   for r in links+candidate.get("before",{}).get("links",[]))
               for group in acceptable["evidence"])


def score(answers, truth):
    predictions = unique(answers)
    gold = unique(truth)
    if predictions.keys()-gold.keys():
        raise ValueError("Answers contain query IDs outside this evaluation")
    per_query=[]
    confusion=Counter()
    for key,g in gold.items():
        row=predictions.get(key,{"state":"missing","ranked":[]})
        want, got=g["state"],row["state"]
        if "at_ms" in row and row["at_ms"]!=g["at_ms"]:
            raise ValueError(f"Wrong query time {key}")
        confusion[want+"->"+got]+=1
        item=dict(query_id=key, expected=want, predicted=got, ok=want==got)
        if "acceptable" in g:
            valid = [any(correct(v, a) for a in g["acceptable"]) for v in row["ranked"]]
            item.update(top1=bool(valid and valid[0] and got=="confirmed"),
                        hit3=got=="confirmed" and any(valid[:3]))
            item["ok"]=item["top1"]
        elif "members" in g:
            expected=set(g["members"])
            actual={m["entity_id"] for m in row.get("members",[])}
            n=len(expected&actual)
            f1=2*n/(len(expected)+len(actual)) if expected or actual else None
            item.update(list_type=g["list_type"], tp=n, fp=len(actual-expected),
                        fn=len(expected-actual),f1=f1, absolute_error=abs(len(actual)-len(expected)),
                        ok=want==got and expected==actual)
        elif want=="confirmed":
            raise ValueError(f"Missing location or membership truth for {key}")
        per_query.append(item)
    locations=[q for q in per_query if "top1" in q]
    lists={}
    for kind in ["contents","recursive"]:
        group=[q for q in per_query if q.get("list_type")==kind]
        if group:
            tp,fp,fn=(sum(q[x] for q in group) for x in ("tp","fp","fn"))
            lists[kind]=dict(n=len(group),tp=tp,fp=fp,fn=fn,
                             f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else None,
                             count_mae=sum(q["absolute_error"] for q in group)/len(group))
    return dict(total=len(gold), correct=sum(r["ok"] for r in per_query),
                locations=len(locations), top1=sum(q["top1"] for q in locations),
                hit3=sum(q["hit3"] for q in locations), lists=lists,
                confusion=dict(confusion), per_query=per_query)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    sub=cli.add_subparsers(dest="command",required=True)
    detect=sub.add_parser("detection")
    detect.add_argument("frames",type=Path)
    detect.add_argument("events",type=Path)
    detect.add_argument("--condition",default="K2")
    search=sub.add_parser("search")
    search.add_argument("answers",type=Path)
    for p in [detect,search]:
        p.add_argument("truth",type=Path)
        p.add_argument("out",type=Path)
    args=cli.parse_args()
    if args.command=="detection":
        result=detection(lines(args.frames),lines(args.events),lines(args.truth),args.condition)
    else:
        result=score(lines(args.answers),lines(args.truth))
    save(args.out,result)
