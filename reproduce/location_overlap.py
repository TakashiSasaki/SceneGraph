"""Diagnose duplicate boxes in single-question answers. Keep the original assignment and decisions."""
import argparse
from collections import Counter
import csv
import io

import inventory_signals as audit
from panel_inventory import locate, log, pools, require, src, OUTPUT, DIR

THRESHOLDS = (30, 50, 70)


def matching(nodes, ref, key, cutoff):
    return {n for n, obj in nodes.items() if pools.metric.category(obj)==ref[key]["category"]
            and pools.metric.iou(obj["bbox"],ref[key]["bbox"])>=cutoff}


def inspect(pool, ref, query, method, link, hit, shown):
    """Only the selected pair. A match here does not assign objects in a whole graph."""
    nodes={n["id"]:n for n in pool["nodes"]}
    photo=pool["photo"]
    require(len(nodes)==len(pool["nodes"]) and ref["id"]==query["image"]==photo, "bad graph")
    child, partner=query["path"][:2]
    predicate=query["predicates"][0]
    a,p,b=link if link else (None,None,None)
    cases=pool["case"]
    require(not link or (a in nodes and b in nodes and a!=b), "invalid decision")
    row=dict(medium=ref["medium"], photo=photo, arm=pool["arm"], method=method, strict=int(hit),
             offered=int(shown), child=a, relation=p, partner=b, correct_predicate=int(p==predicate))
    for name, actual, expected in (("child",a,child),("partner",b,partner)):
        value=nodes.get(actual)
        truth=ref["nodes"][expected]
        row[name+"_type"]=int(bool(value and pools.metric.category(value)==truth["category"]))
        row[name+"_iou"]=f'{pools.metric.iou(value["bbox"],truth["bbox"]):.5f}' if value else None
        row[name+"_ambiguous"]=int(bool(value and sum(
            v["category"]==pools.metric.category(value) and pools.metric.iou(value["bbox"],v["bbox"])>=.5
            for v in ref["nodes"].values())>1))
    for lim in THRESHOLDS:
        left,right=[matching(nodes,ref["nodes"],k,lim/100) for k in (child,partner)]
        direct=bool(link and a in left and b in right and p==predicate)
        row["direct"+str(lim)]=int(direct)
        if lim==50:
            left.intersection_update(cases["ranked"][:3])
            right.intersection_update(cases["shown"])
            row["possible50"]=int(any(x!=y for x in left for y in right))
            require((not hit or direct) and (not shown or row["possible50"]), "lost original hit")
            if method!="geometry":
                require(not direct or row["possible50"], "link outside candidates")
    row["unique50"]=int(row["direct50"] and not (row["child_ambiguous"] or row["partner_ambiguous"]))
    return row


def selections(report):
    import inventory_links as links
    panel=src.inputs()
    previous,earlier=links.linked.original(panel)
    frozen,keep,new=links.requests(panel,report["pools"],earlier,False)
    cfg=links.config(previous,report,audit.ORIGINAL,frozen,keep,new,4,False)
    folder=OUTPUT/"cpu-pool-first"
    locate.materialize(folder/"design.json",log.packed(frozen)+b"\n",False)
    result=links.evaluate(folder,cfg,frozen,new,previous,report)
    require(log.read(folder/"comparison.json")==result,"changed decisions")
    locate.materialize(links.DIR/"trials.tsv",links.table(result),False)
    return {r["key"]:r for r in result["rows"]}


def collect(report, extra=None):
    refs, queries=pools.evidence()
    rows=[]
    for key, pool in sorted(report["pools"].items()):
        i=pool["photo"]
        q,=[v for v in queries[i] if v["kind"]=="where"]
        r=report["rows"][key]
        answer=r["where"]
        edge=([answer["reported"][0],answer["relations"][0],answer["reported"][1]]
              if answer["guide"] else None)
        visible=r["stage"]=="offered"
        rows.append(inspect(pool,refs[i],q,"geometry",edge,answer["first"],visible))
        if extra is not None:
            for method in ("G","Q"):
                pick=extra[method+"/"+key]
                require(pick["stage"]==r["stage"] and pick["offered_both"]==visible,"changed options")
                rows.append(inspect(pool,refs[i],q,method,pick["link"],pick["hit"],visible))
    return rows


def table(rows):
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({k:"-" if v is None else v for k,v in r.items()})
    return out.getvalue().encode()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--links",action="store_true")
    cli.add_argument("--export",action="store_true")
    args=cli.parse_args()
    source=audit.original()
    rows=collect(source,selections(source) if args.links else None)
    if args.links:
        control=[r for r in rows if r["method"]=="geometry"]
        locate.materialize(DIR/"overlap.tsv",table(control),False)
    require(len(rows)==(936 if args.links else 312),"bad row count")
    body=table(rows)
    locate.materialize((DIR/"links" if args.links else DIR)/"overlap.tsv",body,args.export)
    print(len(rows),"rows",log.digest(body))
    print(Counter((r["medium"],r["method"],r["unique50"]) for r in rows if r["direct50"] and not r["strict"]))


if __name__=="__main__":
    main()
