"""Replay only the saved grouped DINO responses, keeping negative pairs and identities explicit."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
import re
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import group as g
from group import matching as m, packed, sha, digest, read

PREV=HERE.parent/"reports"
MODES=("decoded","winner","limited","top2")
check=m.require


def ranks(query,offsets,logits):
    words=[]
    indices=[]
    for x in re.finditer(r"(?:^| )(?:a )?([a-z]+)\.",query):
        a,b=x.span(1)
        ids=[n for n,(left,right) in enumerate(offsets) if a<=left<right<=b]
        check(ids and "".join(query[offsets[k][0]:offsets[k][1]] for k in ids)==x.group(1),"missing tokens")
        words.append(x.group(1))
        indices.append(ids)
    check(len(set(words))==len(words)==query.count(".") and set(words)<=set(m.LABELS),"bad words")
    val=1/(1+np.exp(-np.clip(logits.astype(float),-80,80)))
    prob=np.stack([val[:,k].min(axis=1) for k in indices],axis=1)
    return {j:[(words[k],float(prob[j,k])) for k in order[:2]] for j,order in
            enumerate(np.argsort(-prob,axis=1,kind="stable"))}


def load():
    import torch
    torch.set_num_threads(1)
    _,cfg,jobs=g.config()
    lock=read(PREV/"receipt.json")
    check(g.digest(cfg)==lock["cfg"] and all(sha(PREV/k)==v for k,v in lock["files"].items()),"changed archive")
    saved,states,receipts=g.re.audit(g.RUN,cfg,jobs,False)
    check(len(saved)==len(receipts)==len(jobs)==1008 and
          gzip.decompress(g.re.compress(receipts))==gzip.decompress((PREV/"attempts.jsonl.gz").read_bytes()),
          "incomplete detector output")
    modified,bank={},{}
    for entry in receipts:
        tid=entry["task"]
        answer=saved[tid]
        path=(g.RUN/entry["path"]).with_name("raw.npz")
        check(entry["selected"] and sha(path)==answer["raw_sha256"],"different logits")
        with np.load(path,allow_pickle=False) as z:
            rank=ranks(answer["query"],answer["offset_mapping"],z["logits"])
        bank[tid]={r["index"]:rank[r["index"]] for r in answer["rows"]}
        changed=[dict(r,decoded={**r["decoded"],"0.25":rank[r["index"]][0][0]}) for r in answer["rows"]]
        modified[tid]=dict(answer,rows=changed)
    return cfg["sources"],saved,modified,bank


def produce():
    rows,original,top,bank=load()
    with gzip.open(PREV/"records.jsonl.gz") as f:
        old={(x["id"],x["method"]):x for x in map(json.loads,f)}
    for row in rows:
        for style in g.b.QUERIES:
            for key in g.GROUPS:
                condition=style+"-"+key
                base=g.one(row,style,key,{},original)
                check(packed(dict(id=row["id"],method=condition,**base))==packed(old[row["id"],condition]),
                      "source mismatch")
                changed=g.one(row,style,key,{},top)
                check(base["status"]=="ok" and changed["status"]=="ok","unusable detection")
                for mode in MODES:
                    arm=base if mode in ("decoded","top2") else changed
                    ns=arm["nodes"]
                    if mode=="limited":
                        ns=ns[:len(base["nodes"])]
                    trace={x["id"]:x for x in arm["trace"] if x.get("id")}
                    items=[]
                    for n in ns:
                        item=trace[n["id"]]
                        check(n["label"]==item["label"] and n["bbox"]==item["bbox"],"trace drift")
                        batch,idx=item["source"]
                        task=arm["requests"][batch]
                        leaders=bank[task][idx]
                        names=[n["label"]]
                        if mode=="top2":
                            names.extend(k for k,v in leaders if v>.15 and k not in names)
                        items.append(dict(**n,task=task,proposal=idx,leaders=leaders,names=names))
                    yield dict(image=row["id"],condition=condition,mode=mode,limit=len(base["nodes"]),items=items)


def evaluate(pred,ref,cut):
    boxes,absent=ref["boxes"],set(ref["absent"])
    ns=pred["items"]
    order=sorted(range(len(ns)),key=lambda n:str(ns[n]["id"]))
    mat=[[m.overlap(m.coords(x),m.coords(ns[k])) if x["label"] in ns[k]["names"] else 0.
          for k in order] for x in boxes]
    links=m.assign(mat,cut)
    claims=[(n["id"],k) for n in ns for k in n["names"] if k in absent]
    touched={k for _,k in claims}
    return dict(matched={i+1:ns[order[k]]["id"] for i,k in links.items()},
         absent=sorted(touched),emitted=claims,
         counts=dict(images=1,boxes=len(boxes),matched=len(links),predictions=len(ns),
                     names=sum(len(n["names"]) for n in ns),complete=int(bool(boxes) and len(boxes)==len(links)),
                     absent_pairs=len(absent),absent_emitted=len(touched),absent_boxes=len(claims),
                     under=int(len(ns)<pred["limit"])))

def build():
    predictions=list(produce())
    check(len(predictions)==len({(r["image"],r["condition"],r["mode"]) for r in predictions})==1792,
          "incomplete comparison")
    check(sha(g.re.TRUTH)==read(PREV/"receipt.json")["truth"],"changed truth")
    refs={x["id"]:x for x in g.stream_rows(g.re.TRUTH)}
    check(len(refs)==56 and sum(len(r["unknown"]) for r in refs.values())==446,"different photos")
    with (PREV/"summary.tsv").open(encoding="utf8") as f:
        verified={(r["condition"],float(r["iou"])):r for r in csv.DictReader(f,delimiter="\t") if r["scope"]=="all"}
    totals=defaultdict(Counter)
    examples=[]
    earlier={}
    for r in predictions:
        i,c,mode=r["image"],r["condition"],r["mode"]
        for t in m.THRESHOLDS:
            x=evaluate(r,refs[i],t)
            if mode=="decoded":
                earlier[i,c,t]=x
            prior=earlier[i,c,t]
            gain=x["matched"].keys()-prior["matched"].keys()
            loss=prior["matched"].keys()-x["matched"].keys()
            risk=set(x["absent"])-set(prior["absent"])
            removed=set(prior["absent"])-set(x["absent"])
            if mode=="top2":
                check(len(gain)>=len(loss) and not removed,"non-monotone expansion")
            totals[c,t,mode].update(x["counts"])
            totals[c,t,mode].update(added=len(gain),lost=len(loss),added_absent=len(risk),removed_absent=len(removed))
            examples.append(dict(image=i,condition=c,mode=mode,iou=t,added=sorted(gain),lost=sorted(loss),
                       added_absent=sorted(risk),removed_absent=sorted(removed),**x))
    rows=[]
    for (c,t,mode),value in sorted(totals.items()):
        a=verified[c,t]
        check(value["boxes"]==127 and value["absent_pairs"]==42 and value["images"]==56,"denominator")
        if mode=="decoded":
            check(all(value[k]==int(a[k]) for k in ("matched","complete","absent_emitted","absent_boxes","predictions")),
                  "baseline mismatch "+c)
        check(value["matched"]-int(a["matched"])==value["added"]-value["lost"] and
              value["absent_emitted"]-int(a["absent_emitted"])==value["added_absent"]-value["removed_absent"],
              "invalid pairing")
        rows.append(dict(condition=c,iou=t,mode=mode,**value))
    check(len(rows)==96 and len(examples)==5376,"wrong size")
    files={"summary.tsv":m.encode(rows),"cases.jsonl.gz":g.re.compress(examples),
           "predictions.jsonl.gz":g.re.compress(predictions)}
    files["receipt.json"]=packed(dict(source=sha(PREV/"receipt.json"),script=sha(Path(__file__)),
       protocol=sha(HERE/"PLAN.md"),truth=sha(g.re.TRUTH),raw=1008,new_calls=0,
       files={k:digest(v) for k,v in files.items()}))+b"\n"
    return files


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    opt=cli.parse_args()
    out=build()
    g.re.store(out,HERE/"reports",opt.save)
    print(digest(out["receipt.json"]))
