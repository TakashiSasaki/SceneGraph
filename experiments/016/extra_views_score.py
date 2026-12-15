"""Count each simulated item once per physical state; keep supplementary capture separate."""
from collections import defaultdict,Counter
from pathlib import Path
import argparse
import sys
import numpy as np
from PIL import Image
from extra_views import GROUPS,DATA,PARENT,HERE,require,supplemental,sha,read,digest,write,packed
from find_history import load_run
sys.path.insert(0,str(HERE/"render3d_eval"))
from reference import inventory,pixel_stats
from scoring import assignment


def frames(scope):
    for cid in (["r16","r17","r18"] if scope=="warehouse" else ["r16","r17","r18","r22","r23","r24"]):
        for phase in ([2] if scope=="warehouse" else [0,2]):
            folder=DATA/("overhead-v1" if phase==2 and cid<"r19" else "second-pass-v1")
            meta=read(folder/"plan.json")
            require(read(folder/"complete.json")["plan"]==sha(folder/"plan.json"),"new capturing setup")
            first=[(PARENT,f"{cid}_{2*phase+i:08d}") for i in (0,1)]
            added=[(folder,f["id"]) for f in meta["frames"] if f["phase"]==phase and f["clip_id"]==cid]
            require(len(added)==(6 if cid<"r19" else 3),"incomplete extra scan")
            comparison=read(PARENT/(first[0][1]+".json"))
            context=[]
            for root,key in first+added:
                frame=read(root/(key+".receipt.json"))
                spec=read(root/(key+".json"))
                require(sha(root/(key+".json"))==frame["spec"] and sha(root/(key+".png"))==frame["sha256"]
                     and sha(root/(key+".mask.png"))==frame["mask"] and frame["phase"]==phase
                     and frame["clip_id"]==cid and all(spec[k]==comparison[k] for k in
                         ("inventory","parts","lights","seed","scene","phase","variant")),
                     "scene changed")
                with Image.open(root/(key+".mask.png")) as im:
                    stats=pixel_stats(np.asarray(im),inventory(spec))
                require(all(stats[v["id"]]["pixels"]==v["pixels"] and stats[v["id"]]["rect"]==v["bbox"]
                            for v in frame["visible"]),"changed mask")
                context.append((root!=PARENT,frame,stats))
            require(context[1][1]["t_ms"]<context[2][1]["t_ms"],"ambiguous time")
            yield cid,phase,context


def compare(context,source):
    found=defaultdict(list)
    issue=[]
    for extra,frame,stats in context:
        row=source.get(frame["frame_id"])
        visible=[s for s in stats.values() if s["pixels"]>0]
        if source:
            require(row and row["sha256"]==frame["sha256"] and row["t_ms"]==frame["t_ms"],"wrong predictions")
            nodes=list(row["nodes"].values())
            if row["outcome"]!="ok":
                issue.append(dict(frame=frame["frame_id"],outcome=row["outcome"]))
            geometric=assignment(nodes,visible)
            named=assignment(nodes,visible,require_category=True)
        else:
            geometric=named={}
        for v in visible:
            if v["role"]=="item":
                found[v["id"]].append(dict(frame=frame["frame_id"],pixels=v["pixels"],extra=extra,
                    position=geometric.get(v["id"],{}).get("id"),category=named.get(v["id"],{}).get("id")))
    items=[]
    for oid,v in context[0][2].items():
        if v["role"]!="item":
            continue
        observations=found[oid]
        metrics={}
        for key in ("pixels","position","category") if source else ("pixels",):
            before=any(x[key] and not x["extra"] for x in observations)
            after=any(x[key] and x["extra"] for x in observations)
            metrics[key]=dict(before=before,extra=after,union=before or after,new=after and not before)
        items.append(dict(id=oid,category=v["category"],parent=v["parent"],metrics=metrics,observations=observations))
    return dict(failed_frames=issue,items=items)


def measure(scope,conditions):
    aggregates=defaultdict(Counter)
    reports=[]
    histories={}
    for clip,phase,context in frames(scope):
        for condition in ["visibility",*conditions]:
            src={}
            if condition!="visibility":
                for folder in ("render-pilot-v1" if clip=="r22" else "render-v1","extra-views-v1"):
                    key=(clip,condition,folder)
                    if key not in histories:
                        histories[key]=load_run(folder,condition,clip)
                    for r in histories[key]:
                        require(r["frame_id"] not in src,"duplicate frame")
                        src[r["frame_id"]]=r
            result=compare(context,src)
            reports.append(dict(clip=clip,phase=phase,condition=condition,**result))
            label=("warehouse" if clip<"r19" else "nested")+"/T"+str(phase)+"/"+condition
            out=aggregates[label]
            out["items"]+=len(result["items"])
            out["failed"]+=len(result["failed_frames"])
            for item in result["items"]:
                for metric,s in item["metrics"].items():
                    for k,value in s.items():
                        out[metric+"_"+k]+=int(value)
    return dict(scope=scope,conditions=conditions,totals=aggregates,details=reports,
                code={f.name:sha(f) for f in [Path(__file__),HERE/"find_history.py",HERE/"extra_views.py",
                      HERE/"render3d_eval/reference.py",HERE/"render3d_eval/scoring.py"]})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("scope",choices=["warehouse","all"])
    p.add_argument("conditions",nargs="*")
    a=p.parse_args()
    require(len(a.conditions)==len(set(a.conditions)) and all(k.startswith(("R1-","R2-","R3-","R4-","R6-"))
            for k in a.conditions),"unrecognized condition")
    result=measure(a.scope,a.conditions)
    for k,r in result["totals"].items():
        print(k,r["items"],r["pixels_before"],r["pixels_union"],r["position_before"],r["position_union"],
              r["category_before"],r["category_union"] if a.conditions else None)
    dest=HERE/"measurements"/("extra-views-"+a.scope+"-"+digest(a.conditions)[:8]+".json")
    raw=packed(result)+b"\n"
    if not dest.exists():
        write(dest,raw)
    require(dest.read_bytes()==raw,"different analysis")
    print(dest)
