"""Retrospective graph lookup of the same Japanese questions at I1-I4. Score only after freezing ranks."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import re
from find_history import locate,load_run,HERE,sha,read,digest,stream_rows
from sg_log import packed,write

DATA=HERE/".local/render3d-v2"
QUERIES=HERE/"render3d_queries"
SETS={"pilot":["r22"],"all":[f"r{i:02d}" for i in range(1,25)]}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def stored(path,data):
    if not path.exists():
        write(path,data)
    require(path.read_bytes()==data,"changed result: "+str(path))


def spec(conditions,scope):
    return dict(scope=scope,conditions=conditions,clips=SETS[scope],
                code={f:sha(HERE/f) for f in ["render_search.py","find_history.py"]},
                questions={k:sha(QUERIES/(k+".jsonl")) for k in ("queries","paraphrases")},
                mode="development; exact simulated clocks; I1-I4; no truth as input")


def graph(clip,condition):
    run="render-pilot-v1" if clip=="r22" else "render-v1"
    frames=load_run(run,condition,clip)
    require(len(frames)==6 and [s["t_ms"] for s in frames]==[0,700,60000,60700,120000,120700],"clock")
    return frames


def generate(clip,condition,qs):
    scenes=graph(clip,condition)
    index=digest(scenes)
    for form,q in qs:
        at=q["at_ms"]
        prefix=[s for s in scenes if s["t_ms"]<=at]
        for level in range(1,5):
            ans=locate(scenes,q["text"],at,level)
            require(ans==locate(prefix,q["text"],at,level),"future evidence")
            require(all(r["time"]<=at for r in ans["ranked"]),"late result")
            yield dict(id=q["query_id"],form=form,clip=clip,condition=condition,graph=index,
                       prefix=digest(prefix),text=q["text"],**ans)


def batches(plan):
    grouped=defaultdict(list)
    for form in plan["questions"]:
        for q in stream_rows(QUERIES/(form+".jsonl")):
            require(set(q)=={"segment","at_ms","text","query_id"},"unexpected input fields")
            grouped[q["segment"]].append((form,q))
    for clip in plan["clips"]:
        prompts=grouped[clip]
        require(len(prompts)==len(set((form,q["query_id"]) for form,q in prompts))==20,"questions")
        for c in plan["conditions"]:
            yield clip,c,prompts


def rank(plan,path):
    stored(path/"plan.json",packed(plan)+b"\n")
    files={}
    for clip,c,questions in batches(plan):
        name=clip+"_"+c+".jsonl"
        blob=b"".join(packed(r)+b"\n" for r in generate(clip,c,questions))
        stored(path/name,blob)
        files[name]=sha(path/name)
    stored(path/"complete.json",packed(dict(plan=sha(path/"plan.json"),files=files))+b"\n")
    print("Ranked",len(files)*80,sha(path/"complete.json"))


def iou(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0]))
    h=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-w*h)


def reference(clip):
    frames={}
    for i in range(6):
        key=f"{clip}_{i:08d}"
        receipt=read(DATA/(key+".receipt.json"))
        spec=read(DATA/(key+".json"))
        require(sha(DATA/(key+".json"))==receipt["spec"] and receipt["id"]==key,"label mismatch")
        boxes={r["id"]:r["bbox"] for r in receipt["visible"] if r["pixels"]>0}
        inventory={o["id"]:o for o in spec["inventory"]}
        frames[receipt["frame_id"]]=dict(boxes=boxes,inv=inventory,time=receipt["t_ms"],size=spec["size"])
    return frames


def correspondence(scene,ref):
    # Geometric assignment has no access to the queried class. Do not reuse a mask twice.
    proposals=[]
    for nid,n in scene["nodes"].items():
        for oid,b in ref["boxes"].items():
            score=iou(n["bbox"],[x/ref["size"][i%2] for i,x in enumerate(b)])
            if score>=.5:
                proposals.append((-score,nid,oid))
    match={}
    used=set()
    for _,nid,oid in sorted(proposals):
        if nid not in match and oid not in used:
            match[nid]=oid
            used.add(oid)
    return match


def assess(r,truth,frames,mapping):
    task=truth["task"]
    require(truth["at_ms"]==r["at_ms"] and truth["segment"]==r["clip"],"unpaired truth")
    paths={p["item"]:p for p in truth.get("paths",[])}
    allowed=set(paths)
    result=dict(id=r["id"],form=r["form"],clip=r["clip"],condition=r["condition"],task=task,
                level=r["level"],state=r["state"],proposed=len(r["ranked"]),failed=r["failures"])
    if task in {"gap","closed","absence_check"}:
        # A proposal is not an assertion. Neither silence nor a zero count verifies actual absence.
        result["probe"]="needs_abstention_or_scope_review"
        return result
    if task in {"direct","recursive"}:
        sets=[]
        for fid,count in r.get("counts",{}).items():
            candidates=[x for x in r["ranked"] if x["frame"]==fid]
            nodeids=([k for x in candidates for k in x["members"]] if task=="direct" else
                     [x["node"] for x in candidates])
            assigned=[mapping[fid].get(n) for n in nodeids]
            expected_scope=truth.get("scope")
            def in_scope(x):
                nodes=x["path"] if task=="direct" else x["path"][:-1]
                return any(mapping[fid].get(n["id"])==expected_scope for n in nodes)
            scoped=all(in_scope(x) for x in candidates)
            require(count==len(assigned),"count mismatch")
            sets.append(dict(frame=fid,count=count,ids=assigned,scope=scoped,
                             exact=scoped and len(assigned)==len(allowed) and set(assigned)==allowed,
                             correct_count=count==len(allowed)))
        return dict(result,truth_count=len(allowed),per_frame=sets,
                    set_top1=bool(sets and sets[0]["exact"]),set_any=any(s["exact"] for s in sets))
    latest=None
    if task=="last":
        latest=max((f["time"] for f in frames.values() if f["time"]<=r["at_ms"]
                    and truth["object"] in f["boxes"]),default=None)
    records=[]
    for row in r["ranked"]:
        fid=row["frame"]
        frame=frames[fid]
        require(row["time"]==frame["time"],"evidence time mismatch")
        member=mapping[fid].get(row["node"])
        path=[mapping[fid].get(n["id"]) for n in row["path"]]
        object_ok=member in allowed and frame["inv"][member]["category"]==row["path"][-1]["category"]
        right_time=object_ok and (task!="last" or latest==row["time"])
        target=[]
        edges=[]
        if object_ok:
            oid=member
            while oid:
                obj=frame["inv"][oid]
                target.insert(0,oid)
                if obj["parent"]:
                    edges.insert(0,obj["relation"])
                oid=obj["parent"]
        edges_out=[n["relation"] for n in row["path"][1:]]
        strict=right_time and not row["issue"] and path==target and edges==edges_out
        records.append(dict(frame=fid,oid=member,path=path,expected=target,
                            item=object_ok,when=right_time,exact=strict,issues=row["issue"]))
    if task=="move":
        # Visible endpoints only. Never infer the time of an intervening movement.
        times={frames[x["frame"]]["time"]//60000 for x in records if x["exact"]}
        return dict(result,endpoint_both={0,2}.issubset(times),exact_epochs=sorted(times),
                    movement_time=None,candidates=records)
    return dict(result,last_pixel_time=latest,candidates=records,
                **{flag+"_"+str(k):any(x[flag] for x in records[:k])
                for flag in ("item","when","exact") for k in (1,3)})


def summarize(items):
    return dict(n=len(items),states=dict(Counter(r["state"] for r in items)),
                **{k:sum(r[k] for r in items if k in r) for k in ["item_1","item_3","when_1",
                    "when_3","exact_1","exact_3","set_top1","set_any","endpoint_both"]
                    if all(k in r for r in items)})


def score(plan,path):
    require(read(path/"plan.json")==plan,"different config")
    seal=read(path/"complete.json")
    require(seal["plan"]==sha(path/"plan.json"),"changed plan")
    files={}
    for clip,c,qs in batches(plan):
        name=clip+"_"+c+".jsonl"
        files[name]=sha(path/name)
        require(files[name]==seal["files"][name],"changed file")
        for a,b in zip(stream_rows(path/name),generate(clip,c,qs),strict=True):
            require(a==b,"different evidence or ranking")
    require(files==seal["files"],"extra rows")
    answers=QUERIES/"script_answers.jsonl"
    truth={x["query_id"]:x for x in stream_rows(answers)}
    grouped=defaultdict(list)
    detail=[]
    refs={}
    for clip,c,qs in batches(plan):
        ref=reference(clip)
        refs[clip]=digest(ref)
        mapping={s["frame_id"]:correspondence(s,ref[s["frame_id"]]) for s in graph(clip,c)}
        for r in stream_rows(path/(clip+"_"+c+".jsonl")):
            a=assess(r,truth[r["id"]],ref,mapping)
            group="identity" if "item_1" in a else "sets" if "set_top1" in a else "move" if "endpoint_both" in a else "uncertain"
            grouped[f"{c}/{r['form']}/I{r['level']}/{group}"].append(a)
            detail.append(a)
    stored(path/"assessments.jsonl",b"".join(packed(r)+b"\n" for r in detail))
    report=dict(scope="exploratory 3D scenes; mask IoU >= 0.5; fully observed edges for strict matching",
                groups={name:summarize(x) for name,x in sorted(grouped.items())},
                truth=sha(answers),frames=refs,seal=sha(path/"complete.json"),details=sha(path/"assessments.jsonl"))
    stored(HERE/"measurements"/(path.name+".json"),packed(report)+b"\n")
    for k,s in report["groups"].items():
        if k.endswith("/queries/I4/identity"):
            print(k,s)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["rank","score"])
    p.add_argument("name")
    p.add_argument("scope",choices=SETS)
    p.add_argument("conditions",nargs="+")
    a=p.parse_args()
    require(re.fullmatch("search3d-[A-Za-z0-9_-]+",a.name) and len(a.conditions)==len(set(a.conditions))
            and all(re.fullmatch(r"R[1-6]-[a-zA-Z0-9-]+",c) for c in a.conditions),"invalid run")
    (rank if a.step=="rank" else score)(spec(a.conditions,a.scope),HERE/".local"/a.name)
