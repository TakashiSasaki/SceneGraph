"""Audit actual requests and freeze prediction-only counts before reading development labels."""
import argparse
from collections import Counter,defaultdict
import json
from trial import (HERE,MEDIA,DEST,RUN,CODES,need,digest,sha,lines,store,preflight,parent,read)
from trace_graph import verify


def score_row(row,doc,assign):
    need(all(doc[k]==row[k] for k in ("frame_id","sha256","id")),"foreign frame")
    truth = doc["quantity"]
    support_nodes = {n["id"]:n for n in row["nodes"]}
    for rule,choice in row["counts"].items():
        if rule=="graph":
            continue
        count,ids = choice["count"],choice["support"]
        returned = count is not None
        exact = count==truth
        pairs = None
        if ids is not None:
            need(len(ids)==len(set(ids))==count,"support count drift")
            nodes = [support_nodes[k] for k in ids]
            pairs = {str(c):assign(doc["objects"],nodes,c) for c in (.30,.50,.70)}
        yield dict(tag=row["tag"],condition=row["condition"],rule=rule,state=choice["state"],
                   frame_id=doc["frame_id"],id=doc["id"],scene=doc["scene"],view=doc["view"],
                   selection=doc["selection"],expected=truth,task_id=row["task_id"],outcome=row["outcome"],
                   count=count,returned=returned,exact=exact,support=ids,localization=pairs,
                   supported_exact=(exact and len(pairs["0.5"]["pairs"])==count) if pairs is not None else None,
                   absolute_error=abs(count-truth) if returned else None)


def summarize(group):
    numeric = [x for x in group if x["returned"]]
    direct = group[0]["rule"]=="direct"
    available = [x for x in group if x["localization"] is not None]
    return dict(n=len(group),statuses=Counter(x["state"] for x in group),
                available=len(numeric),all_instances=sum(x["expected"] for x in group),
                expected_returned=sum(x["expected"] for x in numeric),proposed=sum(x["count"] for x in numeric),
                mae=sum(x["absolute_error"] for x in numeric)/len(numeric) if numeric else None,
                zero=sum(x["count"]==0 for x in numeric),exact=sum(x["exact"] for x in numeric),
                covered=None if direct else {cut:sum(len(x["localization"][cut]["pairs"]) for x in available)
                                             for cut in ("0.3","0.5","0.7")},
                unassigned=None if direct else sum(len(x["localization"]["0.5"]["unassigned"]) for x in available),
                supported_exact=None if direct else sum(x["supported_exact"] for x in available))


def contrasts():
    for m in "QG":
        direct = "C-"+m+"/direct"
        one = "R1-"+m
        yield "R2-D/all",direct
        for c in [k for k in CODES if k.endswith("-"+m) and not k.startswith("C-")]:
            yield c+"/all",c+"/inside"
            yield c+"/inside",c+"/inside_or_on"
            for mode in ("/all","/inside"):
                yield direct,c+mode
                if c!=one:
                    yield one+mode,c+mode
        for mode in ("/all","/inside"):
            yield "R6-noD-"+m+mode,"R6-withD-"+m+mode
        yield "R2-D/all","R3-"+m+"/all"
    yield "C-Q/direct","C-G/direct"


def compare(a,b):
    need(a["id"]==b["id"] and a["expected"]==b["expected"],"unpaired comparison")
    common = a["returned"] and b["returned"]
    delta = b["absolute_error"]-a["absolute_error"] if common else None
    gain,loss = None,None
    if common and a["localization"] is not None and b["localization"] is not None:
        left,right = [{p["object_id"] for p in x["localization"]["0.5"]["pairs"]} for x in (a,b)]
        gain,loss = sorted(right-left),sorted(left-right)
    return dict(id=a["id"],view=a["view"],common=common,error_change=delta,
                decreased=common and delta<0,increased=common and delta>0,
                exact_gained=common and b["exact"] and not a["exact"],
                exact_lost=common and a["exact"] and not b["exact"],
                became_unavailable=a["returned"] and not b["returned"],
                became_available=not a["returned"] and b["returned"],gained=gain,lost=loss)


def paired(group):
    change = [r["error_change"] for r in group if r["common"]]
    loc = [r for r in group if r["gained"] is not None]
    return dict(n=len(group),compared=len(change),error_change=sum(change)/len(change) if change else None,
                gained=sum(len(r["gained"]) for r in loc) if loc else None,
                lost=sum(len(r["lost"]) for r in loc) if loc else None,
                **{k:sum(r[k] for r in group) for k in ("decreased","increased","exact_gained","exact_lost",
                                                       "became_unavailable","became_available")})


def build(rows,docs,assign):
    scores = [r for row in rows for r in score_row(row,docs[row["id"]],assign)]
    groups = defaultdict(list)
    table = {}
    for r in scores:
        key = r["condition"]+"/"+r["rule"]
        need((key,r["id"]) not in table,"duplicate score")
        table[key,r["id"]] = r
        groups[r["tag"]+"/"+key].append(r)
        groups[r["tag"]+"/"+r["view"]+"/"+key].append(r)
    need(len(scores)==33*len(docs),"missing responses")
    changes = []
    combined = defaultdict(list)
    for left,right in contrasts():
        for ident in sorted(docs):
            a,b = table[left,ident],table[right,ident]
            delta = dict(tag=a["tag"],before=left,after=right,**compare(a,b))
            changes.append(delta)
            combined[a["tag"]+"/"+left+" -> "+right].append(delta)
    return scores,changes,{k:summarize(v) for k,v in groups.items()},{k:paired(v) for k,v in combined.items()}


def check_baseline(scores):
    """Require reference assignment IDs and count errors to agree with the archived DINO report."""
    proof = {}
    for tag in parent.SPECS:
        f = MEDIA/"reports"/parent.planning(tag)["run"]
        summary = read(f/"summary.json")
        need(summary["details"]==sha(f/"details.jsonl"),"different DINO score detail")
        ref = {x["id"]:x for x in map(json.loads,(f/"details.jsonl").read_bytes().splitlines()) if x["condition"]=="R2-D"}
        selected = [r for r in scores if r["tag"]==tag and r["condition"]=="R2-D"]
        need(len(selected)==len(ref)==parent.SPECS[tag][0] and
             all(x["localization"]==ref[x["id"]]["scores"] and
                 x["absolute_error"]==ref[x["id"]]["absolute_error"] for x in selected),"DINO baseline drift")
        proof[tag] = sha(f/"summary.json")
    return proof


def main(save):
    cfg,anchors = preflight()
    rows,pin = verify(DEST,cfg,anchors)
    folder = HERE/"reports"/RUN
    frozen = lines(rows)
    store(folder/"observed.jsonl",frozen,save)
    # The input-only record is now sealed. Only this section can see inventory or masks.
    import bin_eval as evaluation
    docs = {}
    for tag in parent.SPECS:
        refs = evaluation.after(tag,parent.planning(tag))
        need(not (docs.keys()&refs.keys()),"ambiguous labels")
        docs.update(refs)
    scores,changes,groups,comparisons = build(rows,docs,evaluation.assign)
    baseline = check_baseline(scores)
    files = {"scores.jsonl":lines(scores),"changes.jsonl":lines(changes),"observed.jsonl":frozen}
    data = dict(scope="development",run=RUN,proof=pin,dino_score=baseline,truth=evaluation.GOLD,
                calls=Counter(row["evidence"]["call_status"] for row in rows),
                hashes={name:digest(blob) for name,blob in files.items()},groups=groups,comparisons=comparisons)
    files["summary.json"] = (json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    for name,blob in files.items():
        store(folder/name,blob,save)
    need({x.name for x in folder.iterdir()}==set(files),"extra report files")
    print("verified",RUN,len(scores),len(changes),data["calls"],digest(files["summary.json"]),flush=True)
    for k,g in groups.items():
        if k.count("/")==2 and k.endswith(("/inside","/direct")):
            print(k,g["available"],"/",g["n"],"returned",g["exact"],"exact",g["mae"],"MAE")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    main(p.parse_args().save)
