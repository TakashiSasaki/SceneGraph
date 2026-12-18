"""Freeze links and source views without opening object references, questions, or masks."""
from pathlib import Path
import argparse
import gzip
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE.parents[1]),str(HERE.parents[2]/"still_storage")]
import decode as d
from decode import read, sha, require, freeze, digest, packed, zipped
from vocabulary import relations
import track_infer as tr

DESIGN=HERE/"design.json"
TRAJECTORIES=HERE/"tracks.jsonl.gz"
EDGES=HERE/"relations.jsonl.gz"
PROOF=HERE/"source.json"


def rows(path):
    with gzip.open(path,"rb") as f:
        for line in f:
            require(line.endswith(b"\n"),"truncated row")
            yield json.loads(line)


def schedule(register):
    upstream=read(d.PROOF)
    require(upstream["graphs"]==sha(d.OUTPUT) and upstream["design"]==sha(d.PLAN),"changed input graphs")
    cfg=read(d.PLAN)["conditions"]
    old=tr.check_plan()
    control=read(tr.PROOF)
    require(control["plan"]==sha(tr.DESIGN) and control["trajectories"]==sha(tr.PRED)
            and sha(Path(tr.__file__))==control["code"],"changed tracking evidence")
    streams={k:v["all"] for k,v in old["selections"].items()}
    tasks=[dict(clip=clip,detector=c["id"],stream="all",mode=m)
           for clip in streams for c in cfg for m in tr.MODES]
    require(len(tasks)==len(set(map(digest,tasks)))==3888,"bad schedule")
    files=[Path(__file__),HERE/"PLAN.md",d.PROOF,tr.PROOF,d.PLAN,tr.DESIGN,Path(relations.__file__)]
    result=dict(sources={p.relative_to(d.ROOT).as_posix():sha(p) for p in files},
                conditions=cfg,streams=streams,tasks=tasks,rules=["geo","relations"])
    freeze(DESIGN,packed(result)+b"\n",register)
    return result


def make_frame(item,g,raw):
    src={k:item[k] for k in ("id","clip_id","frame_id","t_ms","sha256")}
    pred=dict(task_id=g["task"],condition=g["task"].split("/")[0],edges=[],text="",outcome="ok",
              nodes=[{k:n[k] for k in ("id","bbox","label","kind")} for n in g["nodes"]])
    frame=tr.tracker.inputs.frame(src,pred,raw)
    return {k:frame[k] for k in ("clip_id","frame_id","t_ms","nodes")}


def snapshots(seq,visits):
    """Check every completed visit, also when a later picture might change a merged track."""
    results=tr.infer(seq,visits)
    checks={m:[] for m in results}
    for stop in range(2,len(seq),2):
        prefix=seq[:stop]
        subset={f["frame_id"]:visits[f["frame_id"]] for f in prefix}
        earlier=tr.infer(prefix,subset)
        for m,r in earlier.items():
            full=results[m]
            ids={k:full["tracks"][k] for k in r["tracks"]}
            kept=[v for v in full["links"] if v[1] in ids]
            require(ids==r["tracks"] and kept==r["links"],"future dependency "+m)
            checks[m].append(dict(through=prefix[-1]["t_ms"],count=len(ids),hash=digest(r)))
    return results,checks


def build(plan):
    base=read(tr.BASE)
    records={t["task"]:t for t in rows(d.OUTPUT)}
    require(list(records)==read(d.PLAN)["tasks"] and len(records)==2880,"incomplete frame archive")
    controls={digest(r["task"]):r for r in rows(tr.PRED) if r["task"]["stream"]=="all"}
    out=[]
    extra=[]
    matched=0
    for clip,batches in tr.groups(base["photos"]):
        shots=[f for b in batches for f in b]
        visits={f["frame_id"]:j for j,b in enumerate(batches) for f in b}
        require([f["id"] for f in shots]==plan["streams"][clip],"bad photo order")
        raw={f["id"]:(d.ROOT/f["path"]).read_bytes() for f in shots}
        for cfg in plan["conditions"]:
            cond=cfg["id"]
            seq=[]
            for shot in shots:
                key=shot["id"]
                g=records[cond+"/"+key]
                seq.append(make_frame(shot,g,raw[key]))
                edges,_=relations.spatial(g["nodes"])
                extra.append(dict(task=g["task"],original=digest(g),edges=edges))
            frozen=digest(seq)
            predicted,checks=snapshots(seq,visits)
            require(frozen==digest(seq),"tracking mutated frame data")
            for mode,sol in predicted.items():
                task=dict(clip=clip,detector=cond,stream="all",mode=mode)
                require(task==plan["tasks"][len(out)],"wrong order")
                if cfg["method"]=="native" and cfg["limit"]=="full":
                    original=dict(task,detector=d.BASELINE[cfg["box"]])
                    require(controls[digest(original)]==dict(task=original,source_sha256=frozen,**sol),
                            "original tracks differ "+clip)
                    matched+=1
                out.append(dict(task=task,source_sha256=frozen,prefixes=checks[mode],**sol))
        if clip.endswith(("08","16","24")):
            print(clip,len(out),flush=True)
    require(len(out)==len(plan["tasks"]) and matched==432 and len(extra)==2880,"incomplete archive")
    return out,extra,matched


def run(action):
    plan=schedule(action=="plan")
    if action=="plan":
        print("registered",len(plan["tasks"]),sha(DESIGN))
        return
    out,extra,matched=build(plan)
    require(plan==schedule(False),"changed input state")
    raw=zipped(out)
    edges=zipped(extra)
    info=dict(plan=sha(DESIGN),predictions=digest(raw),relations=digest(edges),tasks=len(out),
              reused_results=matched,links=sum(len(r["links"]) for r in out),
              prefixes=sum(len(r["prefixes"]) for r in out))
    for p,b in [(TRAJECTORIES,raw),(EDGES,edges),(PROOF,packed(info)+b"\n")]:
        freeze(p,b,action=="save")
    print(info)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("plan","save","check"))
    run(parser.parse_args().action)
