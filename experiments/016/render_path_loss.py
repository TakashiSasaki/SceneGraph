"""Ground-truth reachability on archived detections. No answer creation or model calls."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import render_search as s
from render_search import HERE,QUERIES,sha,digest,packed,stream_rows,read,stored,require


def candidates(q,frames,mapping):
    at=q["at_ms"]
    valid={fid:f for fid,f in frames.items() if f["time"]<=at}
    if q["task"]=="last":
        final=max(f["time"] for f in valid.values() if q["object"] in f["boxes"])
        valid={fid:f for fid,f in valid.items() if f["time"]==final}
    else:
        valid={fid:f for fid,f in valid.items() if at-f["time"]<=700}
    for fid,f in valid.items():
        idx=set(mapping[fid].values())
        for row in q["paths"]:
            item=row["item"]
            if item not in f["boxes"]:
                continue
            path=[]
            seen=set()
            while item:
                require(item not in seen,"cyclic truth")
                seen.add(item)
                path.insert(0,item)
                item=f["inv"][item]["parent"]
            found=[k in idx for k in path]
            visible=[k in f["boxes"] for k in path]
            missing=[f["inv"][k]["category"] for k in path[:-1] if k not in idx]
            yield dict(fid=fid,time=f["time"],path=path,visible=visible,matched=found,missing=missing)


def assess(q,frames,mapping):
    choices=list(candidates(q,frames,mapping))
    eligible=[c for c in choices if c["matched"][-1]]
    if not choices:
        reason="invisible"
    elif not eligible:
        reason="item_missed"
    elif any(not c["missing"] for c in eligible):
        reason="complete"
    elif any(all(c["matched"][1:]) and c["missing"]==["room"] for c in eligible):
        reason="room_only"
    elif not any(all(c["visible"]) for c in eligible):
        reason="hidden_ancestor"
    else:
        reason="other_ancestor"
    return dict(query=q["query_id"],task=q["task"],reason=reason,choices=choices)


def run(stem):
    folder=HERE/".local"/stem
    info=read(HERE/"measurements"/(stem+".json"))
    require(sha(QUERIES/"script_answers.jsonl")==info["truth"] and
            sha(folder/"assessments.jsonl")==info["details"],"different input")
    relevant={(x["id"],x["condition"]):x for x in stream_rows(folder/"assessments.jsonl")
              if x["form"]=="queries" and x["level"]==4 and "item_1" in x}
    qs={q["query_id"]:q for q in stream_rows(QUERIES/"script_answers.jsonl")}
    out=defaultdict(Counter)
    detail=[]
    plan=read(folder/"plan.json")
    require(s.spec(plan["conditions"],plan["scope"])==plan and
            sha(folder/"plan.json")==read(folder/"complete.json")["plan"],"plan")
    for clip,cond,prompts in s.batches(plan):
        frames=s.reference(clip)
        require(digest(frames)==info["frames"][clip],"labels")
        graph=s.graph(clip,cond)
        mapping={r["frame_id"]:s.correspondence(r,frames[r["frame_id"]]) for r in graph}
        rank_path=folder/(clip+"_"+cond+".jsonl")
        require(sha(rank_path)==read(folder/"complete.json")["files"][rank_path.name] and
                {r["graph"] for r in stream_rows(rank_path)}=={digest(graph)},"graph")
        for form,q in prompts:
            if form!="queries":
                continue
            base=relevant.pop((q["query_id"],cond),None)
            if base is None:
                continue
            row=assess(qs[q["query_id"]],frames,mapping)
            reason=row["reason"]
            require(not base["exact_3"] or reason=="complete","impossible path success")
            require(not base["when_3"] or reason not in ("item_missed","invisible"),"impossible item success")
            scene=(int(clip[1:])-1)//3+1
            for key in [cond,cond+"/scene"+str(scene),cond+"/"+row["task"]]:
                out[key][reason]+=1
                out[key]["n"]+=1
            detail.append(dict(clip=clip,method=cond,**row))
    require(not relevant and len(detail)==5*len(plan["conditions"])*len(plan["clips"]),"missing data")
    blob=b"".join(packed(d)+b"\n" for d in detail)
    stored(folder/"path_loss.jsonl",blob)
    report=dict(scope="Single frame, fixed geometry, scripted physical ancestry and last visible pixel.",
        source=sha(HERE/"measurements"/(stem+".json")),code=sha(Path(__file__)),details=digest(blob),counts=out)
    stored(HERE/"measurements"/("loss-"+stem+".json"),packed(report)+b"\n")
    for k,m in out.items():
        if "/" not in k or k.startswith("R2-low/scene"):
            print(k,dict(m))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name",choices=["search3d-d-v1","search3d-all-d-v1"])
    run(p.parse_args().name)
