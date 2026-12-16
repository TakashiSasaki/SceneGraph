"""Verify every planned paired comparison from image-level rows, including strict direction and costs."""
import argparse
from collections import Counter
from math import isclose

from sg_log import HERE, read, sha, digest, packed
from summary_solo import table, check, TEMP

OUT=HERE/"extra_tables"
SOURCE=HERE/"measurements"
VIEWS=("first","selected")
GROUPS=("holding","wearing","person_on","object_on")


def success(x,metric):
    return bool(x["both" if metric=="both_endpoints" else "hit"])


def clean(x):
    return bool(x["hit"] and not x["reverse"])


def pair(left,right,c):
    a={r["id"]:r for r in left}
    b={r["id"]:r for r in right}
    check(len(a)==len(left)==len(b)==len(right)==c["images"] and a.keys()==b.keys(),"different sample")
    check(all(a[i]["group"]==b[i]["group"] for i in a),"different group")
    metric=c["metric"]
    check(metric in ("relation","both_endpoints"),"unsupported metric")
    relation=metric=="relation"
    orig={i for i in a if success(a[i],metric)}
    alt={i for i in b if success(b[i],metric)}
    gain,loss=alt-orig,orig-alt
    common={i for i in a if a[i]["both"] and b[i]["both"]}
    disjoint={i for i in gain if not a[i]["both"]}
    dropped={i for i in loss if not b[i]["both"]}
    forward1={i for i in a if clean(a[i])}
    forward2={i for i in b if clean(b[i])}
    check(set(c["gains"])==gain and set(c["losses"])==loss and c["common_both"]==len(common),"paired mismatch")
    check(set(c["gains_new_coverage"])==disjoint and set(c["gains_already_covered"])==gain-disjoint,"coverage")
    check(isclose(c["delta"],(len(gain)-len(loss))/len(a)),"delta")
    for state,val in (("both",len(orig&alt)),("base_only",len(loss)),("other_only",len(gain)),
                      ("neither",len(a)-len(orig|alt))):
        check(c["paired"].get(state,0)==val,"incorrect cell")
    if relation:
        check(c["edge_delta"]==sum(b[i]["e"]-a[i]["e"] for i in a),"edge difference")
    lo,hi=c["delta_ci95"]
    return dict(base=c["base"],other=c["other"],labels=" ".join(c["labels"]),metric=metric,images=len(a),
                score_before=len(orig),score_after=len(alt),gained=len(gain),lost=len(loss),net=len(alt)-len(orig),
                gained_new_endpoints=len(disjoint),gained_existing_endpoints=len(gain-disjoint),
                lost_endpoints=len(dropped),lost_existing_endpoints=len(loss-dropped),
                common_both=len(common),before_common=len(orig&common),after_common=len(alt&common),
                unidirectional_gained=len(forward2-forward1) if relation else "-",
                unidirectional_lost=len(forward1-forward2) if relation else "-",
                edge_delta=c["edge_delta"] if relation else "-",
                delta_pp=round(100*c["delta"],4),ci95_low_pp=round(100*lo,4),ci95_high_pp=round(100*hi,4),
                gain_ids=" ".join(sorted(gain)) or "-",loss_ids=" ".join(sorted(loss)) or "-")


def row_for(k,xs,stat):
    n=8 if k.startswith("T02-") else 40
    check(len(xs)==len({x["id"] for x in xs})==stat["images"]==n,k)
    check(Counter(x["group"] for x in xs)=={g:n//4 for g in GROUPS},k+" sample")
    relation=stat["metric"]=="relation"
    check(sum(x["both"] for x in xs)==stat["both"] and sum(x["endpoints"] for x in xs)==stat["endpoints"],k)
    if relation:
        for x in xs:
            check(x["direction"]==("both" if x["hit"] and x["reverse"] else "forward" if x["hit"] else
                                  "reverse" if x["reverse"] else "neither"),"direction "+k)
            check(not (x["hit"] or x["reverse"]) or x["both"],"ungrounded "+k)
        check(sum(bool(x["hit"]) for x in xs)==stat["hits"] and sum(x["e"] for x in xs)==stat["edges"],k)
        check(sum(bool(x["reverse"]) for x in xs)==stat["reverse"],k)
    check(sum(x["incomplete"] for x in xs)==stat["incomplete"],k+" incomplete")
    sel=stat["sensitivity_successes"]
    return dict(condition=k,metric=stat["metric"],images=n,incomplete=stat["incomplete"],
                upstream=stat["states"].get("upstream_failed",0),normal_empty=stat.get("normal_empty","-"),
                nodes=stat["candidates"],endpoints=stat["endpoints"],both=stat["both"],
                tested=stat.get("target_in_scope","-"),score=sum(success(x,stat["metric"]) for x in xs),
                forward_only=sum(clean(x) for x in xs) if relation else "-",
                bidirectional=sum(bool(x["hit"] and x["reverse"]) for x in xs) if relation else "-",
                reverse_only=sum(bool(x["reverse"] and not x["hit"]) for x in xs) if relation else "-",
                edges=stat.get("edges","-"),iou30=sel["iou_0.3"],iou70=sel["iou_0.7"],
                no_glass=sel["no_glass"],accept_riding=sel.get("accept_riding","-"),
                reject_issues=sel.get("reject_issue_response","-"),
                **{g:sum(success(x,stat["metric"]) for x in xs if x["group"]==g) for g in GROUPS})


def tables(core,extra,preview=False):
    check(core["run_id"]==extra["run_id"]=="dev40-v1" and core["complete"],"different run")
    check(all(core[k]==extra[k] for k in ("config_sha256","annotation_sha256","aliases_sha256")),"input drift")
    check(preview or (extra["complete"] and not extra["pending_tasks"] and core["event_seq"]==extra["event_seq"]),
          "unverified checkpoint")
    check(extra["coverage"]["graphs"]["expected"]==8104 and extra["coverage"]["consensus"]["expected"]==352,
          "scope changed")
    stats,pairs,costs,classes=[],[],[],[]
    for view in VIEWS:
        d=extra[view]
        index={**core[view]["rows"],**d["rows"]}
        check(len(d["rows"])==len(d["conditions"])==243 and len(d["comparisons"])==574,"different matrix")
        check(len(set((c["base"],c["other"]) for c in d["comparisons"]))==574,"duplicate comparisons")
        for k,stat in sorted(d["conditions"].items()):
            if preview and stat["pending"]:
                continue
            check(not stat["pending"],k)
            xs=index[k]
            if k.startswith("T02-"):
                check({x["id"] for x in xs}==set(extra["t02_ids"]),"wrong T02 subset")
            stats.append(dict(view=view,**row_for(k,xs,stat)))
            for reason,n in sorted(stat["reasons"].items()):
                classes.append(dict(view=view,condition=k,reason=reason,images=n))
        for c in d["comparisons"]:
            if preview and c["pending"]:
                continue
            check(not c["pending"],"pending")
            pairs.append(dict(view=view,**pair(index[c["base"]],index[c["other"]],c)))
    for k,s in sorted(extra["cost"]["conditions"].items()):
        costs.append(dict(condition=k,**{a:s[a] for a in ("logical_inference_tasks","inference_requests",
                         "reused_inference_tasks","attempts","retries","first_s","all_s","artifact_bytes",
                         "distinct_relation_tasks","explicit_relation_slots","missing_duration")}))
    check(preview or (len(stats)==486 and len(pairs)==1148 and len(costs)==221),"missing table rows")
    return {"conditions.tsv":table(stats),"comparisons.tsv":table(pairs),"reasons.tsv":table(classes),
            "costs.tsv":table(costs)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--preview",action="store_true")
    modes.add_argument("--save",action="store_true")
    a=p.parse_args()
    src=SOURCE/"dev40-v1.json" if not a.preview else HERE/"core_checkpoint/reports/dev40-v1.json"
    ext=SOURCE/"dev40-v1-extras.json" if not a.preview else TEMP
    out=tables(read(src),read(ext),a.preview)
    print({k:r.count(b"\n")-1 for k,r in out.items()})
    if a.preview:
        return
    out["hashes.json"]=packed(dict(core=sha(src),extras=sha(ext),
                              tables={k:digest(data) for k,data in out.items()}))+b"\n"
    for key,data in out.items():
        path=OUT/key
        if a.save and not path.exists():
            OUT.mkdir(exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
        check(path.read_bytes()==data,"different "+key)
    print(sha(OUT/"hashes.json"))


if __name__=="__main__":
    main()
