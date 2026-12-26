"""Validate and export the detector-only boundary before any later recognition changes these runs."""
import argparse
from collections import Counter

from evidence_layout import K2_STAGE
from still38 import ROOT,EX,rows,read,packed,unique,tsv,sha,check,write_or_verify
import recognition as r
from sg_log import digest

FROZEN=ROOT/K2_STAGE
DEST=ROOT/"reproduce/inventory/k2-detection"
GROUPS={"tum":("tum-k2-v1",1185),"ego":("ego-k2-v1",915),
        "tum-gap":("deadline-gap-tum-v1",63),"ego-gap":("deadline-gap-ego-v1",114)}
ALL=tuple(c for c in r.BASE if c.startswith("R2"))
STANDARD=ALL[:2]
WEIGHTS={"R2-D":(.30,None),"R2-geo":(.30,None),"R2-low":(.20,None),"R2-cap12":(.30,12)}
KEYS=("id","clip_id","frame_id","time_s","t_ms","sha256")


def names(key):
    return STANDARD if key.endswith("-gap") else ALL


def original(key):
    base=EX/"k2_deadline/.local" if key.endswith("-gap")else EX
    return base/"runs"/GROUPS[key][0]


def inputs(key):
    run,count=GROUPS[key]
    ds=key.split("-")[0]
    path=EX/("k2_deadline/plan/"+run+".jsonl" if key.endswith("-gap")else "inputs/"+ds+".jsonl")
    items=list(rows(path))
    check(len(unique(items,"frame_id"))==len(unique(items,"id"))==count,"frame scope")
    return items


def check_items(key,predictions):
    run,count=GROUPS[key]
    sources={r["frame_id"]:r for r in inputs(key)}
    by=unique(predictions,"frame_id","condition")
    check(set(by)=={(f,k)for f in sources for k in names(key)},"detector grid")
    for (fid,c),v in by.items():
        s=sources[fid]
        check(v["task_id"]==c+"/"+s["id"] and v["run_id"]==run and v["outcome"]=="ok"
              and all(v[q]==s[q] for q in KEYS),"bad record")
        nodes=v["nodes"]
        check([n["id"] for n in nodes]==["n"+str(i+1)for i in range(len(nodes))],"local ID order")
        check(all(n["origin"]=="D" and n["score"]>WEIGHTS[c][0] and n["score"]<=1 and
                  len(n["bbox"])==4 and 0<=n["bbox"][0]<n["bbox"][2]<=1 and
                  0<=n["bbox"][1]<n["bbox"][3]<=1 and len(n["raw_index"])==2
                  and 0<=n["raw_index"][0]<len(r.VOCAB)and n["raw_index"][1]>=0 and n["label"]
                  and n["label"]in [x.strip()for x in r.VOCAB[n["raw_index"][0]].split(".")]
                  for n in nodes),"unexpected node")
        check(v["edges"]==(r.geometry(nodes)if c=="R2-geo"else []),"geometry")
    for fid in sources:
        main=by[fid,"R2-D"]["nodes"]
        check(main==by[fid,"R2-geo"]["nodes"],"geometry changed nodes")
        if "R2-cap12"in names(key):
            check(main[:12]==by[fid,"R2-cap12"]["nodes"],"cap is not a prefix")
            check(main==by[fid,"R2-low"]["nodes"][:len(main)],"threshold changed high-score prefix")
    return by


def state(key,folder):
    run,count=GROUPS[key]
    source=inputs(key)
    gap=key.endswith("-gap")
    m=read(folder/"manifest.json")
    cfg=m["config"]
    check(m["run_id"]==run==folder.name and m["config_sha256"]==digest(cfg) and
          cfg["dataset"]==key.split("-")[0] and cfg["sources"]==source and cfg["queries"]==r.VOCAB and
          cfg["selection"]==("fixed_"+digest(source)[:20]if gap else "all") and
          cfg["conditions"]==(list(STANDARD)if gap else r.CONDITIONS),"scope "+key)
    check(cfg["code"]["recognition.py"]==sha((EX/"recognition.py").read_bytes())==
          sha((folder/"recipe/recognition.py").read_bytes()),"recognition drift")
    tasks={t["task_id"]:t for t in rows(folder/"tasks.jsonl")}
    stages=[(x["stage"],x["event"]) for x in rows(folder/"checks.jsonl")]
    check(stages==([]if gap else [("prepare","start"),("prepare","end")])+[("D","start"),("D","end")],
          "not a closed D-only snapshot")
    fixed=read(folder/"summary.json")
    done={(k+"/"+s["id"])for k in names(key) for s in source}
    runs={f"D/{s['id']}/{i}"for s in source for i in range(len(r.VOCAB))}
    pending={c+"/"+s["id"]for c in cfg["conditions"] if c not in names(key) for s in source}
    check(len(tasks)==fixed["logical_tasks"]==(7 if gap else 21)*count and
          fixed["attempts"]==fixed["attempt_ends"]==len(done|runs) and
          all(t["config_sha256"]==m["config_sha256"]for t in tasks.values())and
          set(tasks)==pending|done|runs and all(tasks[t]["state"]=="planned" for t in pending) and
          all(tasks[t]["state"]=="finished"and tasks[t]["outcome"]=="ok"for t in done|runs),"wrong boundary")
    return m,tasks,source


def snapshot(key,folder):
    manifest,tasks,source=state(key,folder)
    preds=list(rows(folder/"predictions.jsonl"))
    check_items(key,preds)
    ended={}
    starts={}
    records=[]
    for event in rows(folder/"attempts.jsonl"):
        task=event["task_id"]
        record=starts if event["event"]=="start"else ended
        check(task not in record and event["attempt_id"]==tasks[task]["selected_attempt_id"],"task repeated")
        record[task]=event
    check(len(starts)==len(ended)==len(source)*(5+len(names(key)))and starts.keys()==ended.keys(),"open attempts")
    for row in source:
        for i in range(5):
            task=f"D/{row['id']}/{i}"
            a,b=starts[task],ended[task]
            check(b["outcome"]=="ok"and b["event"]=="end"and b["request_sha256"]==a["request_sha256"]==
                  tasks[task]["request_sha256"]and a["utc"]<=b["utc"],"detector failure")
            records.append(dict(run=folder.name,frame=row["frame_id"],query=i,task=task,
                                attempt=a["attempt_id"],request=a["request_sha256"],start=a["utc"],stop=b["utc"],
                                seconds=b["duration_s"],output=b["response_artifact_id"]))
    seal=dict(run=folder.name,config=manifest["config_sha256"],frames=len(source),exports=len(preds),
              calls=len(records),classification="detector_only",hashes={k:sha((folder/k).read_bytes()) for k in
              ("manifest.json","checks.jsonl","artifacts.jsonl","attempts.jsonl","tasks.jsonl",
               "sources.jsonl","predictions.jsonl","summary.json")})
    return {"predictions.jsonl.gz":b"".join(packed(x)for x in preds),"detections.tsv.gz":tsv(records),
            "boundary.json":packed(seal,True)}


def frame_table(key,by):
    cat={f["frame_id"]:f for f in rows(EX/(key.split("-")[0]+"_frames.jsonl"))}
    details=[]
    for s in inputs(key):
        f=s["frame_id"]
        meta=cat[f]
        check(("K2"in meta["selected"])==(not key.endswith("-gap"))and meta["t_ms"]==s["t_ms"],"selection")
        for k in names(key):
            value=by[f,k]
            nodes=value["nodes"]
            kinds=Counter(x["kind"]for x in nodes)
            labels=Counter(x["label"]for x in nodes)
            area=[(n["bbox"][2]-n["bbox"][0])*(n["bbox"][3]-n["bbox"][1])for n in nodes]
            details.append(dict(run=value["run_id"],condition=k,clip=s["clip_id"],frame=f,ms=s["t_ms"],
                  K0=int("K0"in meta["selected"]),K1=int("K1"in meta["selected"]),K2=int("K2"in meta["selected"]),
                  objects=len(nodes),labels=len(labels),items=kinds["item"],containers=kinds["container"],
                  furniture=kinds["furniture"],small=sum(v<.01 for v in area),edges=len(value["edges"]),
                  label_counts="|".join(l+"="+str(n)for l,n in sorted(labels.items()))or "-",
                  min_score=nodes[-1]["score"] if nodes else "-",max_score=nodes[0]["score"] if nodes else "-",
                  task=value["task_id"],source=value["source_ref"]))
    return details


def summary(rows,by_clip):
    buckets={}
    for t in rows:
        buckets.setdefault((t["run"],t["condition"],t["clip"]if by_clip else "all"),[]).append(t)
    for (name,method,clip),items in sorted(buckets.items()):
        yield dict(run=name,condition=method,clip=clip,frames=len(items),empty=sum(t["objects"]==0 for t in items),
                   over12=sum(t["objects"]>12 for t in items),max_objects=max(t["objects"]for t in items),
                   with_container=sum(t["containers"]>0 for t in items),
                   with_parent=sum(t["edges"]>0 for t in items),
                   **{k:sum(t[k]for t in items)for k in ("objects","items","containers","furniture","small","edges")})


def audit(key,folder):
    """Cross-check the portable attempt ledger without access to the archive."""
    import csv
    import gzip
    import math
    import re
    from datetime import datetime
    run,n=GROUPS[key]
    seal=read(folder/"boundary.json")
    check((seal["run"],seal["frames"],seal["calls"],seal["exports"],seal["classification"])==
          (run,n,n*5,n*len(names(key)),"detector_only"),"invalid snapshot")
    check(set(seal["hashes"])=={"manifest.json","checks.jsonl","artifacts.jsonl","attempts.jsonl","tasks.jsonl",
          "sources.jsonl","predictions.jsonl","summary.json"} and
          all(re.fullmatch("[0-9a-f]{64}",s) for s in [seal["config"],*seal["hashes"].values()]),"missing digest")
    check(sha(gzip.decompress((folder/"predictions.jsonl.gz").read_bytes()))==seal["hashes"]["predictions.jsonl"],
          "prediction digest changed")
    with gzip.open(folder/"detections.tsv.gz","rt",encoding="utf8",newline="") as f:
        ledger=list(csv.DictReader(f,delimiter="\t"))
    check(len(unique(ledger,"task"))==len(unique(ledger,"attempt"))==n*5,"detection ledger")
    for j,item in enumerate(inputs(key)):
        for i,a in enumerate(ledger[j*5:j*5+5]):
            elapsed=float(a["seconds"])
            check(a["run"]==run and a["frame"]==item["frame_id"] and a["query"]==str(i) and
                  a["task"]==f"D/{item['id']}/{i}" and re.fullmatch("[0-9a-f]{32}",a["attempt"]) and
                  all(re.fullmatch("[0-9a-f]{64}",a[k])for k in ("request","output")) and
                  datetime.fromisoformat(a["start"])<=datetime.fromisoformat(a["stop"])and
                  math.isfinite(elapsed) and elapsed>=0,"bad detection binding")
    return ledger


def report(key):
    audit(key,DEST/key)
    values=list(rows(DEST/key/"predictions.jsonl.gz"))
    details=frame_table(key,check_items(key,values))
    return {"frames.tsv.gz":tsv(details),"methods.tsv":tsv(list(summary(details,False))),
            "by-clip.tsv":tsv(list(summary(details,True)))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sets",nargs="+",choices=tuple(GROUPS))
    p.add_argument("--raw",action="store_true",help="also compare with sealed folders")
    p.add_argument("--arrays",action="store_true",help="also decode saved arrays, using recorded dimensions")
    p.add_argument("--decode",action="store_true",help="also rebuild from saved arrays and PNGs on CPU")
    p.add_argument("--offline",action="store_true")
    p.add_argument("--original",action="store_true",help="read production journals before the next stage")
    p.add_argument("--save",action="store_true")
    o=p.parse_args()
    check(not o.original or o.raw or o.decode or o.arrays,"missing --raw")
    for key in o.sets:
        name,count=GROUPS[key]
        where=original(key)if o.original else FROZEN/name
        if o.raw or o.decode or o.arrays:
            write_or_verify(DEST/key,snapshot(key,where),o.save)
        if o.decode or o.arrays:
            import recognition_chain as chain
            chain.replay(where,base=True,pixels=o.decode,offline=o.offline,checkpoint=(key.split("-")[0],count),
                         only_detector=True)
        write_or_verify(DEST/key,report(key),o.save)
