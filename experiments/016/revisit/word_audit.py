"""Explain the loss of overlapping classifications. No change to the registered scores."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

import numpy as np
from retake_evidence import RUN, HERE, Archive, r, require, digest, sha, read
from retake_metrics import LABELS, norm, iou
from retake_score import DEST, compressed, table

TERMS = ("R2-D","R2-low")
OUTPUT = HERE/"word_audit"


def label(s):
    return LABELS.get(norm(s.strip().strip(".")))


def eligible_rows(answers, minimum):
    for k,p in enumerate(answers):
        vocab={v.strip() for v in p["query"].split(".") if v.strip()}
        for u in p["rows"]:
            if u["score"]<=minimum:
                continue
            b=[min(1.,max(0.,x/w)) for x,w in zip(u["xyxy"],[p["width"],p["height"]]*2)]
            if b[0]>=b[2] or b[1]>=b[3]:
                continue
            name=u["decoded"]["0.25"].lower().strip().strip(".")
            words={label(v) for v in name.split() if v in vocab}
            yield dict(query=k,index=u["index"],score=u["score"],name=name,bbox=b,
                       typed=label(name) if name in vocab else None,words=words)


def describe(g, rows, nodes):
    key=g["category"]
    near=[u for u in rows if iou(u["bbox"],g["bbox"])>=.5]
    exact=[u for u in near if u["typed"]==key]
    mentioned=[u for u in near if key in u["words"]]
    kept=[n for n in nodes if iou(n["bbox"],g["bbox"])>=.5 and label(n["label"])==key]
    require(not exact or mentioned,"unexpected multi-token category")
    require(not kept or exact, "unexplained detector node")
    require(not g["typed"] or kept, "unexplained match")
    stage=("matched" if g["typed"] else "one_to_one" if kept else "suppressed" if exact else
           "combined_label" if mentioned else "no_matching_word" if near else "no_overlap")
    first=max(mentioned or exact or near,key=lambda v:v["score"],default=None)
    proof={k:first[k] for k in ("query","index","score","name")} if first else None
    return dict(stage=stage,position=g["pos"],proposals=len(near),word=len(mentioned),
                single=len(exact),retained=len(kept),example=proof)


def tokens(arc,task,box):
    """Trace the bottle token for the three observed shelf photos, including rows below 0.20."""
    req,p,ref,_=arc.evidence(task)
    path=(RUN/ref).with_name("raw.npz")
    require(sha(path)==p["raw_sha256"], "tensor changed")
    with np.load(path,allow_pickle=False) as data:
        words=[str(data["query"])[a:b] for a,b in data["offset_mapping"]]
        j,=[i for i,w in enumerate(words) if w=="bottle"]
        scores=1/(1+np.exp(-np.clip(data["logits"][:,j].astype(float),-80,80)))
        xywh=data["pred_boxes"]
        corners=np.clip(np.column_stack((xywh[:,:2]-xywh[:,2:]/2,xywh[:,:2]+xywh[:,2:]/2)),0,1)
    selected=[i for i,b in enumerate(corners.tolist()) if iou(b,box)>=.50]
    values=[dict(index=u["index"],score=u["score"],labels=u["decoded"],
                 bottle_score=float(scores[u["index"]])) for u in p["rows"] if u["index"] in selected]
    return dict(task=task,response=ref,query=req["query"],overlapping=len(selected),
                best_bottle=max((float(scores[i]) for i in selected),default=None),raw=values)


def analyze():
    static=read(DEST/"proof.json")
    require(sha(DEST/"objects.jsonl.gz")==static["tables"]["objects.jsonl.gz"],"missing verified matches")
    arc=Archive(RUN)
    require(arc.pin==static["files"],"changed run")
    counts=defaultdict(Counter)
    stages=Counter()
    case=[]
    details=[]
    box=None
    with gzip.open(DEST/"objects.jsonl.gz","rb") as f:
        for line in f:
            row=json.loads(line)
            c,key=row["task"].split("/")
            if c not in TERMS:
                continue
            record=arc.row(row["task"])
            tasks=arc.tasks[row["task"]]["parent_task_ids"]
            answers=[arc.evidence(t)[1] for t in tasks]
            minimum=.30 if c=="R2-D" else .20
            candidate=list(eligible_rows(answers,minimum))
            nodes=record["nodes"]
            require(r.detector_nodes(answers,minimum)[0]==nodes, "changed predictions")
            image={}
            for k,g in row["objects"].items():
                if not g["pixels"]:
                    continue
                e=describe(g,candidate,nodes)
                image[k]=e
                stat=Counter(visible=1,position=int(g["pos"]))
                stat[e["stage"]]+=1
                for level,value in (("all","all"),("scene",str(row["meta"]["scene"]+1)),
                                    ("category",g["category"]),("size",g["size"])):
                    for role in ("all",g["role"]):
                        counts[c,level,value,role].update(stat)
                stages[e["stage"]]+=1
            details.append(dict(task=row["task"],objects=image))
            if key in ("vst03_00000003","vst03_00000005","vst03_00000007"):
                if box is None:
                    require(key.endswith("03"),"wrong order")
                    box=row["objects"]["focus"]["bbox"]
                near=[dict(id=n["id"],label=n["label"],score=n["score"],iou=iou(n["bbox"],box),
                           raw_index=n["raw_index"]) for n in nodes if iou(n["bbox"],box)>=.5]
                case.append(dict(task=row["task"],reference=box,retained=near,
                                 token=tokens(arc,tasks[1],box) if c=="R2-D" else None))
    arc.check_pin()
    require(len(details)==320 and len(case)==6,"missing pictures")
    for z in counts.values():
        require(sum(z[k] for k in stages)==z["visible"],"missing stage")
    payloads={"losses.tsv":table(counts,["condition","split","key","role"]),
              "objects.jsonl.gz":compressed(details),"bottles.json":r.packed(case)+b"\n"}
    proof=dict(upstream=sha(DEST/"proof.json"),code=sha(Path(__file__)),
               files={k:digest(v) for k,v in payloads.items()},records=len(details))
    return dict(payloads,**{"receipt.json":r.packed(proof)+b"\n"})


def main(save):
    files=analyze()
    if save:
        OUTPUT.mkdir(exist_ok=True)
    for k,raw in files.items():
        path=OUTPUT/k
        if save and not path.exists():
            with path.open("xb") as f:
                f.write(raw)
        require(path.read_bytes()==raw,"changed audit "+k)
    print("verified",digest(files["receipt.json"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    main(parser.parse_args().save)
