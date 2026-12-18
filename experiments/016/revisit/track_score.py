"""Score the saved tracks without feeding inventory, masks or reference identities back to the tracker."""
from collections import defaultdict, Counter
import argparse
import gzip
import json
from pathlib import Path

from track_infer import (TABLES, PROOF, PRED, OUT, DESIGN, MODES, tracker, check_plan, require,
                         digest, sha, read, packed, encode, save_or_verify)


def rows(path):
    with gzip.open(path,"rb") as f:
        for line in f:
            require(line.endswith(b"\n"),"short record")
            yield json.loads(line)


def references():
    plan=check_plan()
    proof=read(PROOF)
    require(proof["plan"]==sha(DESIGN) and proof["trajectories"]==sha(PRED)
            and proof["code"]==sha(Path(__file__).with_name("track_infer.py"))
            and proof["detector_proof"]==sha(TABLES/"proof.json"), "unverified track archive")
    original=read(TABLES/"proof.json")
    path=TABLES/"objects.jsonl.gz"
    require(original["tables"][path.name]==sha(path), "stale matches")
    refs={}
    for row in rows(path):
        name=row["task"]
        require(name not in refs and name.split("/")[1]==row["meta"]["id"], "bad object record")
        refs[name]=row
    require(len(refs)==640, "incomplete static matches")
    return plan,refs


def index(task, refs, seq, sol, field):
    """Link each assigned event to its physical ID and index trajectories by image."""
    d=task["detector"]
    frames=[refs[d+"/"+f] for f in seq]
    require(all(f["meta"]["clip_id"]==task["clip"] for f in frames), "clip mismatch")
    assignment={}
    by_time=defaultdict(dict)
    selected={}
    meta={}
    for f in frames:
        m=f["meta"]
        fid=m["frame_id"]
        require(fid not in meta, "duplicate photo")
        meta[fid]=m
        selected[m["visit"],m["view"]]=f
        for key,g in f["objects"].items():
            node=g[field+"_node"]
            if node is None:
                continue
            uid=fid+"."+node
            require(uid not in assignment and uid in sol["tracks"] and g["pixels"]>0, "bad endpoint")
            assignment[uid]=key
    for uid,tid in sol["tracks"].items():
        fid,_=uid.rsplit(".",1)
        require(fid in meta and tid not in by_time[fid],"same predicted ID in one photo twice")
        by_time[fid][tid]=uid
    require(len(meta)==len(selected)==len(seq), "duplicate view")
    return selected,assignment,by_time


def identity(a,b,k,l,field,sol,assignment,by_time):
    old,new=a["objects"][k],b["objects"][l]
    x,y=a["meta"]["frame_id"],b["meta"]["frame_id"]
    visible=bool(old["pixels"] and new["pixels"])
    first=x+"."+old[field+"_node"] if old[field] else None
    last=y+"."+new[field+"_node"] if new[field] else None
    source=sol["tracks"][first] if first else None
    candidate=by_time.get(y,{}).get(source)
    connected=bool(last and last==candidate)
    status=("unseen" if not visible else "no_start" if not first else "no_link" if not candidate
            else "replacement" if connected and k!=l else "correct" if connected
            else "unassigned" if candidate not in assignment else "wrong")
    require(not visible or not connected or assignment[candidate]==l, "wrong link target")
    return dict(source=first,target=last,actual=candidate,actual_id=assignment.get(candidate),status=status,
                both=bool(first and last))


def metrics(e):
    z=Counter(total=1)
    z[e["status"]]+=1
    if e["status"]!="unseen":
        z.update(visible=1,start=int(e["source"] is not None),end=int(e["target"] is not None),
                 both=int(e["both"]),linked=int(e["actual"] is not None))
    return z


def targets(s,view,field):
    """Pairs are always between the same camera types, even if tracking used both."""
    visits=[v for v,w in s if w==view]
    require(visits in (["baseline","repeat","item"],["baseline","repeat","group"],
                       ["baseline","repeat","removed","new"]),"missing visit")
    for early,late in zip(visits,visits[1:]):
        a,b=s[early,view],s[late,view]
        for key,g in a["objects"].items():
            if g["role"] not in ("item","container") or key not in b["objects"]:
                continue
            change="fixed"
            if key in b["meta"]["changed"]:
                change="moved_same" if g["parent"]==b["objects"][key]["parent"] else "moved_parent"
            yield a,b,key,key,late,change
    if "new" in visits:
        a,b=s["repeat",view],s["new",view]
        require("focus" not in s["removed",view]["objects"] and
                a["objects"]["focus"]["category"]==b["objects"]["replacement"]["category"],
                "not a same-type replacement")
        yield a,b,"focus","replacement","repeat_to_new","different_id"
    # Count true reappearances that can be lost by cutting a gap.
    a,b=s["baseline",view],s[visits[2],view]
    middle=[f for (v,w),f in s.items() if v=="repeat"]
    for key,g in a["objects"].items():
        if (g["role"] not in ("item","container") or key not in b["objects"] or
                any(f["objects"][key][field] for f in middle)):
            continue
        visible=any(f["objects"][key]["pixels"] for f in middle)
        yield a,b,key,key,"gap","missed" if visible else "not_visible"


def score_task(plan,refs,sol):
    task=sol["task"]
    stream=task["stream"]
    seq=plan["selections"][task["clip"]][stream]
    for field in ("pos","typed"):
        selected,assigned,by_time=index(task,refs,seq,sol,field)
        for view in {"all":(0,1),"wide":(0,),"close":(1,)}[stream]:
            for a,b,k,l,visit,action in targets(selected,view,field):
                e=identity(a,b,k,l,field,sol,assigned,by_time)
                yield dict(first=a["meta"]["id"],last=b["meta"]["id"],role=a["objects"][k]["role"],
                           scene=str(a["meta"]["scene"]+1),view=("wide","close")[view],visit=visit,
                           action=action,method=field,old=k,new=l,**e)


COLS=("detector","stream","mode","method","view","visit","action","scene","role")
COUNTS=("total","unseen","visible","start","end","both","linked","correct","replacement","wrong",
        "unassigned","no_start","no_link")


def tabulate(agg):
    lines=["\t".join(COLS+COUNTS)]
    for key,z in sorted(agg.items()):
        require(z["total"]==z["unseen"]+z["visible"] and z["visible"]==z["no_start"]+z["no_link"]+z["linked"]
                and z["linked"]==z["correct"]+z["replacement"]+z["wrong"]+z["unassigned"]
                and z["both"]>=z["correct"]+z["replacement"],"bad counts "+str(key))
        lines.append("\t".join([*key,*(str(z[k]) for k in COUNTS)]))
    return ("\n".join(lines)+"\n").encode("utf8")


def run(save):
    plan,refs=references()
    agg=defaultdict(Counter)
    full=[]
    fixed={}
    for task,sol in zip(plan["tasks"],rows(PRED),strict=True):
        require(task==sol["task"],"task order mismatch")
        pairs=list(score_task(plan,refs,sol))
        keys=[[p[k] for k in ("first","last","old","new","method","source","target","both")] for p in pairs]
        seed=(task["clip"],task["detector"],task["stream"])
        require(fixed.setdefault(seed,keys)==keys,"different denominator across methods")
        for p in pairs:
            group=(task["detector"],task["stream"],task["mode"],p["method"])
            val=metrics(p)
            for view,scene,role in (("all","all","all"),(p["view"],"all","all"),("all",p["scene"],"all"),
                                     ("all","all",p["role"])):
                agg[(*group,view,p["visit"],p["action"],scene,role)].update(val)
        full.append(dict(task=task,comparisons=pairs))
    for c in tracker.CONDITIONS:
        for stream,count in (("all",16),("wide",8),("close",8)):
            for m in MODES:
                for method in ("pos","typed"):
                    z=agg[c,stream,m,method,"all","repeat_to_new","different_id","all","all"]
                    require(z["total"]==count and not z["correct"],"missing replacement")
    payloads={"pairs.jsonl.gz":encode(full),"comparisons.tsv":tabulate(agg)}
    proof=dict(script=sha(Path(__file__)),predictions=sha(PROOF),tasks=len(full),
               pairs=sum(len(r["comparisons"]) for r in full),
               fields={name:digest(raw) for name,raw in payloads.items()})
    for name,raw in payloads.items():
        save_or_verify(OUT/name,raw,save)
    save_or_verify(OUT/"receipt.json",packed(proof)+b"\n",save)
    print(len(full),proof["pairs"],digest(proof))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    run(parser.parse_args().save)
