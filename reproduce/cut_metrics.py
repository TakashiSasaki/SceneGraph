"""Compare time-restricted replay with an offline prefix on fixed questions. No inference."""
import argparse
from collections import Counter
import json
from pathlib import Path

import k2_pairs as data
from tum_lookup import check,grouped,unique,tsv,write_or_verify,sha

EX=data.EX
BASE=EX/"k2_deadline"
DEST=data.DEST.parent/"deadlines"
BOX="ego_7115c084e3af"
FIRST=("freiburg1_desk","freiburg1_desk2",BOX)
OLD={(2,"causal"):"causal-v1",(2,"control"):"prefix-v1",(4,"causal"):"box-v1"}
METHODS=("lexical","e5","siglip","fusion")
AXES=("condition","level","ranker","question")
CONDITIONS=("R2-D","R2-geo")
LEVELS=("I2","I4")
DASH="-"


def case(clip,cut,variant):
    prior=OLD.get((cut,variant)) if clip==BOX else None
    name=prior or "cut-"+clip.replace("_","-")+"-"+str(cut)+"-"+variant
    folder=EX/"k2_rank" if prior else BASE
    return folder/"reports"/name,folder/".local/runs"/name


def plan():
    inputs=unique(data.stream(BASE/"plan/inputs.jsonl.gz"),"frame_id")
    picks=unique(data.stream(BASE/"plan/selection.jsonl.gz"),"clip","quarter")
    frames={k[0]:v for k,v in inputs.items()}
    sched=data.read(BASE/"plan","schedule.tsv")
    check(len(inputs)==2289 and len(picks)==len(sched)==56,"schedule scope")
    items=unique(sched,"clip","quarter")
    for (cid,cut),s in picks.items():
        r=items[cid,str(cut)]
        common,only,bonus=[set(s[k])for k in ("in_both","offline_only","prefix_only")]
        check(not(common&only or common&bonus or only&bonus) and
              (len(common),len(only),len(bonus),s["limit"])==tuple(int(r[k])for k in ("shared","lost","added","at_ms")),
              "unmatched retained sets")
        qs=unique(s["queries"],"query_id")
        check(len(qs)==10 and all(q["at_ms"]==s["limit"]and q["segment"]==cid for q in qs.values()),"question scope")
        check(all(frames[f]["clip_id"]==cid and frames[f]["dataset"]==r["dataset"] and
                  frames[f]["t_ms"]<=s["limit"] for f in common|only|bonus),"future data")
        check(cut!=4 or (not only and not bonus),"final controls must coincide")
        yield dict(dataset=r["dataset"],clip=cid,quarter=cut,at_ms=s["limit"],questions=qs,
                   control=common|only,causal=common|bonus,frames=frames)


def top(r,g,job,variant,m,name,*,conditions=CONDITIONS):
    clip,cut,at=job["clip"],job["quarter"],job["at_ms"]
    qid=r["id"].removesuffix("-prefix")
    q=job["questions"][qid,]
    check(q["text"]==r["query"]and r["id"]==qid+("-prefix"if cut!=4 else "") and
          r["at_ms"]==at and r["level"]in LEVELS and r["condition"]in conditions and
          r["clip"]==clip and r["pool"]==g["info"]["pool_sha256"],"different question")
    order=r["orders"][m]
    result=r["method"][m]
    regions=g["regions"]
    pool=set(range(len(regions)))
    check(len(order)==len(set(order))==result["returned"] and result["top"]==(order[0]if order else None) and
          (order==r["lexical"]and set(order)<=pool if m=="lexical"else set(order)==pool),"pool mismatch")
    primary=regions[order[0]] if order else {}
    temporal=r["level"]=="I4"
    check(temporal or r["native_state"]=="unsupported","I2 temporal scope")
    seen=primary.get("t_ms")
    if primary:
        check((primary["frame_id"],primary["event_id"],seen)==(result["frame"],result["event"],result["t_ms"])
              and 0<=seen<=at and 1<=result["tied"]<=len(order),"wrong event")
    route=primary["route"] if primary and temporal else {}
    if primary and temporal:
        check(result["has_parent"]==bool(route["path"]) and result["issues"]==route["issues"],"parent reporting")
    return dict(dataset=job["dataset"],clip=clip,quarter=cut,at_ms=at,variant=variant,trial=name,
        condition=r["condition"],level=r["level"],intent="last"if temporal else "find",ranker=m,question=qid,
        text=q["text"],frames=len(job[variant]),pool=len(regions),candidates=len(order),
        returned=int(bool(order)),tied=result["tied"],lexical_state=r["lexical_state"],
        literal=int(bool(r["lexical"])),lexical_top=int(result["lexical_top"]),
        name=primary["features"]["name"]if primary else DASH,frame=primary.get("frame_id",DASH),
        event=primary.get("event_id",DASH),seen_ms=seen if primary else DASH,age_ms=at-seen if primary else DASH,
        depth=len(route["path"])if route else DASH,
        path=json.dumps(route["path"],ensure_ascii=False,separators=(",",":"))if route else DASH,
        issues="|".join(route.get("issues",[]))or DASH,
        bbox=json.dumps(primary["bbox"],separators=(",",":"))if primary else DASH)


def load(job,variant):
    clip,cut=job["clip"],job["quarter"]
    path,_=case(clip,cut,variant)
    receipt=json.loads((path/"receipt.json").read_bytes())
    check(receipt["name"]==path.name and set(receipt["files"])=={"groups.jsonl.gz","observations.jsonl.gz",
           "plan.json.gz","ranks.jsonl.gz","registry.json","vectors.npz"} and
          all(sha((path/k).read_bytes())==h for k,h in receipt["files"].items()),"report fingerprint "+path.name)
    groups=unique([dict(condition=x["info"]["condition"],record=x)for x in data.stream(path/"groups.jsonl.gz")],
                  "condition")
    check(len(groups)==2,"condition count")
    for c in CONDITIONS:
        g=groups[c,]["record"]
        info=g["info"]
        frames=job["frames"]
        chosen=job[variant]
        check(info["clip"]==clip and info["at_ms"]==job["at_ms"] and info["question_count"]==10 and
              len(info["retained_frames"])==len(chosen)and set(info["retained_frames"])==chosen,"frame selection")
        check(all(a["frame_id"]in chosen and frames[a["frame_id"]]["t_ms"]==a["t_ms"]<=job["at_ms"]
                  and(a["previous_ms"]is None or a["previous_ms"]<=a["t_ms"]) and
                  all(v["frame_id"]in chosen and v["t_ms"]<=job["at_ms"]for v in a["route"]["links"])
                  for a in g["regions"]),"future or foreign observation")
    out=[top(r,groups[r["condition"],]["record"],job,variant,m,path.name)
         for r in data.stream(path/"ranks.jsonl.gz")for m in METHODS]
    check(len(unique(out,*AXES))==160,"missing or repeated rank")
    return out

def pair(job,a,b):
    check(a["variant"]=="control"and b["variant"]=="causal"and
          all(a[x]==b[x]for x in ("dataset","clip","quarter","at_ms","text","intent",*AXES)),
          "mismatched comparison")
    left,right=job["control"],job["causal"]
    both=a["returned"] and b["returned"]
    lost=a["returned"] and not b["returned"]
    gained=b["returned"] and not a["returned"]
    kind="both" if both else "control_only" if lost else "causal_only" if gained else "neither"
    first=bool(both and any(a[t]!=b[t] for t in ("event","bbox","name","frame")))
    same_frame=bool(both and a["frame"]==b["frame"])
    different=int(both and not same_frame)
    change=DASH
    if first:
        gone,new=a["frame"]not in right,b["frame"]not in left
        change=("removed_added"if new else "removed_shared")if gone else ("shared_added"if new else "shared_shared")
    if left==right:
        check(all(a[k]==b[k]for k in a if k not in ("trial","variant")),"different on identical inputs")
    return {**{k:a[k]for k in ("dataset","clip","quarter","at_ms","text","intent",*AXES)},
            "control":a["trial"],"causal":b["trial"],"sets_differ":int(left!=right),
            "shared":len(left&right),"omitted":len(left-right),"added":len(right-left),
            "outcome":kind,"transition":change,"before":a["event"],"after":b["event"],"changed":int(first),
            "frame_changed":different,"same_frame_other_box":int(first and same_frame),
            "delta_ms":b["seen_ms"]-a["seen_ms"]if both else DASH,
            "later":int(both and a["seen_ms"]<b["seen_ms"]),"earlier":int(both and a["seen_ms"]>b["seen_ms"]),
            "old_removed":int(a["returned"]and a["frame"]not in right),
            "from_added":int(b["returned"]and b["frame"]not in left),
            "both_shared_changed":int(first and a["frame"]in right and b["frame"]in left),
            "tie_either":int(a["tied"]>1 or b["tied"]>1),
            "changed_parent":int(both and a["level"]=="I4" and a["path"]!=b["path"]),
            "left_state":a["lexical_state"],"right_state":b["lexical_state"]}


def summary(rows,scope):
    keys=["condition","level","ranker"]
    if scope in ("dataset","clip"):
        keys=["dataset",*keys]
    if scope=="clip":
        keys=["clip",*keys]
    if scope=="time":
        keys=["quarter",*keys]
    for ids,part in sorted(grouped(rows,keys).items()):
        fields=dict(zip(keys,ids))
        n=Counter(a["outcome"]for a in part)
        changed=[x for x in part if x["changed"]]
        check(n["both"]>=len(changed)==sum(r["same_frame_other_box"]+r["frame_changed"] for r in part),"change total")
        moved=Counter(x["transition"]for x in changed)
        check(moved["shared_shared"]==sum(x["both_shared_changed"]for x in changed)
              and sum(moved[k]for k in ("shared_shared","removed_shared","shared_added","removed_added"))==len(changed),
              "incomplete transition count")
        yield {**fields,"questions":len(part),"cuts":len({(t["clip"],t["quarter"])for t in part}),
           "different_selections":sum(t["sets_differ"]for t in part),
           "both":n["both"],"control_only":n["control_only"],"causal_only":n["causal_only"],"neither":n["neither"],
           "changed_top":len(changed),
           **{k:sum(v[k]for v in changed) for k in ("frame_changed","same_frame_other_box","later","earlier",
                "old_removed","from_added","both_shared_changed","tie_either")},
           **{k:moved[k]for k in ("shared_added","removed_shared","removed_added")},
           "changed_parent":sum(t["changed_parent"]for t in part) if fields["level"]=="I4"else DASH,
           "parent_only":sum(t["changed_parent"]for t in part if not t["changed"]) if fields["level"]=="I4"else DASH}


def series(only=None):
    rows=[]
    paired=[]
    for job in plan():
        if only and only!=job["clip"]:
            continue
        primary=load(job,"causal")
        rows.extend(primary)
        if job["quarter"]==4:
            continue
        before=load(job,"control")
        rows.extend(before)
        by=unique(primary,*AXES)
        for key,obs in unique(before,*AXES).items():
            paired.append(pair(job,obs,by[key]))
    check(len(paired)==(480 if only else 6720) and len(rows)==(1120 if only else 15680),"cut counts")
    return rows,paired


def subset(first):
    if not first:
        return series()
    members=[series(k) for k in FIRST]
    return [v for a,_ in members for v in a],[v for _,b in members for v in b]


def tables(first=False):
    rows,paired=subset(first)
    stats=list(summary(paired,"all"))
    changed=sum(j["control"]!=j["causal"]for j in plan()if not first or j["clip"]in FIRST)
    n=9 if first else 42
    check((first or changed==38) and len(stats)==16 and
          all(r["questions"]==n*10 and r["cuts"]==n and r["different_selections"]==changed*10
              for r in stats),"balanced deadline comparisons")
    return {"ranks.tsv.gz":tsv(rows),"questions.tsv.gz":tsv(paired),"pooled.tsv":tsv(stats),
            "dataset.tsv":tsv(list(summary(paired,"dataset"))),"quarter.tsv":tsv(list(summary(paired,"time"))),
            "clip.tsv":tsv(list(summary(paired,"clip")))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--only",help="check one fully archived clip before the whole cohort is closed")
    p.add_argument("--first",action="store_true",help="use only the two initial desks and the earlier box")
    o=p.parse_args()
    if o.only:
        check(not o.first,"--first and --only are alternatives")
        check(not o.save,"no partial outputs")
        rows,pairs=series(o.only)
        print(o.only,len(rows),"ranks",len(pairs),"pairs")
        print(tsv(list(summary(pairs,"all"))).decode())
    else:
        write_or_verify(DEST/"first" if o.first else DEST,tables(o.first),o.save)
