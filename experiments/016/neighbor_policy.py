"""Post hoc abstention for missing neighbours and competing labels in shelf images."""
import argparse
from collections import Counter,defaultdict
import gzip
import json
from pathlib import Path
import render_neighbors as n
from render_neighbors import HERE,ROOT,NAME,sha,packed,read,require,digest,s,stored,iou

GAPS=[None,1.25,1.5,2.,3.]
POLICIES=["score","same","book","shelfbook","shelfbook10","shelfbook20"]


def anchor(nodes,ident):
    x=nodes[ident]
    overlaps=[h for h in nodes.values() if iou(x["bbox"],h["bbox"])>=.5]
    best=max(overlaps,key=lambda h:h["score"])
    book=max((h for h in overlaps if h["label"]=="book"),key=lambda h:h["score"],default=None)
    shelf=any(h["label"]=="bookshelf" for h in nodes.values())
    values={"score":x["label"],"same":x["label"] if len({h["label"] for h in overlaps})==1 else None}
    for mode,bound in [("book",1.),("shelfbook",1.),("shelfbook10",.10),("shelfbook20",.20)]:
        use=(mode=="book" or shelf) and book is not None and best["score"]-book["score"]<=bound
        values[mode]="book" if use else x["label"]
    return dict(raw=ident,labels=values,alternatives=[h["id"] for h in overlaps],shelf=shelf)


def spacing(x,y):
    # Ignore the camera scale by normalising centre distance with mean object width.
    l,_,r,_=x
    a,_,b,_=y
    require(r>l and b>a,"empty box")
    return abs(a+b-l-r)/(r-l+b-a)


def planned():
    lock=read(ROOT/"lock.json")
    require(sha(ROOT/"graphs.jsonl.gz")==lock["predictions"],"changed proposals")
    for raw in gzip.decompress((ROOT/"graphs.jsonl.gz").read_bytes()).splitlines():
        r=json.loads(raw)
        if not r["nearby"]:
            continue
        row=r["nearby"]["row_nms/front"]
        ids=[i for group in row["rows"] for i in group]
        nodes=r["nodes"]
        yield dict(clip=r["clip"],frame=r["frame"],time=r["t_ms"],condition=r["condition"],
                   labels={i:anchor(nodes,i) for i in ids},nodes={i:nodes[i] for i in ids},
                   pairs=[dict(a=a,b=b,rank=rank,distance=spacing(nodes[a]["bbox"],nodes[b]["bbox"]))
                          for a,_,b,rank in row["pairs"]])


def freeze(check):
    trials=list(planned())
    require(len(trials)==144,"incomplete")
    blob=gzip.compress(b"".join(packed(r)+b"\n" for r in trials),mtime=0)
    plan=packed(dict(code=sha(Path(__file__)),source=sha(ROOT/"lock.json"),records=digest(blob),
                     cutoffs=GAPS,policies=POLICIES))+b"\n"
    if check:
        require((ROOT/"policy.json").read_bytes()==plan and (ROOT/"policy.jsonl.gz").read_bytes()==blob,"ranking change")
    else:
        stored(ROOT/"policy.jsonl.gz",blob)
        stored(ROOT/"policy.json",plan)
    return trials


def score(trials):
    truth={clip:s.reference(clip) for clip in n.SHELVES}
    base=read(HERE/"measurements/neighbor-replay-v1.json")
    require(sha(ROOT/"after.jsonl.gz")==base["details"],"evaluation drift")
    comparisons={(x["frame"],x["condition"]):x for x in map(json.loads,gzip.decompress(
        (ROOT/"after.jsonl.gz").read_bytes()).splitlines()) if x["mode"]=="row_nms"}
    counts=defaultdict(Counter)
    detail=[]
    for r in trials:
        clip,c=r["clip"],r["condition"]
        f=truth[clip][r["frame"]]
        mapping=s.correspondence(r,f)
        prior=comparisons.pop((r["frame"],c))
        require(mapping==prior["after"],"changed object assignment")
        per=defaultdict(Counter)
        for p,q in zip(r["pairs"],prior["pairs"],strict=True):
            a,b=p["a"],p["b"]
            x,y,tag=q["current"]
            require(q["a"]==a and q["b"]==b and mapping[a]==x and mapping[b]==y,"wrong correspondence")
            expected=[f["inv"][k]["category"] for k in (x,y)]
            for policy in POLICIES:
                names=[r["labels"][k]["labels"][policy] for k in (a,b)]
                confident=None not in names
                exact=tag=="ok" and names==expected
                for gap in GAPS:
                    key=f"{policy}/{gap}"
                    cell=per[key]
                    cell["all"]+=1
                    if gap is not None and p["distance"]>gap:
                        cell["refused"]+=1
                        cell["lost_position"]+=int(tag=="ok")
                        continue
                    cell["proposed"]+=1
                    cell["position"]+=int(tag=="ok")
                    cell["intervening"]+=int(tag=="nonconsecutive")
                    cell["named"]+=int(confident)
                    cell["named_ok"]+=int(exact)
                    cell["named_error"]+=int(confident and not exact)
            detail.append(dict(clip=clip,frame=r["frame"],condition=c,a=a,b=b,x=x,y=y,
                               category=expected,position=tag,spacing=p["distance"]))
        for k,m in per.items():
            for group in ("all","books" if int(clip[1:])>3 else "shelf"):
                counts[f"{c}/{group}/{k}"].update(m)
    require(not comparisons,"missing")
    for c in n.COND:
        for group in ("all","books","shelf"):
            src=base["counts"][c+"/row_nms/"+group]
            ref=counts[f"{c}/{group}/score/None"]
            require((src["proposed"],src["ok"],src.get("both_labels",0))==
                    (ref["all"],ref["position"],ref["named_ok"]),"baseline drift")
    blob=gzip.compress(b"".join(packed(r)+b"\n" for r in detail),mtime=0)
    stored(ROOT/"policy-scores.jsonl.gz",blob)
    report=dict(plan=sha(ROOT/"policy.json"),assignment=sha(HERE/"measurements/neighbor-replay-v1.json"),
                details=digest(blob),counts=counts)
    stored(HERE/"measurements/neighbor-policy-v1.json",packed(report)+b"\n")
    for k,m in counts.items():
        if k.startswith("R2-low/all/") and (k.endswith("/None") or "/score/" in k):
            print(k,m["proposed"],m["position"],m["intervening"],m["named"],m["named_ok"],m["named_error"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["predict","score"])
    args=p.parse_args()
    proposals=freeze(args.stage=="score")
    if args.stage=="score":
        score(proposals)
