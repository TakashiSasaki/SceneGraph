"""Re-score eight labeled schematic images independently of the scripted search exercise."""
import argparse
from collections import Counter,defaultdict
import json

from still38 import ROOT,HERE,EX,read,rows,packed,check,sha,tsv,unique,write_or_verify
from still38 import bridge,detection,iou
from history import norm
import recognition


RUN="synthetic-pilot-v1"
DIR=HERE/"inventory/diagrams"
STORY=EX/".local/demo-v2"
REFERENCE=EX/"measurements/synthetic-pilot-v1-base.json"
FROZEN=ROOT/".local/recognition-016/runs"/RUN
LABELS=DIR/"targets.json"
DATA=DIR/"predictions.jsonl.gz"
METHODS=tuple(recognition.CONDITIONS)
SPATIAL=tuple(k for k in METHODS if not k.startswith("R0-"))
SCORES=("position","named","position_name_or_text","child_candidate","parent_candidate",
        "raw_pair","raw_forward","raw_reverse","reverse_predicate","available_pair","reverse","parent_box",
        "typed_link","named_link","two_steps","route")
IMPORTANCE={"s01":18,"s02":30,"s03":18,"s04":24,"s05":36,"s06":36,"s07":20,"s08":12}


def clips():
    frames=[r for r in rows(EX/"inputs/synthetic_frames.jsonl") if r["clip_id"].endswith("_t0")
            and r["number"]==6]
    check(len(frames)==8 and {r["scene_id"] for r in frames}==set(IMPORTANCE) and
          all(r["t_ms"]==900 and "K3" in r["selected"] for r in frames),"diagram clocks")
    return {r["frame_id"]:r for r in frames}


def unit(e):
    return e["frame_id"].split(":")[0]+"."+e["entity_id"].split(".",1)[1]


def annotations():
    chosen=clips()
    events=[e for e in rows(STORY/"scripted_events.jsonl") if e["frame_id"] in chosen]
    truth=[]
    for u in rows(STORY/"evaluation/detection.jsonl"):
        shown={k:v for k,v in u["boxes"].items() if k in chosen}
        if shown:
            truth.append(dict(u,boxes=shown))
    return dict(events=events,truth=truth)


def check_gold(gold):
    frames=clips()
    events={e["entity_id"]:e for e in gold["events"]}
    check(len(events)==len(gold["events"])==248,"event count")
    check(Counter(e["kind"]for e in events.values())=={"item":194,"container":28,"place":26},"node kinds")
    truth=gold["truth"]
    units=unique(truth,"unit_id")
    check(len(units)==194,"individual boxes")
    counts=Counter()
    for k,e in events.items():
        fid=e["frame_id"]
        check(fid in frames and k.partition(".")[0]==frames[fid]["scene_id"] and e["bbox"] and
              e["valid_until_ms"]>=frames[fid]["t_ms"],"frame binding")
        if e["kind"]=="item":
            g=units[unit(e),]
            check(g["observable"] and g["boxes"]=={fid:e["bbox"]} and
                  e["features"]["name"]==g["name"] and e["relation"] in ("on","inside"),"invalid inventory")
            counts[frames[fid]["scene_id"]]+=1
        seen={k}
        while e.get("parent_id"):
            e=events[e["parent_id"]]
            check(e["frame_id"]==fid and e["entity_id"] not in seen,"cycle or cross-frame link")
            seen.add(e["entity_id"])
        check(e["entity_id"].endswith(".room"),"non-root terminal")
    check(counts==IMPORTANCE,"scenario sizes")
    return events


def selected(path):
    m=read(path/"manifest.json")
    cfg=m["config"]
    check(m["run_id"]==path.name==RUN and cfg["conditions"]==list(METHODS)
          and cfg["selection"]=="pilot" and cfg["dataset"]=="synthetic"
          and m["config_sha256"]==recognition.digest(cfg),"unexpected source")
    files=clips()
    check(len(cfg["sources"])==8 and {s["frame_id"]for s in cfg["sources"]}==set(files),"wrong sample size")
    for src in cfg["sources"]:
        fid=src["frame_id"]
        check(src["sha256"]==files[fid]["photo_sha256"]==recognition.sha(ROOT/src["path"]),"source mismatch")
    summary=read(path/"summary.json")
    check(summary["first_open"] is None and summary["logical_tasks"]==168 and
          summary["attempts"]==summary["attempt_ends"],"still running")
    preds=list(rows(path/"predictions.jsonl"))
    verify_rows(preds,METHODS)
    return b"".join(packed(r) for r in preds)


def verify_rows(predictions,methods):
    data=unique(predictions,"condition","frame_id")
    frames=clips()
    check(set(data)=={(m,f) for m in methods for f in frames},"missing prediction")
    for (k,f),r in data.items():
        check(r["run_id"]==RUN and r["id"]==f.replace(":","_") and r["sha256"]==frames[f]["photo_sha256"]
              and r["t_ms"]==frames[f]["t_ms"] and r["task_id"]==k+"/"+r["id"] and
              r["outcome"]in ("ok","invalid","truncated","upstream_failed"),"wrong record")
    return data


def ground_frames(events):
    output=defaultdict(list)
    for k,e in events.items():
        if e["kind"]=="item":
            output[e["frame_id"]].append(e)
    return output


def route(e,gold):
    parents=[]
    while e.get("parent_id"):
        e=gold[e["parent_id"]]
        parents.append(e)
    return parents


def chain(item,found,events,parents):
    """Follow actual child-to-parent links. Only the item's own name is used to score a named link."""
    out=[]
    current=found
    prev=item
    seen=set()
    for target in parents:
        if current is None or current.get("status","observed")!="observed":
            break
        par=events.get(current.get("parent_id"))
        if not par or par.get("status","observed")!="observed" or par["entity_id"] in seen or par==current or par["frame_id"]!=item["frame_id"]:
            break
        seen.add(current["entity_id"])
        box=par.get("bbox")
        overlap=iou(box,target["bbox"]) if box else 0
        out.append(dict(event=par["event_id"],iou=overlap,relation=current.get("relation","-"),
                        expected=prev["relation"],correct_type=int(prev["relation"]==current.get("relation"))))
        current=par
        prev=target
    length=0
    for link in out:
        if link["iou"]<.5:
            break
        length+=1
    return out,length


def evidence(item,n,parents,local,edges,typed):
    """Local possibilities only, distinct boxes but no assignment or uniqueness claim across items."""
    par=parents[0]
    def near(g):
        return {r["event_id"]:r for r in local if r.get("bbox")and iou(r["bbox"],g["bbox"])>=.5}
    parent=near(par)
    children=near(item)
    pairs={(a,b)for a in children for b in parent if a!=b}
    observed=[v for v in parent.values()if v.get("status","observed")=="observed" and
              n and v["entity_id"]!=n["entity_id"]]
    rev=any(v.get("parent_id")==n["entity_id"] for v in observed)
    def joined(ids):
        return json.dumps(sorted(ids),ensure_ascii=False,separators=(",",":"))
    return dict(child_candidate=int(bool(children)),parent_candidate=int(bool(parent)),
        raw_pair=int(bool(pairs)),raw_forward=int(bool(pairs&edges)),
        raw_reverse=int(any((b,a)in edges for a,b in pairs)),available_pair=int(bool(observed)),
        reverse_predicate=int(any((b,a,item["relation"])in typed for a,b in pairs)),
        reverse=int(rev),possible_parents=joined(parent),possible_children=joined(children),
        usable_parents=joined(v["event_id"]for v in observed))


def reason(possible,n,links,appropriate,one_link):
    if not possible["child_candidate"]:
        return "missing_item"
    if not n:
        return "unassigned_item"
    if not possible["available_pair"]:
        return "no_distinct_parent"
    if appropriate:
        return "linked"
    if one_link:
        return "wrong_predicate"
    if possible["reverse"]:
        return "reversed"
    if links:
        return "other_parent"
    return "no_usable_edge"


def one(k,frame,g,match,observations,ids,lookup,by_node,local,edges,typed):
    loc=match["location_hits"]
    names=match["hits"]
    check(len(loc)<=1 and len(names)<=1 and match["sampled"] and match["annotated"],"one frame only")
    events=observations
    n=events[loc[0]] if loc else None
    named=events[names[0]] if names else None
    target=g["features"]["name"]
    parents=route(g,ids)
    check(parents,"missing immediate parent")
    position=int(bool(n))
    raw=by_node.get(n["event_id"],{}) if n else {}
    text=raw.get("text","")
    same_name=bool(n) and norm(n["features"]["name"])==norm(target)
    same_text=bool(text and norm(text)==norm(target))
    links,n_steps=chain(g,n,lookup,parents)
    name_links,name_steps=chain(g,named,lookup,parents)
    one_link=int(n_steps>0)
    appropriate=int(bool(one_link and links[0]["correct_type"]))
    both=int(bool(name_steps>0 and name_links[0]["correct_type"]))
    possible=evidence(g,n,parents,local,edges,typed)
    stage=reason(possible,n,links,appropriate,one_link)
    return dict(condition=k,scene=frame["scene_id"],frame=frame["frame_id"],unit=unit(g),entity=g["entity_id"],
                name=target,parent=g["parent_id"],parent_name=parents[0]["features"]["name"],
                predicate=g["relation"],steps=len(parents),position=position,named=int(bool(named)),
                position_name_or_text=int(same_name or same_text),**possible,stage=stage,
                parent_box=one_link,typed_link=appropriate,
                named_link=both,two_steps=int(n_steps>=2) if len(parents)>=2 else "-",
                route=int(n_steps==len(parents)),matched_steps=n_steps,
                event=n["event_id"] if n else "-",name_event=named["event_id"] if named else "-",
                returned_label=raw.get("label","-"),search_name=n["features"]["name"]if n else "-",
                text=json.dumps(text,ensure_ascii=False),
                iou=f"{iou(g['bbox'],n['bbox']):.6f}" if n else "-",
                predicted_parent=links[0]["event"]if links else "-",
                parent_overlap=f"{links[0]['iou']:.6f}" if links else "-",
                predicted_predicate=links[0]["relation"]if links else "-",
                path=json.dumps(links,ensure_ascii=False,separators=(",",":")),
                name_path=json.dumps(name_links,ensure_ascii=False,separators=(",",":")))


def overlaps(g,events,edges,ids):
    """Best overlap per child for each directed pair test. Do not reuse as a one-to-one detection count."""
    parent=ids[g["parent_id"]]
    boxes={e["event_id"]:e["bbox"]for e in events if e.get("bbox")}
    a={i:iou(g["bbox"],v)for i,v in boxes.items()}
    b={i:iou(parent["bbox"],v)for i,v in boxes.items()}
    pairs={(x,y) for x in a for y in b if x!=y}
    def best(seq):
        return max((min(a[x],b[y])for x,y in seq),default=0.)
    return dict(pair=best(pairs),forward=best(pairs&edges),
                reverse=best((x,y)for x,y in pairs if (y,x)in edges))


def sensitivity(k,local,edges,gold,output):
    tests=[overlaps(gold[u["entity"]],local[u["frame"]],edges[u["frame"]],gold)for u in output]
    for threshold in (.25,.50,.75):
        c=Counter()
        for item,values in zip(output,tests,strict=True):
            for key,x in values.items():
                yes=x>=threshold
                if threshold==.50:
                    check(yes==item["raw_"+key],"raw endpoint overlap")
                c[key]+=int(yes)
        yield dict(condition=k,threshold=f"{threshold:.2f}",items=len(output),**c)


def method(k,data,gold,truth,*,compare_earlier=True):
    frames=clips()
    per=ground_frames(gold)
    caption=k.startswith("R0-")
    by_id={}
    local={}
    edges={}
    typed={}
    observations=[]
    images=[]
    for fid,frame in sorted(frames.items()):
        r=data[k,fid]
        found,assoc,issues=bridge.convert([frame],{fid:r},"features")
        check(bridge.usable(r) or not found,"non-successful image entered graph")
        observations+=found
        local[fid]=found
        typed[fid]={(fid+"."+str(e["subject_id"]),fid+"."+str(e["object_id"]),e["predicate"])
                    for e in r["edges"]if e["predicate"]in bridge.PARENTS}
        edges[fid]={(x,y)for x,y,_ in typed[fid]}
        by_id.update({fid+"."+str(x["id"]):x for x in r["nodes"]})
        scene=frame["scene_id"]
        images.append(dict(condition=k,scene=scene,setting=gold[scene+".room"]["features"]["name"],frame=fid,
            outcome=r["outcome"],nodes=len(r["nodes"]),edges=len(r["edges"]),characters=len(r["text"] or ""),
            events=len(found),conflicts=issues.get("multiple_parents",0)))
    known=read(REFERENCE)["summary"].get(k) if compare_earlier else None
    if known:
        check(known["events"]==len(observations) and known["outcomes"]==Counter(x["outcome"]for x in images),
              "earlier image summary "+k)
    output=[]
    if not caption:
        events={e["event_id"]:e for e in observations}
        lookup={e["entity_id"]:e for e in observations}
        check(len(events)==len(lookup)==len(observations),"reused observation")
        matches=detection(frames.values(),observations,truth,"K3")["units"]
        results=unique(matches,"unit_id")
        for f,frame in sorted(frames.items()):
            for e in per[f]:
                output.append(one(k,frame,e,results[unit(e),],events,gold,lookup,by_id,local[f],edges[f],typed[f]))
        check(len(output)==194,"missing item")
        for item in output:
            check(item["route"]<=item["parent_box"]<=item["position"] and
                  item["typed_link"]<=item["parent_box"] and item["named_link"]<=item["named"],
                  "invalid metric subset")
            check(item["parent_box"]<=item["available_pair"]<=item["position"]<=item["child_candidate"]
                  and item["reverse"]<=item["available_pair"]<=item["raw_pair"]<=item["parent_candidate"]
                  and item["parent_box"]<=item["raw_forward"]<=item["raw_pair"]
                  and item["reverse"]<=item["raw_reverse"]<=item["raw_pair"]
                  and item["reverse_predicate"]<=item["raw_reverse"],"pair stages")
            if item["two_steps"]!="-":
                check(item["route"]<=item["two_steps"]<=item["parent_box"],"two-step subset")
        if known:
            check(known["boxes"]==dict(positive_units=194,position=sum(t["position"]for t in output),
                    named=sum(t["named"]for t in output)),"previous item scores "+k)
    def summarize(part):
        if caption:
            return {name:"-" for name in ("items","two_possible",*SCORES)}
        total=dict(items=len(part),two_possible=sum(r["steps"]>=2 for r in part))
        return dict(**total,**{name:sum(int(x[name])for x in part if x[name]!="-")for name in SCORES})
    for image in images:
        for v in output:
            if v["scene"]==image["scene"]:
                v["outcome"]=image["outcome"]
                if v["outcome"]!="ok":
                    check(v["stage"]=="missing_item","unavailable output")
                    v["stage"]=v["outcome"]
        image.update(summarize([x for x in output if x["scene"]==image["scene"]]))
    states=Counter(r["outcome"] for r in images)
    total=dict(condition=k,images=len(images),ok=states["ok"],truncated=states["truncated"],invalid=states["invalid"],
               upstream=states["upstream_failed"],with_objects=sum(bool(x["nodes"])for x in images),
               with_links=sum(bool(x["edges"])for x in images),
               **{key:sum(x[key]for x in images)for key in ("nodes","edges","events","conflicts")},
               **summarize(output))
    return total,images,output,list(sensitivity(k,local,edges,gold,output))if output else []


def pair_changes(scores,a,b):
    left=scores[a][2]
    right=scores[b][2]
    for key in SCORES:
        c=Counter()
        scenes=defaultdict(int)
        for x,y in zip(left,right,strict=True):
            check((x["unit"],x["frame"])==(y["unit"],y["frame"]),"unpaired")
            if x[key]=="-":
                check(y[key]=="-","score eligibility")
                continue
            c[x[key],y[key]]+=1
            scenes[x["scene"]]+=y[key]-x[key]
        yield dict(left=a,right=b,metric=key,items=sum(c.values()),both=c[1,1],
                  gain=c[0,1],loss=c[1,0],neither=c[0,0],delta=c[0,1]-c[1,0],
                  scenes=len(scenes),scene_gain=sum(v>0 for v in scenes.values()),
                  scene_loss=sum(v<0 for v in scenes.values()))


def compute(predictions,gold,methods=METHODS,*,compare_earlier=True):
    items=verify_rows(predictions,methods)
    labels=check_gold(gold)
    results={k:method(k,items,labels,gold["truth"],compare_earlier=compare_earlier) for k in methods}
    pairs=[(x,y) for i,x in enumerate(methods) if x in SPATIAL for y in methods[i+1:] if y in SPATIAL]
    return {"methods.tsv":tsv([o[0]for o in results.values()]),
            "scenes.tsv":tsv([r for o in results.values() for r in o[1]]),
            "items.tsv.gz":tsv([r for o in results.values() for r in o[2]]),
            "sensitivity.tsv":tsv([r for o in results.values()for r in o[3]]),
            "changes.tsv":tsv([r for a,b in pairs for r in pair_changes(results,a,b)])}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",action="store_true",help="compare released snapshot and registered storyboard")
    p.add_argument("--original",action="store_true",help="use original completed pilot")
    p.add_argument("--save",action="store_true")
    opts=p.parse_args()
    check(not opts.original or opts.runs,"--original requires --runs")
    if opts.runs:
        files={LABELS.name:packed(annotations(),True),DATA.name:selected(EX/"runs"/RUN if opts.original else FROZEN)}
        write_or_verify(DIR,files,opts.save)
    write_or_verify(DIR,compute(list(rows(DATA)),read(LABELS)),opts.save)


if __name__=="__main__":
    main()
