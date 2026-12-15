"""Image/time only. Preserve each opportunity independently including any repeated frames."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
MEDIA=EXP/"perception_media"
sys.path.insert(0,str(EXP/"objects_transfer"))
import record as base
import replay
from record import r, sha, read, stream_rows, packed, write, digest, lock, ROOT
sys.path.insert(0,str(MEDIA))
from pick import store as put

RUN=HERE/".local"/"runs"/"uniform-v1"
ROI=MEDIA/"inputs.jsonl"
QUERIES={"grouped":list(r.VOCAB),"single":["book.","bag.","box.","bottle.","pen."]}
CUTS=(30,20)
RECIPE=list(dict.fromkeys([Path(__file__),HERE/"PLAN.md",Path(replay.__file__),MEDIA/"pick.py",MEDIA/"decode.py",
                          *(x for x in base.VER if x.name!="PLAN.md")]))
NEED={"id","clip","frame","detection","sha256","width","height","rgb_sha256","path","time_base","pts","t_us"}


def job_id(row,g,n):
    return f'D/{g}/{row["id"]}/{n}'


def schedule(rows):
    for row in rows:
        for g,qs in QUERIES.items():
            for n,word in enumerate(qs):
                yield dict(task_id=job_id(row,g,n),condition=g,stage="D",unit=row["id"],image=row["sha256"],query=word)


def config(save=False):
    source=list(stream_rows(ROI))
    clips={}
    for row in source:
        if set(row)!=NEED:
            raise ValueError("source schema")
        clips.setdefault(row["clip"],[]).append(row)
    if set(clips)!=(set((MEDIA/"selected_ids.txt").read_text().splitlines())):
        raise ValueError("unexpected videos")
    rows=[]
    for clip,seq in clips.items():
        last=seq[-1]["frame"]
        group=[v for v in seq if v["detection"]]
        if [v["frame"] for v in group]!=sorted(set(range(0,last+1,30))|{last}):
            raise ValueError("sampling "+clip)
        for row in group:
            if row["id"]!=f'{clip}_{row["frame"]:06d}':
                raise ValueError("incorrect index")
            base.frame_bytes(row)
        rows.extend(group)
    jobs=list(schedule(rows))
    units=[dict(id=row["id"],condition=f"{g}-{cut}") for row in rows for g in QUERIES for cut in CUTS]
    cfg=dict(run=RUN.name,source=sha(ROI),sources=rows,queries=QUERIES,cuts=list(CUTS),versions=r.check_model_files(),
             code={p.relative_to(ROOT).as_posix():sha(p) for p in RECIPE},requests=digest(jobs),n=len(jobs),
             units=digest(units),outputs=len(units))
    for name,stuff in [("config.json",[cfg]),("tasks.jsonl",jobs),("predictions.jsonl",units)]:
        put(HERE/"registration"/name,b"".join(packed(x)+b"\n" for x in stuff),save)
    print("uniform-v1",len(rows),len(jobs),len(units),digest(cfg),flush=True)
    return cfg,jobs


def submit(j,t,raw,model):
    req=replay.expected(t,raw)
    if digest(raw)!=req["image_sha256"]:
        raise ValueError("query input")
    return j.execute(t["task_id"],req,lambda path:model.predict(raw,t["query"],path/"raw.npz"),cacheable=False)


def run(cfg,jobs):
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(RUN/"writer.lock"),patch.object(base,"VER",RECIPE):
        j=base.reserve(RUN,cfg,jobs)
        pending=[t for t in jobs if j.tasks[t["task_id"]]["state"] in ("running","planned")]
        if pending:
            j.append("checks",stage="D",event="start",argv=sys.argv)
            try:
                with r.monitor(j,"D"):
                    model=r.Detector()
                    j.append("model",stage="D",model="Grounding DINO Tiny",environment=model.environment)
                    items={s["id"]:s for s in cfg["sources"]}
                    previous=None
                    for n,t in enumerate(pending,1):
                        if previous!=t["unit"]:
                            previous=t["unit"]
                            raw=base.frame_bytes(items[previous])
                        submit(j,t,raw,model)
                        if n%50==0 or n==len(pending):
                            print(n,len(pending),t["task_id"],j.snapshot()["outcomes"],flush=True)
            except BaseException as exc:
                j.append("checks",stage="D",event="error",error=str(exc))
                raise
            else:
                j.append("checks",stage="D",event="end")
        print(j.snapshot())


def predict(rows,data,states):
    for row in rows:
        for group,queries in QUERIES.items():
            keys=[job_id(row,group,i) for i in range(len(queries))]
            ok=all(states[k]=="ok" for k in keys)
            if ok:
                preds=[data[k] for k in keys]
                for p,q in zip(preds,queries,strict=True):
                    if (p["width"],p["height"],p["image_sha256"],p["query"])!=(row["width"],row["height"],row["sha256"],q):
                        raise ValueError("source prediction "+row["id"])
            for cut in CUTS:
                nodes,trace=r.detector_nodes(preds,threshold=cut/100) if ok else ([],[])
                yield dict(clip=row["clip"],frame=row["frame"],id=row["id"],t_us=row["t_us"],
                           condition=f"{group}-{cut}",status="ok" if ok else "upstream_failed",requests=keys,
                           nodes=nodes,trace=trace,edges=r.geometry(nodes))


def derive(cfg,jobs,save):
    data,states,receipts=replay.audit(RUN,cfg,jobs,False)
    rows=list(predict(cfg["sources"],data,states))
    if digest([dict(id=r["id"],condition=r["condition"]) for r in rows])!=cfg["units"]:
        raise ValueError("different outputs")
    files={"attempts.jsonl.gz":replay.compress(receipts),"candidates.jsonl.gz":replay.compress(rows)}
    audit=dict(job=digest(cfg),tasks=Counter(states.values()),attempts=len(receipts),
               seconds=sum(x["seconds"] for x in receipts),outputs=Counter(x["status"] for x in rows),
               hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"]=packed(audit)+b"\n"
    replay.store(files,HERE/"predictions",save)
    print(audit,flush=True)
    return rows


def main():
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["freeze","check","D","derive"])
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    with patch.object(base,"MEDIA",MEDIA):
        cfg,jobs=config(a.stage=="freeze")
        if a.stage=="D":
            run(cfg,jobs)
        if a.stage=="derive":
            derive(cfg,jobs,a.save)


if __name__=="__main__":
    main()
