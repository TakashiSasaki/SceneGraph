"""Measure the distance to the latest *annotation*, without equating unlabelled frames with absence."""
import argparse
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import numpy as np

import retrieve as r
from retrieve import HERE, digest, sha, packed, check, replay
import scoring as s
import assess

SEED = 20261215
DRAWS = 10_000
WINDOWS = {"exact":0,"second":1_000_000,"three":3_000_000,"any":float("inf")}


def assess_one(q,annotations,clock,rule):
    end = q["end_frame"]
    check(q["at_us"]==clock[end] and q["selected"]==[k for k in s.grid(len(clock)) if k<=end],"wrong prefix")
    refs = {f:[a for a in annotations[f].values() if a["label"]==q["label"]]
            for f in sorted(annotations) if f<=end}
    refs = {f:objects for f,objects in refs.items() if objects}
    last = max(refs,default=None)
    time = clock[last] if last is not None else None
    selected = set(q["selected"])
    offered = [f for f in refs if f in selected]
    close = [f for f in offered if time-clock[f]<=1_000_000]
    rows = []
    for i,v in enumerate(q["orders"][rule],1):
        f = v["frame"]
        check(f in selected and clock[f]==v["t_us"]<=q["at_us"] and f not in q["failures"], "future or failed")
        options = sorted([(s.iou(v["bbox"],a["bbox"]),a["track"]) for a in refs.get(f,[])],reverse=True)
        overlap,track = options[0] if options else (None,None)
        known = overlap is not None and overlap>=.5
        diff = time-clock[f] if time is not None else None
        rows.append(dict(rank=i,frame=f,node=v["node"],track=track,overlap=overlap,gap_us=diff,matched=known,
                         **{k:known and 0<=diff<=bound for k,bound in WINDOWS.items()}))
    key = {k:q[k] for k in ("clip","limit","condition","label","end_frame","at_us")}
    top = rows[0] if rows else {}
    nearest = next((row for row in rows if row["second"]),None)
    report = dict(**key,rule=rule,positive=last is not None,last=last,last_us=time,opportunity=bool(close),
                  exact_opportunity=last in selected,within_second_frames=len(close),failed=len(q["failures"]),
                  candidates=len(rows),first=top.get("frame"),first_id=top.get("node"),first_iou=top.get("overlap"),
                  first_track=top.get("track") if top.get("matched") else None,
                  first_gap_us=top.get("gap_us"),rank_second=nearest["rank"] if nearest else None,
                  matched_frame=nearest["frame"] if nearest else None,matched_track=nearest["track"] if nearest else None)
    report.update({f"{k}_{n}":any(z[k] for z in rows[:n]) for k in WINDOWS for n in (1,3)})
    report["reason"] = ("no_annotation" if last is None else "top1" if report["second_1"] else
                        "outside_top1" if nearest else "no_near_sample" if not close else
                        "no_matching_detection" if rule!="moments" else "no_matching_moment")
    return report


def evaluate(queries,annotations,times):
    rows = []
    for q in queries:
        rows.extend(assess_one(q,annotations[q["clip"]],times[q["clip"]],method) for method in r.RULES)
    return rows


def counts(rows):
    good = [a for a in rows if a["positive"]]
    other = [a for a in rows if not a["positive"]]
    reasons = Counter(a["reason"] for a in good)
    fields = [f"{k}_{n}" for k in WINDOWS for n in (1,3)]+["exact_opportunity","opportunity"]
    return dict(n=len(good),unlabelled=len(other),unverified_offer=sum(b["candidates"]>0 for b in other),
                answered=sum(b["candidates"]>0 for b in good),**{k:sum(b[k] for b in good) for k in fields},
                no_near_sample=reasons["no_near_sample"],no_match=reasons["no_matching_detection"]+
                reasons["no_matching_moment"],lost_rank=reasons["outside_top1"])


def summarize(rows):
    groups = defaultdict(list)
    for a in rows:
        for label in ("all",a["label"]):
            groups[a["limit"],a["condition"],a["rule"],label].append(a)
    for (limit,c,rule,label),group in sorted(groups.items()):
        yield dict(limit=limit,condition=c,rule=rule,label=label,**counts(group))


def bootstrap(clips):
    rng = np.random.default_rng(SEED)
    return rng.multinomial(len(clips),np.full(len(clips),1/len(clips)),size=DRAWS)


def paired(left,right,clips,weights,metric):
    check(left.keys()==right.keys(),"different positive questions")
    den,gain,loss = Counter(),Counter(),Counter()
    for clip,key in left:
        a,b = left[clip,key][metric],right[clip,key][metric]
        den[clip] += 1
        gain[clip] += int(b and not a)
        loss[clip] += int(a and not b)
    total = np.array([den[k] for k in clips])
    diff = np.array([gain[k]-loss[k] for k in clips])
    n = weights @ total
    valid = n>0
    bounds = np.percentile(100*(weights@diff)[valid]/n[valid],[2.5,97.5])
    return dict(n=len(left),gain=sum(gain.values()),loss=sum(loss.values()),delta=int(diff.sum()),
                diff_pp=round(100*int(diff.sum())/len(left),2),lo=round(float(bounds[0]),2),
                hi=round(float(bounds[1]),2),draws=int(valid.sum()))


def contrasts(rows):
    clips = sorted({a["clip"] for a in rows})
    weights = bootstrap(clips)
    groups = defaultdict(dict)
    for a in rows:
        if a["positive"]:
            group = groups[a["limit"],a["condition"],a["rule"]]
            key = a["clip"],a["label"]
            check(key not in group,"question collision")
            group[key] = a
    for limit in r.DEADLINES:
        studies = [(c,"latest",d,"latest") for c,d in combinations(r.CONDITIONS,2)]
        studies += [(c,"latest",c,rule) for c in r.CONDITIONS for rule in ("moments","score")]
        for c,m,d,h in studies:
            for metric in ("second_1","second_3"):
                yield dict(limit=limit,base=c,base_rule=m,test=d,test_rule=h,metric=metric,
                           **paired(groups[limit,c,m],groups[limit,d,h],clips,weights,metric))


def calculate(save=False):
    pred,qs,plan = r.run(False)
    refs = assess.refs()
    times = s.official_timeline(refs)
    s.index(pred,refs,times)
    check({k:list(v.values()) for k,v in times.items()}==r.times(),"timeline")
    annotations = {x["video"]:s.references(x)[0] for x in refs}
    rows = evaluate(qs,annotations,times)
    summary = list(summarize(rows))
    comparisons = list(contrasts(rows))
    check(len(rows)==3000 and len(summary)==144 and len(comparisons)==56,"scope")
    for a in summary:
        check(a["n"]==a["second_1"]+a["lost_rank"]+a["no_match"]+a["no_near_sample"]
              and a["exact_1"]<=a["second_1"]<=a["second_3"]<=a["opportunity"],"totals")
    files = {"queries.tsv.gz":s.encode(rows,compress=True),"summary.tsv":s.encode(summary),
             "paired.tsv":s.encode(comparisons)}
    proof = dict(retrieval=digest(plan),positive_reference=sha(assess.TRUTH),seed=SEED,replicates=DRAWS,
                 numpy=np.__version__,code={p.name:sha(p) for p in (Path(__file__),Path(s.__file__),Path(assess.__file__))},
                 files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(proof)+b"\n"
    replay.store(files,HERE/"tables",save)
    print(s.encode([x for x in summary if x["rule"]=="latest" and x["label"]=="all"]).decode())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    calculate(parser.parse_args().save)
