"""Audit where 50-word Grounding DINO predictions lost the correct name. CPU only."""
from collections import Counter,defaultdict
import argparse
import gzip
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from base_runs import ALL,r,read
import compare as c
import metric as m
from panel import require,ROOT,EXP,sha,packed,digest,save_or_check
from isolation.replay import check_query

CUTS=(.20,.30)
DECODERS=("0.15","0.25","0.35","winner")
TOP=(1,2,3,5)


def terms(query,offsets):
    result=[]
    for t in re.finditer(r"[^. ]+[^.]*",query):
        text=t.group().strip()
        a,b=t.start(),t.start()+len(text)
        ids=[i for i,(x,y) in enumerate(offsets) if a<=x<y<=b]
        require(ids and "".join(query[offsets[i][0]:offsets[i][1]] for i in ids)==text.replace(" ",""),
                "incomplete word "+text)
        result.append((text,ids))
    require(len({k for k,_ in result})==len(result),"repeated terms")
    return result


def decode(folder,source,qi,stamp):
    path=folder/source["path"]
    array=path.with_name("raw.npz")
    require(sha(path)==source["result"] and sha(array)==source["response"],"different prediction")
    answer=read(path)["result"]
    query=r.VOCAB[qi]
    require(answer["query"]==query and answer["image_sha256"]==stamp and
            answer["raw_sha256"]==source["response"],"changed prompt or photo")
    spec=dict(query=query,image_sha256=stamp)
    check_query(source["task"],spec,answer,array,(answer["width"],answer["height"]))
    fields=terms(query,answer["offset_mapping"])
    require(len(fields)==10,"vocabulary")
    with np.load(array,allow_pickle=False) as z:
        values=1/(1+np.exp(-np.clip(z["logits"].astype(float),-80,80)))
        x,y,w,h=z["pred_boxes"].astype(float).T
        boxes=np.clip(np.stack([x-w/2,y-h/2,x+w/2,y+h/2],axis=-1),0,1)
    require(len(boxes)==len(values)==900,"wrong proposal count")
    scores=np.stack([values[:,inds].min(axis=1) for _,inds in fields],axis=1)
    by_index={row["index"]:row for row in answer["rows"]}
    names=[word for word,_ in fields]
    ranks=np.argsort(-scores,axis=1,kind="stable")
    proposals=[]
    for j,b in enumerate(boxes):
        actual=by_index.get(j)
        if actual:
            # Keep the original pixel-to-fraction conversion for thresholded boxes.
            b=[min(1.,max(0.,v/s)) for v,s in zip(actual["xyxy"],[answer["width"],answer["height"]]*2)]
            require(set(actual["decoded"])==set(DECODERS[:-1]),"missing saved threshold")
        proposals.append(dict(index=j,query=qi,score=float(values[j].max()),box=list(map(float,b)),
            original=actual["decoded"] if actual else {},words=names,values=scores[j],rank=ranks[j]))
    return answer,proposals


def spelling(s):
    return s.lower().strip().strip(".")


def variant(evidence,proposals,cut,mode):
    inputs=[]
    for qi,src in enumerate(evidence):
        altered=[]
        for x in src["rows"]:
            row=proposals[qi][x["index"]]
            label=row["words"][row["rank"][0]] if mode=="winner" else x["decoded"][mode]
            altered.append(dict(x,decoded={"0.25":label}))
        inputs.append(dict(src,rows=altered))
    return r.detector_nodes(inputs,threshold=cut)[0]


def named(n,ps,top):
    labels=[n["label"]]
    if top:
        q,idx=n["raw_index"]
        p=ps[q][idx]
        for k in p["rank"][:top]:
            if p["values"][k]>.15 and p["words"][k] not in labels:
                labels.append(p["words"][k])
    return labels


def best_assignment(nodes,labels,targets):
    """Maximize count then total IoU, at most one target per original detection."""
    names=[{m.category({"label":x}) for x in lab} for lab in labels]
    require(len(names)==len(nodes),"lost a proposal")
    if not nodes or not targets:
        return {}
    overlaps=np.array([[m.iou(n["bbox"],x["bbox"]) if x["category"] in group else 0.
                        for x in targets] for n,group in zip(nodes,names)])
    scores=np.where(overlaps>=.5,overlaps+min(overlaps.shape)+1,0.)
    fitted=zip(*linear_sum_assignment(scores,maximize=True))
    return {targets[j]["id"]:nodes[i]["id"] for i,j in fitted if scores[i,j]>0}


def label(name):
    return m.category(dict(label=name))


def diagnosis(x,proposals,cut,nodes,assigned):
    possible=[]
    steps=Counter(named=1)
    for qi,ps in enumerate(proposals):
        right={k for k,name in enumerate(ps[0]["words"]) if label(name)==x["category"]}
        if not right:
            continue
        steps["vocabulary"]=1
        for p in ps:
            iou=m.iou(p["box"],x["bbox"])
            if iou<.5:
                continue
            steps["raw_box"]=1
            j,token=next((j,int(idx)) for j,idx in enumerate(p["rank"],1) if idx in right)
            rec=dict(query=qi,proposal=p["index"],iou=iou,box_score=p["score"],
                     word=p["words"][token],word_score=float(p["values"][token]),rank=j,
                     winner=p["words"][p["rank"][0]],decoded=p["original"])
            possible.append(rec)
            if p["score"]<=cut:
                continue
            steps["box_score"]=1
            text=spelling(p["original"]["0.25"])
            if text in p["words"] and label(text)==x["category"]:
                steps["word"]=1
    after=[n["id"] for n in nodes if m.category(n)==x["category"] and m.iou(n["bbox"],x["bbox"])>=.5]
    steps.update(kept=int(bool(after)),assigned=int(x["id"] in assigned))
    order=("named","vocabulary","raw_box","box_score","word","kept","assigned")
    require(all(steps[a]>=steps[b] for a,b in zip(order,order[1:])),"non-nested selection "+x["id"])
    highest=max(possible,key=lambda p:p["word_score"],default=None)
    above=[p for p in possible if p["box_score"]>cut]
    best=max(above,key=lambda p:p["word_score"],default=None)
    return dict(id=x["id"],category=x["category"],basis=x["box_basis"],name_basis=x["name_basis"],
                counts=steps,highest=highest,above=best,kept=after,assigned=assigned.get(x["id"]))

def collect():
    graphs,_=c.load_base("detector")
    by={(g["id"],g["condition"]):g for g in graphs}
    receipts={x["key"]:x for x in c.unpack(HERE.parent/"baseline/detector/receipts.jsonl.gz")}
    roots={p.name:p for p in ALL}
    refs,_=c.refs()
    seen=set()
    traces=[]
    cases=[]
    stages=defaultdict(Counter)
    totals=defaultdict(Counter)
    for i,ref in sorted(refs.items()):
        start=by[i,"R2-D"]
        require(len(start["receipts"])==6,"wrong number of D runs")
        raw,ps=[],[]
        for qi,key in enumerate(start["receipts"][:5]):
            ledger=receipts[key]
            require(key not in seen and ledger["task"].endswith("/"+str(qi)),"query reuse")
            seen.add(key)
            src,boxes=decode(roots[ledger["run"]],ledger,qi,start["image"])
            raw.append(src)
            ps.append(boxes)
        targets=[x for x in ref["nodes"].values() if x["category"]]
        for cut in CUTS:
            baseline=by[i,"R2-D" if cut==.30 else "R2-low"]
            require(baseline["receipts"][:5]==start["receipts"][:5],"threshold data changed")
            original=baseline["nodes"]
            assigned={k:v["id"] for k,v in m.typed_assignment(original,targets).items()}
            for x in targets:
                record=diagnosis(x,ps,cut,original,assigned)
                traces.append(dict(image=i,cut=cut,source=start["receipts"][:5],**record))
                for scope in ("*",x["category"]):
                    stages[ref["medium"],x["box_basis"],x["name_basis"],cut,scope].update(record["counts"])
            for mode in (*DECODERS,*TOP):
                if isinstance(mode,int):
                    name=f"fixed_plus_top{mode}"
                    nodes=original
                    top=mode
                else:
                    name=mode
                    nodes=variant(raw,ps,cut,mode)
                    top=0
                if mode=="0.25":
                    require(packed(nodes)==packed(original),"baseline changed "+i)
                labels=[named(n,ps,top) for n in nodes]
                hits=best_assignment(nodes,labels,targets)
                if not top:
                    actual={k:v["id"] for k,v in m.typed_assignment(nodes,targets).items()}
                    require(len(hits)==len(actual),"different matcher")
                    hits=actual
                gains=sorted(hits.keys()-assigned.keys())
                losses=sorted(assigned.keys()-hits.keys())
                require(not top or len(hits)>=len(assigned),"expanded vocabulary lost matches")
                counts=dict(images=1,eligible=len(targets),boxes=len(nodes),claims=sum(map(len,labels)),
                    location=len(m.assignment(nodes,list(ref["nodes"].values()))),
                    typed=len(hits),before=len(assigned),gained=len(gains),lost=len(losses))
                for scene in ("*",ref["scene"]):
                    totals[ref["medium"],scene,cut,name].update(counts)
                cases.append(dict(id=i,cut=cut,mode=name,graph=digest(baseline),gained=gains,lost=losses,
                         hits=hits,counts=counts,proposals=[dict(id=n["id"],raw=n["raw_index"],labels=y)
                                                         for n,y in zip(nodes,labels)]))
    require(len(seen)==120 and len(cases)==384 and len(traces)==624,"wrong detector panel")
    def archive(rows):
        return gzip.compress(b"".join(packed(r)+b"\n" for r in rows),mtime=0)
    files={"traces.jsonl.gz":archive(traces),"predictions.jsonl.gz":archive(cases),
           "stages.tsv":c.as_tsv([dict(medium=m,basis=b,names=n,cut=cut,category=k,**counts)
                     for (m,b,n,cut,k),counts in sorted(stages.items())]),
           "summary.tsv":c.as_tsv([dict(medium=m,scene=s,cut=cut,method=k,**counts)
                     for (m,s,cut,k),counts in sorted(totals.items())])}
    deps=[HERE/"PROTOCOL.md",Path(__file__),Path(m.__file__),Path(c.__file__),Path(r.__file__),
          EXP/"render3d_eval/scoring.py",EXP.parent/"015/isolation/replay.py",HERE.parent/"evaluation/lock.json",
          HERE.parent/"baseline/detector/receipt.json"]
    proof=dict(saved_queries=len(seen),images=len(refs),calls=0,sequence=digest(r.VOCAB),
               cases=len(cases),targets=len(traces),inputs={p.relative_to(ROOT).as_posix():sha(p) for p in deps},
               outputs={n:digest(raw) for n,raw in files.items()})
    files["receipt.json"]=packed(proof)+b"\n"
    return files


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    for name,blob in collect().items():
        save_or_check(HERE/"reports"/name,blob,args.save)
        print(name,digest(blob))
