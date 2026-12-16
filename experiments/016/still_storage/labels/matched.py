"""Hold the number of proposals at the baseline per image, check point-query retrieval separately."""
from collections import Counter,defaultdict
import argparse
import gzip
from pathlib import Path

import replay as d
from replay import c,m,require,packed,digest,sha,read,save_or_check,HERE,ROOT


def probe(q,target,nodes,labels):
    """Use the query only for ranking. Compute overlap with the target after ranking."""
    require(len(labels)==len(nodes),"lost proposal")
    subset=[]
    for n,words in zip(nodes,labels):
        for word in words:
            if d.label(word)==q["label"]:
                subset.append(dict(n,label=word))
                break
    ordered=m.rank_query(subset,q["label"],q["code"],q["hint"])
    require(len(ordered)==len(set(ordered))==len(subset),"duplicate ranks")
    boxes={x["id"]:x["bbox"] for x in subset}
    valid=[k for k in ordered if m.iou(boxes[k],target["bbox"])>=.5]
    rank=ordered.index(valid[0])+1 if valid else None
    return dict(question=q["id"],returned=ordered,matching=valid,first_rank=rank,
        counts=dict(n=1,offered=len(ordered),has_list=int(bool(ordered)),any_hit=int(bool(valid)),
                    hit1=int(rank==1),hit3=int(bool(rank and rank<=3))))


def generate():
    folder=HERE/"reports"
    receipt=read(folder/"receipt.json")
    require(all(sha(ROOT/k)==v for k,v in receipt["inputs"].items()) and
            all(sha(folder/k)==v for k,v in receipt["outputs"].items()),"changed first analysis")
    source={(x["id"],x["cut"],x["mode"]):x for x in c.unpack(folder/"predictions.jsonl.gz")}
    require(len(source)==receipt["cases"],"different predictions")
    gs,_=c.load_base("detector")
    receipts={x["key"]:x for x in c.unpack(HERE.parent/"baseline/detector/receipts.jsonl.gz")}
    roots={p.name:p for p in d.ALL}
    truth,qs=c.refs()
    questions={q["image"]:q for q in qs if q["kind"]=="where"}
    require(len(questions)==len(truth)==24,"different questions")
    series=defaultdict(Counter)
    detail=[]
    for g in gs:
        if g["condition"] not in ("R2-D","R2-low"):
            continue
        i=g["id"]
        ref=truth[i]
        targets=[x for x in ref["nodes"].values() if x["category"]]
        q=questions[i]
        cut=.2 if g["condition"]=="R2-low" else .3
        raw,ps=[],[]
        for qi,key in enumerate(g["receipts"][:5]):
            ledger=receipts[key]
            src,boxes=d.decode(roots[ledger["run"]],ledger,qi,g["image"])
            raw.append(src)
            ps.append(boxes)
        base=g["nodes"]
        cap=len(base)
        winner=d.variant(raw,ps,cut,"winner")
        require([n["score"] for n in winner]==sorted((n["score"] for n in winner),reverse=True),"order")
        chosen=set(source[i,cut,"0.25"]["hits"])
        for code,nodes in (("0.25",base),("winner",winner),("limited",winner[:cap]),("fixed_plus_top2",base)):
            top=2 if code=="fixed_plus_top2" else 0
            labels=[d.named(n,ps,top) for n in nodes]
            assignments=d.best_assignment(nodes,labels,targets)
            if not top:
                assignments={k:x["id"] for k,x in m.typed_assignment(nodes,targets).items()}
            if code!="limited":
                saved=source[i,cut,code]
                projected=[dict(id=n["id"],raw=n["raw_index"],labels=a) for n,a in zip(nodes,labels)]
                require(saved["graph"]==digest(g) and saved["proposals"]==projected and
                        saved["hits"]==assignments,"prior scores do not match")
            ans=probe(q,ref["nodes"][q["target"]],nodes,labels)
            stats=dict(cap=cap,under=int(len(nodes)<cap),boxes=len(nodes),names=sum(map(len,labels)),
                       matched=len(assignments),added=len(assignments.keys()-chosen),
                       lost=len(chosen-assignments.keys()),**ans["counts"])
            for group in ("*",ref["scene"]):
                series[ref["medium"],group,cut,code].update(stats)
            detail.append(dict(image=i,cut=cut,code=code,answer=ans,stats=stats,matched=assignments,
                               prefix_of="winner" if code=="limited" else code))
    require(len(detail)==192,"missing questions")
    totals=[dict(medium=m,scene=scene,cut=cut,method=k,**x) for (m,scene,cut,k),x in sorted(series.items())]
    out={"matched.tsv":c.as_tsv(totals),
         "questions.jsonl.gz":gzip.compress(b"".join(packed(r)+b"\n" for r in detail),mtime=0)}
    meta=dict(baseline=sha(folder/"receipt.json"),code=sha(Path(__file__)),plan=sha(HERE/"MATCHED.md"),
              tests=len(detail),sha256={k:digest(v) for k,v in out.items()})
    out["matched.json"]=packed(meta)+b"\n"
    return out


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    opt=cli.parse_args()
    for name,blob in generate().items():
        save_or_check(HERE/"reports"/name,blob,opt.save)
        print(name,digest(blob))
