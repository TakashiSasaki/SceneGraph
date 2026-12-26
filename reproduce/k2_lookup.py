"""Compare DINO sampling, geometry, confidence and candidate ceilings using exactly the same final questions."""
import argparse
from collections import Counter,defaultdict
import json
import sys

import k2_records as kd
from tum_lookup import check,unique,tsv,grouped,write_or_verify
sys.path.insert(0,str(kd.EX/"index_compare"))
import compare

SAMPLES=("K0","K1","K2","K4")
LEVELS=(1,2,3,4)
DS_COUNT={"tum":6,"ego":8}


def chunks(ds,items):
    inputs=kd.inputs(ds)
    groups=compare.bridge.segments(ds)
    questions=defaultdict(list)
    for q in kd.rows(kd.EX/("queries/"+ds+".jsonl")):
        questions[q["segment"]].append(q)
    check(len(groups)==DS_COUNT[ds] and groups.keys()==questions.keys(),"clips")
    check(len(inputs)==sum("K2"in f["selected"]for fs in groups.values()for f in fs),"frame count")
    for clip,frames in sorted(groups.items()):
        chosen=[f for f in frames if "K2"in f["selected"]]
        coll={f["frame_id"]:{k:items[f["frame_id"],k] for k in kd.ALL}for f in chosen}
        check(len(chosen)==len(coll) and all(("K2"in f["selected"])==("K4"in f["selected"])==
              bool({"K0","K1"}&set(f["selected"])) for f in frames),"selection mismatch")
        qs=questions[clip]
        check(len(unique(qs,"query_id"))==10 and all(q["at_ms"]==frames[-1]["t_ms"]for q in qs),
              "query clock")
        yield clip,frames,coll,qs


def record(entry,lookup):
    qs=entry["question"]
    state=entry[entry["selected"]]
    items=state["ranked"]
    top=items[0] if items else {}
    path=top.get("path",[])
    links=top.get("links",[])
    observed=links[0]if links else {}
    seen=top.get("last_seen_ms","-")
    frame=observed.get("frame_id","-")
    idx=observed.get("event_id","-")
    check(bool(items)==bool(links)and entry["top"]["state"]==state["state"]and
          len(links)==len(path)+int(bool(items)), "missing evidence")
    if top:
        check(seen==observed["t_ms"]==lookup[frame]and seen<=qs["at_ms"]and
              all(lookup[v["frame_id"]]==v["t_ms"]for v in links),"evidence time")
    return dict(clip=entry["clip"],condition=entry["condition"],sample=entry["sample"],
                level="I"+str(entry["level"]),intent="last"if entry["level"]==4 else "find",
                question=qs["query_id"],text=qs["text"],query_ms=qs["at_ms"],state=state["state"],
                returned=int(bool(items)),candidates=len(items),frame=frame,seen_ms=seen,
                age_ms=qs["at_ms"]-seen if top else "-",event=idx,name=top.get("name","-"),
                box=json.dumps(observed.get("bbox"),separators=(",",":")),
                depth=len(path),path=json.dumps(path,ensure_ascii=False,separators=(",",":")),
                issues="|".join(top.get("issues",[]))or "-",
                cited="|".join(v["event_id"]for v in links)or "-")


def panel(clip,frames,obs,qs):
    details=[]
    stats=[]
    for c in kd.ALL:
        for k in SAMPLES:
            part=compare.partition(clip,frames,obs,c,k)
            lookup={v["frame_id"]:v["t_ms"]for v in part["tasks"]}
            check(len(lookup)==len(part["tasks"])==part["outcomes"].get("ok"),"incomplete")
            answers=[record(a,lookup)for a in compare.results(part,qs)]
            check(len(answers)==len(qs)*len(LEVELS),"missing query")
            details+=answers
            objs=sum(len(obs[f][c]["nodes"])for f in lookup)
            accepted=sum(int(a.get("accepted",False))for a in part["associations"])
            groups=len(part["index"]["entities"])
            check(objs==groups+accepted and (k!="K4"or accepted==0),"association accounting")
            last=[v for v in answers if v["level"]=="I4"]
            states=Counter(x["state"]for x in last)
            stats.append(dict(clip=clip,condition=c,sample=k,frames=len(lookup),
                       oldest_ms=min(lookup.values()),last_ms=max(lookup.values()),boxes=objs,accepted=accepted,
                       tracks=groups,edge_count=sum(len(obs[f][c]["edges"])for f in lookup),
                       questions=len(qs),returned=sum(a["returned"]for a in last),confirmed=states["confirmed"],
                       ambiguous=states["ambiguous"],unknown=states["unknown"],
                       with_parent=sum(a["depth"]>0 for a in last)))
    return stats,details


def totals(stats,answers):
    by=grouped(stats,["condition","sample"])
    for (c,k,level),part in sorted(grouped(answers,["condition","sample","level"]).items()):
        tests=by[c,k]
        check(len(unique(part,"question"))==len(tests)*10,"question balance")
        states=Counter(r["state"]for r in part)
        returns=[r for r in part if r["returned"]]
        yield dict(condition=c,sample=k,level=level,intent=part[0]["intent"],clips=len(tests),
            **{n:sum(v[n]for v in tests)for n in ("frames","boxes","tracks","accepted","edge_count")},
            questions=len(part),returned=len(returns),confirmed=states["confirmed"],ambiguous=states["ambiguous"],
            unknown=states["unknown"],unknown_with_candidate=sum(r["state"]=="unknown"for r in returns),
            with_parent=sum(r["depth"]>0 for r in returns),
            older_than_5s=sum(r["age_ms"]>5000 for r in returns))


def switches():
    for c in kd.ALL:
        for k in ("K0","K1","K4"):
            yield "sampling"if k!="K4"else "tracking",c,k,c,"K2"
    for k in SAMPLES:
        for c in kd.ALL[1:]:
            yield {"R2-geo":"geometry","R2-low":"threshold","R2-cap12":"limit"}[c],"R2-D",k,c,k


def contrast(rows):
    lookup={k:unique(v,"question")for k,v in grouped(rows,["condition","sample","level"]).items()}
    for theme,a,s,b,t in switches():
        for n in LEVELS:
            level="I"+str(n)
            left,right=lookup[a,s,level],lookup[b,t,level]
            check(left.keys()==right.keys(),"pair questions")
            counts=Counter()
            for key,p in left.items():
                q=right[key]
                check((p["text"],p["clip"],p["query_ms"])==(q["text"],q["clip"],q["query_ms"]),"pair condition")
                counts[p["returned"],q["returned"]]+=1
                counts["status"]+=p["state"]!=q["state"]
                if p["returned"]and q["returned"]:
                    # R2 variants keep their high-scoring prefix. Require coordinates and name too.
                    same=all(p[k]==q[k]for k in ("event","box","frame","name"))
                    counts["event"]+=not same
                    counts["earlier"]+=q["seen_ms"]<p["seen_ms"]
                    counts["later"]+=q["seen_ms"]>p["seen_ms"]
                    counts["path"]+=p["path"]!=q["path"]
            yield dict(factor=theme,left=a,left_sample=s,right=b,right_sample=t,level=level,questions=len(left),
                  both=counts[1,1],left_only=counts[1,0],right_only=counts[0,1],neither=counts[0,0],
                  changed_top=counts["event"],earlier=counts["earlier"],later=counts["later"],
                  changed_path=counts["path"],changed_status=counts["status"])


def tables(ds):
    pred=list(kd.rows(kd.DEST/ds/"predictions.jsonl.gz"))
    items=kd.check_items(ds,pred)
    stats,answers=[],[]
    for clip,frames,obs,qs in chunks(ds,items):
        st,det=panel(clip,frames,obs,qs)
        stats+=st
        answers+=det
        print(clip,len(st),len(det),flush=True)
    check(len(unique(answers,"condition","sample","question","level"))==DS_COUNT[ds]*640,"result scope")
    comparisons=list(contrast(answers))
    check(len(comparisons)==96,"contrasts")
    return {"sampling.tsv":tsv(list(totals(stats,answers))),"sampling-pairs.tsv":tsv(comparisons),
            "history.tsv":tsv(stats),"answers.tsv.gz":tsv(answers)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("datasets",nargs="+",choices=tuple(DS_COUNT))
    p.add_argument("--save",action="store_true")
    opts=p.parse_args()
    for dataset in opts.datasets:
        write_or_verify(kd.DEST/dataset,tables(dataset),opts.save)
