"""Keep the vocabulary and images constant when comparing grouped prompts."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import record as b
import replay as re
import matching
from record import ROOT,sha,digest,read,packed,stream_rows,r,d,lock,write

RUN=HERE/".local/runs/groups-v1"
PRIOR=HERE.parent/"reports/detector"
RECIPE=[Path(__file__),HERE/"PLAN.md",*(p for p in b.VER if p.name!="PLAN.md"),
        Path(re.__file__),Path(matching.__file__)]
GROUPS=("two","five","ten","reverse")
MODES=("fixed","decoded",*GROUPS)


def chunks(style):
    words=b.QUERIES[style]
    return {key:[" ".join(values[i:i+n]) for i in range(0,len(words),n)]
            for key,n,values in (("two",2,words),("five",5,words),("ten",10,words),("reverse",10,words[::-1]))}


def ident(style,key,row,i):
    return f'{style}-{key}/{row["id"]}/{i}'


def plan(rows):
    for row in rows:
        for a in b.QUERIES:
            for key,seq in chunks(a).items():
                for i,word in enumerate(seq):
                    yield dict(task_id=ident(a,key,row,i),condition=a+"-"+key,unit=row["id"],stage="D",
                               image=row["sha256"],query=word)


def config(save=False):
    prev=b.manifest()
    b.registration(prev,False)
    summary=read(PRIOR/"receipt.json")
    if summary["job"]!=digest(prev):
        raise ValueError("old detector changed")
    for name,old in summary["files"].items():
        if sha(PRIOR/name)!=old:
            raise ValueError("changed previous results")
    rows=prev["sources"]
    jobs=list(plan(rows))
    units=[dict(id=row["id"],condition=a+"-"+k) for row in rows for a in b.QUERIES for k in MODES]
    cfg=dict(parent=digest(prev),previous=sha(PRIOR/"receipt.json"),source=sha(b.INPUT),sources=rows,
             run=RUN.name,code={x.name:sha(x) for x in RECIPE},queries={k:chunks(k) for k in b.QUERIES},
             calls=len(jobs),jobs=digest(jobs),outputs=len(units),units=digest(units))
    for name,seq in (("registration.json",[cfg]),("tasks.jsonl",jobs),("units.jsonl",units)):
        data=b"".join(packed(x)+b"\n" for x in seq)
        path=HERE/name
        if save and not path.exists():
            with path.open("xb") as file:
                file.write(data)
        if path.read_bytes()!=data:
            raise ValueError("different registration")
    print(len(jobs),len(units),digest(cfg),flush=True)
    return prev,cfg,jobs


def run(cfg,jobs):
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(RUN/"writer.lock"),patch.object(b,"VER",RECIPE):
        j=b.reserve(RUN,cfg,jobs)
        todo=[q for q in jobs if j.tasks[q["task_id"]]["state"] in ("planned","running")]
        if todo:
            j.append("checks",stage="D",event="start",argv=sys.argv)
            try:
                with r.monitor(j,"D"):
                    engine=d.Detector()
                    j.append("model",stage="D",model="Grounding DINO Tiny",environment=engine.environment)
                    sources={i["id"]:i for i in cfg["sources"]}
                    previous=None
                    for i,t in enumerate(todo,1):
                        if previous!=t["unit"]:
                            previous=t["unit"]
                            image=b.frame_bytes(sources[previous])
                        b.submit(j,t,image,lambda:engine)
                        if i%18==0 or i==len(todo):
                            print(i,len(todo),t["task_id"],j.snapshot()["outcomes"],flush=True)
            except BaseException as e:
                j.append("checks",stage="D",event="error",message=str(e))
                raise
            else:
                j.append("checks",stage="D",event="end")
        print(j.snapshot())


def one(row,style,key,prior,results):
    if key in ("fixed","decoded"):
        words=b.QUERIES[style]
        ids=[b.tid(style,row["id"],i) for i in range(len(words))]
        seq=[prior.get(k) for k in ids]
    else:
        words=chunks(style)[key]
        ids=[ident(style,key,row,i) for i in range(len(words))]
        seq=[results.get(k) for k in ids]
    if any(p is None for p in seq):
        return dict(status="upstream_failed",nodes=[],requests=ids)
    if any((p["image_sha256"],p["query"],p["width"],p["height"])!=(row["sha256"],word,row["width"],row["height"])
           for p,word in zip(seq,words,strict=True)):
        raise ValueError("wrong group")
    with patch.object(d,"CLASSES",b.LABELS):
        raw=d.select(seq,b.LABELS if key=="fixed" else [None]*len(seq),cap=None)
    changes=[]
    fixed=b.boundary.clean(raw,style,(row["width"],row["height"]),"clip1px",row["id"],changes)
    result=b.boundary.rescore(fixed,24)
    return dict(**result,requests=ids,states=Counter(x["state"] for x in raw["trace"]),
                ambiguous=[dict(source=x["source"],name=x["label"],score=x["score"]) for x in raw["trace"]
                           if x["state"]=="ambiguous_or_unknown"],trace=fixed["trace"],changes=changes)


def comparisons(arms):
    if set(arms)!={a+"-"+k for a in b.QUERIES for k in MODES}:
        raise ValueError("incomplete batch")
    pairs=[]
    for a in b.QUERIES:
        for key in MODES[1:]:
            pairs.append(("from_fixed",a+"-fixed",a+"-"+key))
        for key in GROUPS:
            pairs.append(("from_decoded",a+"-decoded",a+"-"+key))
        pairs.append(("order",a+"-ten",a+"-reverse"))
    for key in MODES:
        pairs.append(("wording","article-"+key,"bare-"+key))
    return pairs


def score(prev,cfg,jobs,save):
    source,_,old=re.audit(b.FOLDER,prev,b.registration(prev,False),False)
    if digest(re.compress(old))!=read(PRIOR/"receipt.json")["files"]["attempts.jsonl.gz"]:
        raise ValueError("prior attempts changed")
    results,states,receipts=re.audit(RUN,cfg,jobs,False)
    rows=cfg["sources"]
    pred={x["id"]:{a+"-"+k:one(x,a,k,source,results) for a in b.QUERIES for k in MODES} for x in rows}
    if digest([dict(id=i,condition=c) for i,arm in pred.items() for c in arm])!=cfg["units"]:
        raise ValueError("registration drift")
    import gzip,json
    with gzip.open(PRIOR/"records.jsonl.gz") as f:
        oldrows={(x["id"],x["method"]):x for x in map(json.loads,f)}
    for image,arm in pred.items():
        for style in b.QUERIES:
            ref=oldrows[image,style+"-clip1px-24"]
            if any(arm[style+"-fixed"][k]!=ref[k] for k in ["status","nodes"]):
                raise ValueError("single-word replay")
    truth=read(PRIOR/"receipt.json")["truth"]
    if sha(re.TRUTH)!=truth:
        raise ValueError("reference changed")
    labels={x["id"]:x for x in stream_rows(re.TRUTH)}
    with patch.object(matching,"comparisons",comparisons):
        files=matching.tables(pred,labels)
    files["records.jsonl.gz"]=re.compress(dict(id=i,method=c,**v) for i,arm in pred.items() for c,v in arm.items())
    files["attempts.jsonl.gz"]=re.compress(receipts)
    receipt=dict(cfg=digest(cfg),prior=sha(PRIOR/"receipt.json"),truth=truth,attempts=len(receipts),
                 seconds=sum(x["seconds"] for x in receipts),outcomes=Counter(states.values()),
                 files={name:digest(v) for name,v in files.items()})
    files["receipt.json"]=packed(receipt)+b"\n"
    re.store(files,HERE/"reports",save)
    print(digest(files["receipt.json"]),receipt["attempts"],receipt["seconds"],receipt["outcomes"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["freeze","check","D","score"])
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    prev,cfg,jobs=config(a.stage=="freeze")
    if a.stage=="D":
        run(cfg,jobs)
    if a.stage=="score":
        score(prev,cfg,jobs,a.save)
