"""Index global versus local results for the same groups. No image or manual judgments needed."""
import argparse
from collections import defaultdict
import json

from capture import RECORDS,require
from edge_repetition import output
from local_plan import PLANS,load


MODES=("global-group","local")
METRICS=("global_linked local_linked same_edge_set same_nonempty_edge_set global_edges local_edges "
         "shared_edges global_only local_only global_inside local_inside shared_inside").split()


def one(number,row,graphs):
    arm=row["condition"]
    unit=row["id"]
    g,l=[graphs[arm+"-"+m+"/"+unit] for m in MODES]
    require(all(g[k]==l[k] for k in ("clip_id","frame_id","t_ms","sha256","id")) and g["id"]==unit,
            "pair uses different input images")
    ng=row.get("leaf_groups",0)
    fg=row.get("full_frame_fallbacks",0)
    require(0<=fg<=ng,"impossible fallback count")
    status=row["outcomes"]
    costs=row["costs"]
    for m,p in zip(MODES,(g,l)):
        require(p["outcome"]==status[m] and p["source_ref"]==row["evidence"][m],"different graph")
    if row["missing"]:
        kind="upstream_failed"
        require(ng==0 and all(status[m]=="upstream_failed" for m in MODES),"upstream failure")
    elif not ng:
        kind="no_candidates"
    else:
        kind="all_full" if ng==fg else "mixed" if fg else "all_cropped"
    require(all(bool(costs[m]["attempts"])==bool(ng) for m in MODES),"unexpected model call count")
    paired=bool(ng and status["global-group"]==status["local"]=="ok")
    data=dict(number=number,arm=arm,clip=g["clip_id"],frame=g["frame_id"],t_ms=g["t_ms"],
              group_images=kind,groups=ng,full_frame=fg,global_state=g["outcome"],local_state=l["outcome"],
              paired_ok=int(paired))
    for m,tag in zip(MODES,("global","local")):
        z=costs[m]
        require(z["unknown_durations"]==0,"missing duration")
        data.update({tag+"_attempts":z["attempts"],tag+"_s":round(z["attempt_seconds"],6)})
    values={k:"-" for k in METRICS}
    if paired:
        a,b=[{(e["subject_id"],e["predicate"],e["object_id"]) for e in graph["edges"]} for graph in (g,l)]
        c=row["comparisons"]["global-group_vs_local"]["counts"]
        require(len(a&b)==c.get("edges_both",0) and len(a|b)==c.get("edges_union",0),"edge sets differ")
        values.update(global_linked=int(bool(a)),local_linked=int(bool(b)),same_edge_set=int(a==b),
                      same_nonempty_edge_set=int(bool(a) and a==b),global_edges=len(a),local_edges=len(b),
                      shared_edges=len(a&b),global_only=len(a-b),local_only=len(b-a))
        for prefix,edges in (("global",a),("local",b),("shared",a&b)):
            values[prefix+"_inside"]=sum(p=="inside" for _,p,_ in edges)
    return dict(data,**values)


def summarize(rows):
    bins=defaultdict(list)
    for r in rows:
        for group in ("all",r["group_images"]):
            bins[r["number"],r["arm"],group].append(r)
    for (n,arm,group),subset in sorted(bins.items()):
        valid=[r for r in subset if r["paired_ok"]]
        counts=dict(number=n,arm=arm,group_images=group,frames=len(subset),paired_ok=len(valid))
        for key in "groups full_frame global_attempts local_attempts global_s local_s".split():
            counts[key]=round(sum(r[key] for r in subset),6)
        for k in METRICS:counts[k]=sum(r[k] for r in valid) if valid else "-"
        yield counts


def table(write=False):
    rows=[]
    for n in PLANS:
        dest=RECORDS/f"pc-{n}"/"closed"
        if not (dest/"receipt.json").is_file():continue
        report=json.loads(load(dest,"report.json"))
        graphs={r["task_id"]:r for r in map(json.loads,load(dest,"predictions.jsonl").splitlines())}
        require(len(graphs)==2*len(report["frames"]),"unmatched pair")
        for row in report["frames"]:rows.append(one(n,row,graphs))
    if not rows:return []
    require(len(set((r["number"],r["arm"],r["frame"]) for r in rows))==len(rows),"duplicate frame pair")
    totals=list(summarize(rows))
    output("local-pairs.tsv",rows,write)
    output("local-pair-counts.tsv",totals,write)
    return totals


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    for row in table(cli.parse_args().write):
        if row["group_images"]=="all":print(row)
