"""Verify the prediction-only selection, then score against published visible instances."""
import argparse
import gzip
import json
from collections import Counter

from choose_limits import (HERE,COUNTS,GRAPH,ROOT,MODELS,POLICIES,trial,generate,read,sha,digest,
                           packed,lines,store,need)

OUT = HERE/"results"


def explain(parent,kept,matched,expected):
    """The best subset of size k can retain min(k,M) of a maximum matching of size M."""
    best = min(kept,parent)
    need(0<=matched<=best<=parent<=expected,"invalid subset match")
    state = ("missing_position" if parent<expected else "count_too_small" if kept<expected
             else "count_too_large" if kept>expected else
             "ranking_lost_position" if matched<expected else "joint")
    return dict(reason=state,ceiling=best,cap_loss=parent-best,rank_loss=best-matched)


def score(entries,dino,scorer):
    be = scorer.be
    docs = {}
    for tag in trial.parent.SPECS:
        refs = be.after(tag,trial.parent.planning(tag))
        need(not docs.keys() & refs.keys(),"duplicate reference")
        docs.update(refs)
    path = COUNTS/"reports-v1"/"details.jsonl.gz"
    old = read(path.with_name("receipt.json"))
    need(old["files"][path.name]==sha(path),"wrong baseline results")
    with gzip.open(path,"rb") as f:
        previous = {(r["id"],r["policy"]):r for r in map(json.loads,f)
                    if r["condition"]=="R2-D" and r["policy"] in POLICIES}
    need(len(previous)==60 and dino.keys()==docs.keys(),"different references")
    details = {}
    for entry in entries:
        ident,policy,model = (entry[k] for k in ("id","policy","model"))
        raw = dino[ident]
        trace = entry["trace"]
        kept = trace["kept"]
        nodes = [raw["nodes"][i] for i in kept] if kept is not None else None
        need(entry["output"]==digest(nodes) and entry["before"]==digest(raw["nodes"]) and
             all(raw[k]==entry[k] for k in ("id","frame_id","sha256","tag")) and
             ((nodes is not None)==(entry["status"]=="ok")),"mismatched selected subset")
        pred = dict(id=ident,frame_id=entry["frame_id"],sha256=entry["sha256"],outcome=entry["status"],
                    nodes=nodes or [],count=len(nodes) if nodes is not None else None)
        row = be.score(pred,docs[ident])
        baseline = previous[ident,policy]
        if model=="base":
            need(all(row[k]==baseline[k] for k in row) and entry["selected_ids"]==baseline["selected_ids"],
                 "baseline changed "+ident)
        ids = scorer.hits(row)
        diag = None
        if row["successful"]:
            diag = explain(len(scorer.hits(baseline)),row["count"],len(ids),row["expected"])
            need((diag["reason"]=="joint")==row["supported_exact"],"joint mismatch")
        details[ident,policy,model] = dict(row,policy=policy,model=model,source=entry["tag"],
                                       requested=trace["requested"],deficit=trace["deficit"],
                                       selected=entry["selected_ids"],matched=len(ids) if diag else None,
                                       diagnosis=diag)
    return details


def compare(a,b):
    need((a["id"],a["policy"],a["expected"])==(b["id"],b["policy"],b["expected"]),"unpaired image")
    common = a["successful"] and b["successful"]
    out = dict(source=a["source"],scene=a["scene"],view=a["view"],image=a["id"],policy=a["policy"],
               left=a["model"],right=b["model"],common=common,truth=b["expected"],
               count_before=a["count"],requested=b["requested"],count_after=b["count"],
               matched_before=a["matched"],matched_after=b["matched"])
    fields = dict(error_change=None,exact_change=None,matched_change=None,joint_change=None,
                  extra_change=None,reason=None)
    if common:
        fields = dict(error_change=b["absolute_error"]-a["absolute_error"],
                      exact_change=b["count_exact"]-a["count_exact"],
                      matched_change=b["matched"]-a["matched"],
                      joint_change=b["supported_exact"]-a["supported_exact"],
                      extra_change=(b["count"]-b["matched"])-(a["count"]-a["matched"]),
                      reason=b["diagnosis"]["reason"])
    return dict(out,**fields)


def summary(rows,be):
    ok = [r for r in rows if r["successful"]]
    counts = be.summarize(rows)
    matched = counts["covered"]["0.5"]
    reasons = Counter(r["diagnosis"]["reason"] for r in ok)
    return dict(n=len(rows),ok=len(ok),expected=counts["instances_successful"],kept=counts["proposed"],
                count_exact=counts["count_exact"],mae=counts["mae"],matched=matched,
                unassigned=counts["unassigned"],
                all_positions=sum(r["matched"]==r["expected"] for r in ok),
                joint=counts["supported_exact"],exact_missing=counts["count_exact"]-counts["supported_exact"],
                short_images=sum(bool(r["deficit"]) for r in ok),
                short_boxes=sum(r["deficit"] or 0 for r in ok),
                limited_by_count=sum(r["diagnosis"]["cap_loss"] for r in ok),
                limited_by_rank=sum(r["diagnosis"]["rank_loss"] for r in ok),
                **{reason:reasons[reason] for reason in ("missing_position","count_too_small",
                                                        "count_too_large","ranking_lost_position")})


def paired(rows):
    common = [r for r in rows if r["common"]]
    values = dict(n=len(rows),common=len(common))
    for field,sign in (("error",-1),("exact",1),("matched",1),("joint",1),("extra",-1)):
        gains = [sign*r[field+"_change"] for r in common]
        values[field+"_better"] = sum(g>0 for g in gains)
        values[field+"_worse"] = sum(g<0 for g in gains)
        values[field+"_same"] = sum(g==0 for g in gains)
    return values


def tables(details,scorer):
    groups,changes,pairs = [],[],[]
    for tag in ("all","wisdom","armbench","high-res","low-res"):
        ids = sorted({r["id"] for r in details.values() if tag in ("all",r["view"],r["source"])})
        need(ids,"empty set")
        for policy in POLICIES:
            for model in MODELS:
                subset = [details[k,policy,model] for k in ids]
                groups.append(dict(group=tag,policy=policy,model=model,**summary(subset,scorer.be)))
            for left,right in (("base","C-Q"),("base","C-G"),("C-Q","C-G")):
                sub = [compare(details[k,policy,left],details[k,policy,right]) for k in ids]
                if tag=="all":
                    changes.extend(sub)
                pairs.append(dict(group=tag,policy=policy,left=left,right=right,**paired(sub)))
    return {"summary.tsv":scorer.tsv(groups),"images.tsv":scorer.tsv(changes),
            "paired.tsv":scorer.tsv(pairs),"evidence.jsonl.gz":gzip.compress(lines(details.values()),mtime=0)}


def run(save):
    # This step recomputes every prediction-only decision and requires its exact stored version.
    entries,dino,pin = generate()
    import evaluate_counts as scorer
    details = score(entries,dino,scorer)
    outputs = tables(details,scorer)
    code = [HERE/"score_limits.py",COUNTS/"evaluate_counts.py",GRAPH.parent/"bin_eval.py"]
    receipt = dict(decisions=pin["decisions"],development=True,post_hoc=True,truth=scorer.be.GOLD,
                   code={p.relative_to(ROOT).as_posix():sha(p) for p in code},
                   files={k:digest(v) for k,v in outputs.items()})
    outputs["receipt.json"] = packed(receipt)+b"\n"
    for name,data in outputs.items():
        store(OUT/name,data,save)
    print("verified",len(details),"image comparisons",digest(receipt))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    run(p.parse_args().save)
