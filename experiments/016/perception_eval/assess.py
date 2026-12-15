"""Evaluate temporal events and Japanese last-action queries only after frozen predictions."""
import argparse
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import linear_sum_assignment

from action import HERE,MEDIA,read,sha,digest,stream_rows,packed,replay
TRUTH=MEDIA/".local/reference.jsonl"
NAMES={46:"in",53:"out",38:"pretend"}
ITEMS={"book":"本","bottle":"ボトル","bag":"かばん","pen":"ペン"}
VERBS={"in":"入れた","out":"取り出した","pretend":"入れるふり"}
ROOTS={"box":"箱","bag":"かばん"}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def refs():
    require(sha(TRUTH)==read(MEDIA/"sampling.json")["reference"],"changed annotation")
    out=list(stream_rows(TRUTH))
    from alignment import verify
    records=verify()
    require({x["video"] for x in out}==records.keys() and len(out)==len(records),"clip mismatch")
    for x in out:
        require(records[x["video"]]["public"]==x["metadata"]["num_frames"],"frame count "+x["video"])
    return out


def gold(x):
    tracks={o["id"]:o for o in x["object_tracking"]}
    seq=[]
    for a in x["action_localisation"]:
        ids=a["parent_objects"]
        if a["label_id"] not in NAMES or len(ids)!=2 or any(i not in tracks for i in ids):
            continue
        loc,container=(tracks[i] for i in ids)
        if loc["label"] not in ITEMS or container["label"] not in ROOTS or ids[0]==ids[1]:
            continue
        start,end=a["frame_ids"]
        require(0<=start<=end<x["metadata"]["num_frames"],"interval")
        boxes=dict(zip(container["frame_ids"],container["bounding_boxes"],strict=True))
        seq.append(dict(key=x["video"]+"/"+str(a["id"]),item=loc["label"],container=container["label"],
                        objects=ids,action=NAMES[a["label_id"]],start=start,end=end,boxes=boxes))
    return sorted(seq,key=lambda x:(x["end"],x["start"],x["key"]))


def compiled(rows):
    answers=[]
    for r in rows:
        require(r["status"]=="ok" or not r["events"],"events despite failure")
        for i,e in enumerate(r["events"]):
            answers.append(dict(key=r["task"]+"/"+str(i),frame=e["evidence"]["frame"],**e))
    return sorted(answers,key=lambda z:(z["frame"],z["key"]))


def agrees(g,p,margin,action=True):
    return (g["item"]==p["item"] and g["container"]==p["container"] and
            (not action or g["action"]==p["action"]) and g["start"]-margin<=p["frame"]<=g["end"]+margin)


def locate(g,p):
    b=g["boxes"].get(p["frame"])
    if not b:
        return None
    return b[0]<=p["x"]/1000<=b[2] and b[1]<=p["y"]/1000<=b[3]


def assign(gs,ps,margin=0,direction=True):
    if not gs or not ps:
        return {}
    score=np.zeros((len(gs),len(ps)))
    # Favour more matches, then the smaller total distance to the labelled midpoints.
    bonus=(max(g["end"] for g in gs)+margin+1)*(len(gs)+1)
    for i,g in enumerate(gs):
        for j,p in enumerate(ps):
            if agrees(g,p,margin,direction):
                score[i,j]=bonus-abs(p["frame"]-(g["start"]+g["end"])/2)
    rows,cols=linear_sum_assignment(score,maximize=True)
    return {i:j for i,j in zip(rows.tolist(),cols.tolist(),strict=True) if score[i,j]>0}


def lookup(clip,item,gs,ps):
    actual=[g for g in gs if g["item"]==item and g["action"]!="pretend"]
    preds=[p for p in ps if p["item"]==item and p["action"]!="pretend"]
    last=actual[-1] if actual else None
    p=preds[-1] if preds else None
    matched=bool(last and p and agrees(last,p,0))
    where=locate(last,p) if matched else None
    ev=p["evidence"] if p else None
    return dict(clip=clip,item=item,question=ITEMS[item]+"の最後の出し入れは、いつ、どの種類の入れ物で、どちら向きだったか。",
                relevant=int(last is not None),answered=int(bool(p)),hit=int(matched),position_known=int(where is not None),
                position_hit=int(where is True),no_reference_hint=int(not last and bool(p)),
                missed_removal=int(bool(last and last["action"]=="out" and p and p["action"]=="in")),
                latest=last["key"] if last else None,proposal=p["key"] if p else None,
                at_us=ev["t_us"] if p else None,frame_id=ev["id"] if p else None,
                action=VERBS[p["action"]] if p else None,container=ROOTS[p["container"]] if p else None,
                center=[p["x"],p["y"]] if p else None,
                ties_at_end=sum(x["frame"]==p["frame"] for x in preds) if p else 0)


def evaluate(condition,outputs,references):
    source=defaultdict(list)
    for r in outputs:
        if r["condition"]==condition:
            source[r["clip"]].append(r)
    require(source.keys()=={x["video"] for x in references},"wrong cohorts")
    matches,lookup_rows,presentations=[],[],[]
    for x in references:
        clip=x["video"]
        units=source[clip]
        require([r["start"] for r in units]==list(range(0,x["metadata"]["num_frames"],90)),"ranges")
        gs=gold(x)
        ps=compiled(units)
        strict,relaxed=assign(gs,ps),assign(gs,ps,15)
        # Fix the strict matches first. Count different actions only among unused events.
        gleft=[i for i in range(len(gs)) if i not in strict]
        pleft=[i for i in range(len(ps)) if i not in strict.values()]
        extra=assign([gs[i] for i in gleft],[ps[i] for i in pleft],0,False)
        other={gleft[i]:pleft[j] for i,j in extra.items()}
        for i,g in enumerate(gs):
            p=ps[strict[i]] if i in strict else None
            hit=locate(g,p) if p else None
            matches.append(dict(condition=condition,clip=clip,**{k:v for k,v in g.items() if k!="boxes"},
                                matched=int(p is not None),at_15=int(i in relaxed),position_known=int(hit is not None),
                                position_hit=int(hit is True),answer=p["key"] if p else None,
                                matched_frame=p["frame"] if p else None,mismatch=ps[other[i]]["action"] if i in other else None,
                                wrong_example=ps[other[i]]["key"] if i in other else None))
        inv={j:gs[i]["key"] for i,j in strict.items()}
        for j,p in enumerate(ps):
            presentations.append(dict(condition=condition,clip=clip,gold=inv.get(j),**p))
        lookup_rows.extend(dict(condition=condition,**lookup(clip,item,gs,ps)) for item in ITEMS)
    return matches,lookup_rows,presentations


def counts(rows,*keys):
    return {k:sum(row[k] for row in rows) for k in keys}


def collect(arms,outputs,gt):
    events,answers,presented=[],[],[]
    contrasts=[]
    summary={}
    for arm in arms:
        m,q,p=evaluate(arm,outputs,gt)
        events.extend(m)
        answers.extend(q)
        presented.extend(p)
        result=dict(status=Counter(r["status"] for r in outputs if r["condition"]==arm),
                    labels=len(m),presentations=len(p),unmatched=len(p)-sum(x["matched"] for x in m),
                    events=counts(m,"matched","at_15","position_known","position_hit"),
                    queries=len(q),search=counts(q,"relevant","answered","hit","position_known","position_hit",
                                              "no_reference_hint","missed_removal"),
                    by_action={},confusion=Counter(x["action"]+"->"+x["mismatch"] for x in m if x["mismatch"]))
        for act in NAMES.values():
            group=[x for x in m if x["action"]==act]
            result["by_action"][act]=dict(labels=len(group),**counts(group,"matched","at_15","position_known","position_hit"))
        summary[arm]=result
    for a,b in [("Q","G"),("Q","QD"),("G","GD"),("QD","GD")]:
        if a not in arms or b not in arms:
            continue
        for key,metric,records in [("events","matched",events),("last","hit",answers)]:
            left=[r for r in records if r["condition"]==a]
            right=[r for r in records if r["condition"]==b]
            for x,y in zip(left,right,strict=True):
                if key=="last" and not x["relevant"]:
                    continue
                ident=x.get("key") or x["clip"]+"/"+x["item"]
                require(ident==(y.get("key") or y["clip"]+"/"+y["item"]),"unpaired")
                contrasts.append(dict(a=a,b=b,metric=key,unit=ident,left=x[metric],right=y[metric],change=y[metric]-x[metric]))
    return dict(summary=summary,paired=Counter(f'{x["a"]}/{x["b"]}/{x["metric"]}/{x["change"]:+d}' for x in contrasts)),{
        "events":events,"last":answers,"presented":presented,"paired":contrasts}


def main(both,save):
    source=[]
    stages=["solo","augmented"] if both else ["solo"]
    stamps={}
    for s in stages:
        archive=HERE/"predictions"/s
        path=archive/"events.jsonl"
        manifest=read(archive/"receipt.json")
        require(manifest["hashes"][path.name]==sha(path),"unverified events")
        require(manifest["job"]==digest(read(HERE/"registration"/s/"config.json")),"different inputs")
        stamps[s]=sha(archive/"receipt.json")
        source.extend(stream_rows(path))
    summary,recs=collect(["Q","G","QD","GD"] if both else ["Q","G"],source,refs())
    files={name+".jsonl":b"".join(packed(v)+b"\n" for v in values) for name,values in recs.items()}
    receipt=dict(**summary,sources=stamps,script=sha(Path(__file__)),reference=sha(TRUTH),scipy=scipy.__version__,
                 alignment=sha(MEDIA/"alignment.json"),verifier=sha(MEDIA/"alignment.py"),
                 hashes={k:digest(v) for k,v in files.items()})
    files["summary.json"]=packed(receipt)+b"\n"
    replay.store(files,HERE/"assessment"/("all" if both else "solo"),save)
    print(digest(files["summary.json"]),[(k,v["events"],v["search"]) for k,v in summary["summary"].items()])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("scope",choices=["solo","all"])
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    main(a.scope=="all",a.save)
