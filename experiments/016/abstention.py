"""Post-hoc, fixed label/image agreement policies using previously saved ranks."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
from frames import HERE,lines,load,save,digest
from bridge import LEXICON
from history import norm
from rank_report import negatives,paired

POLICIES=["broad","literal","image-first","image-top3","broad-image-first","broad-image-top3",
          "literal-image-first","literal-image-top3","broad-fusion","literal-fusion"]


def decide(queries,nodes,records):
    by_frame=defaultdict(list)
    for r in records:
        if r["level"]=="I2":
            by_frame[queries[r["query_id"]]["segment"]].append(r)
    for segment,rows in by_frame.items():
        classes=defaultdict(dict)
        for r in rows:
            for s in r["scores"]:
                classes[s["region"]][r["query_id"]]=s["photo"]
        if len(rows)!=10:
            raise ValueError("expected all ten probes")
        vision={k:sorted(v,key=lambda word:(-v[word],word)) for k,v in classes.items()}
        for r in rows:
            q=r["query_id"]
            target=queries[q]["text"].removesuffix("はどこ")
            name=norm(LEXICON[target][0])
            orders=r["order"]
            broad=set(orders["lexical"])
            literal={i for i in broad if norm(nodes[i]["label"])==name}
            for policy in POLICIES:
                ids=list(orders["fusion"] if "fusion" in policy else
                         orders["siglip"] if "image" in policy else orders["lexical"])
                if policy.startswith("broad"):
                    ids=[i for i in ids if i in broad]
                elif policy.startswith("literal"):
                    ids=[i for i in ids if i in literal]
                if "image" in policy:
                    cutoff=3 if "top3" in policy else 1
                    ids=[i for i in ids if q in vision[i][:cutoff]]
                yield dict(query_id=q,method=policy,region_ids=ids)


def build(folder,out):
    out.mkdir(parents=True,exist_ok=True)
    raw=folder/"regions.jsonl"
    nodes=list(lines(raw))
    queries={q["query_id"]:q for q in lines(HERE/"queries/public.jsonl")}
    sources=[r for r in lines(folder/"artifacts.jsonl") if r["path"].endswith("ranks.jsonl")]
    config=dict(source=folder.name,version=1,posthoc=True,labels=POLICIES,code=digest(Path(__file__)),
                candidates=digest(raw),queries=digest(HERE/"queries/public.jsonl"),
                inputs={r["path"]:r["sha256"] for r in sources})
    def freeze(name,rows,many=False):
        p=out/name
        if p.exists():
            if (list(lines(p)) if many else load(p))!=rows:
                raise ValueError("different "+name)
        else:
            save(p,rows,many=many)
    freeze("protocol.json",config)
    all_rows=[]
    for r in sources:
        path=folder/r["path"]
        if digest(path)!=r["sha256"]:
            raise ValueError("corrupt input")
        cond=r["task_id"].split("/")[1]
        all_rows.extend(dict(condition=cond,**v) for v in decide(queries,nodes,lines(path)))
    freeze("decisions.jsonl",all_rows,many=True)
    # Join annotations only after the decisions are committed.
    from measure import public_truth,QUERY
    from evaluate import iou
    gts=defaultdict(list)
    for gt in public_truth():
        for fid,box in gt["boxes"].items():
            gts[fid,gt["name"]].append(box)
    neg=negatives(queries)
    counters=defaultdict(Counter)
    hits=defaultdict(dict)
    for r in all_rows:
        k=r["condition"]+"/"+r["method"]
        qid=r["query_id"]
        q=queries[qid]
        ids=r["region_ids"]
        ctr=counters[k]
        ctr.update(asked=1,returned=bool(ids))
        if qid in neg:
            ctr.update(negative=1,negative_returned=bool(ids))
        boxes=gts[q["segment"]+":00000000",QUERY[q["text"].removesuffix("はどこ")]]
        if not boxes:
            continue
        matches=[max(iou(nodes[i]["bbox"],box) for box in boxes)>=.5 for i in ids]
        hits[k][qid]=any(matches[:1])
        ctr.update(n=1,top1=any(matches[:1]),top3=any(matches[:3]),abstained=not bool(ids))
    report={k:dict(v,paired=paired(hits[k.split("/")[0]+"/broad"],hits[k],queries)) for k,v in counters.items()}
    freeze("report.json",report)
    for k,v in counters.items():
        if k.startswith("R2-D/"):
            print(k,v["top1"],v["top3"],v["negative_returned"],v["abstained"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("out")
    a=p.parse_args()
    build(HERE/"runs"/a.run,Path(a.out))
