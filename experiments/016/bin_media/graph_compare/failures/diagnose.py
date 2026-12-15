"""Compare count and graph failure modes, with no recovery of failed calls."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import json

import inspect_raw as raw
from inspect_raw import HERE, GRAPH, EXP, CODES, t, need, read, digest, lines, sha

OUTPUT = HERE/"reports"


def table(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:"-" if v is None else int(v) if type(v) is bool else v for k,v in row.items()})
    return buf.getvalue().encode()


def graph_case(row):
    d = row["diag"]
    p, flags = d["raw"],d["flags"]
    ok = row["outcome"]=="ok"
    state = ("nonempty" if row["kept_nodes"] else "empty") if ok else row["outcome"]
    n = p["complete_nodes"]
    return dict(state=state,first=p["first"],tokens=row["usage"]["completion_tokens"],
                kept_nodes=row["kept_nodes"],kept_edges=row["kept_edges"],
                raw_nodes=n,blank_labels=flags.get("blank_label",0),id_duplicates=p["duplicate_ids"],
                bad_id=flags.get("id",0),bad_kind=flags.get("kind",0),
                bad_box=flags.get("bbox_values",0)+flags.get("degenerate",0),
                identical_box=d["same_box"],individual_valid=p["valid_raw_nodes"],
                id_set_diff=not d["sequence_set"] if n else None,
                id_order_diff=not d["sequence_order"] if n else None,
                first_bad=d["first_bad"],missing_endpoints=d["missing_edges"],
                raw_edges=p["complete_edges"],self_edges=p["self_count"],duplicate_edges=p["repeated_edges"],
                peak=p["peak_edge"],longest=d["longest_run"],first96=d["pattern"],tail96=d["tail96"])


def shape_summary(group):
    counts = Counter(r["state"] for r in group)
    fields = ("tokens","kept_nodes","kept_edges","raw_nodes","blank_labels","id_duplicates","bad_id","bad_kind",
              "bad_box","identical_box","individual_valid","id_set_diff","id_order_diff","missing_endpoints",
              "raw_edges","self_edges","duplicate_edges")
    sums = {k:sum(r[k] or 0 for r in group) for k in fields}
    return dict(n=len(group),truncated=counts["truncated"],invalid=counts["invalid"],empty=counts["empty"],
                nonempty=counts["nonempty"],first_edges=sum(r["first"]=="edges" for r in group),
                shots_blank=sum(r["blank_labels"]>0 for r in group),
                shots_all_blank=sum(0<r["raw_nodes"]==r["blank_labels"] for r in group),
                shots_duplicated_id=sum(r["id_duplicates"]>0 for r in group),
                shots_self=sum(r["self_edges"]>0 for r in group),
                shots_self96=sum(r["first96"]=="self" for r in group),
                shots_chain96=sum(r["first96"]=="chain" for r in group),
                shots_tail96=sum(r["tail96"]>1 for r in group),**sums)


def join(rows,docs):
    index = {(r["id"],r["condition"]):r for r in rows}
    need(len(index)==len(rows) and set(index)=={(i,c) for i in docs for c in CODES},"unpaired calls")
    cases = []
    for ident,doc in sorted(docs.items()):
        for m in "QG":
            a,b = index[ident,"C-"+m],index[ident,"R1-"+m]
            need(doc["sha256"]==a["image"]==b["image"] and a["outcome"]=="ok","source link")
            count = a["counts"]["direct"]["count"]
            expected = doc["quantity"]
            inside = b["counts"]["inside"]
            parent = b["counts"]["graph"]["main_parent"]
            as_child = sum(e["subject_id"]==parent and e["predicate"]=="inside" for e in b["accepted_edges"])
            need(b["outcome"]=="ok" or (inside["count"] is None and b["counts"]["all"]["count"] is None),
                 "using an invalid partial graph")
            cases.append(dict(source=doc["tag"],scene=doc["scene"],view=doc["view"],selection=doc["selection"],
                              id=ident,model=m,width=doc["width"],height=doc["height"],
                              expected=expected,direct=count,direct_exact=count==expected,
                              direct_error=abs(count-expected),direct_tokens=a["usage"]["completion_tokens"],
                              direct_seconds=a["seconds"],graph_seconds=b["seconds"],
                              graph_prompt=b["usage"]["prompt_tokens"],parent=parent,parent_as_child=as_child,
                              inside_or_on=b["counts"]["inside_or_on"]["count"],
                              graph_all=b["counts"]["all"]["count"],inside=inside["count"],
                              inside_state=inside["state"],rejected_edges=b["rejected_edges"],**graph_case(b)))
    return cases


def summarize(group):
    return dict(**shape_summary(group),expected=sum(r["expected"] for r in group),
                direct_exact=sum(r["direct_exact"] for r in group),
                direct_error_sum=sum(r["direct_error"] for r in group),
                direct_tokens=sum(r["direct_tokens"] for r in group),
                direct_seconds=round(sum(r["direct_seconds"] for r in group),3),
                graph_seconds=round(sum(r["graph_seconds"] for r in group),3),
                parent_as_child=sum(r["parent_as_child"] for r in group),
                direct_under=sum(r["direct"]<r["expected"] for r in group),
                direct_over=sum(r["direct"]>r["expected"] for r in group),
                inside_returned=sum(r["inside"] is not None for r in group),
                inside_exact=sum(r["inside"]==r["expected"] for r in group),
                inside_or_on_exact=sum(r["inside_or_on"]==r["expected"] for r in group),
                all_exact=sum(r["graph_all"]==r["expected"] for r in group))


def group_rows(cases):
    groups = defaultdict(list)
    for r in cases:
        m,s,v,k = r["model"],r["source"],r["view"],r["expected"]
        # Keep exact quantities, the supplied strata and the two cameras separate.
        for source,axis,value in (("all","all","all"),(s,"all","all"),(s,"view",v),
                                  (s,"quantity",k),(s,"selection",r["selection"]),
                                  ("all","graph",r["state"]),(s,"graph",r["state"]),
                                  (s,"view_selection",v+"/"+r["selection"])):
            groups[m,source,axis,value].append(r)
    for (m,s,axis,value),group in sorted(groups.items()):
        yield dict(model=m,source=s,axis=axis,value=value,**summarize(group))


def paired_views(cases):
    grouped = defaultdict(dict)
    for row in cases:
        if row["source"]=="wisdom":
            group = grouped[row["model"],row["scene"]]
            need(row["view"] not in group,"duplicate camera")
            group[row["view"]] = row
    for (m,scene),group in sorted(grouped.items()):
        need(set(group)=={"high-res","low-res"},"missing camera")
        high,low = group["high-res"],group["low-res"]
        need(high["selection"]==low["selection"],"different paired stratum")
        values = dict(model=m,scene=scene,selection=high["selection"])
        for suffix,row in (("high",high),("low",low)):
            values.update({key+"_"+suffix:row[key] for key in
                           ("id","expected","state","direct","direct_error","inside_state","inside")})
        yield values


def history(cases,previous):
    groups = defaultdict(list)
    for row in previous:
        groups[row["source"],row["model"],row["arm"]].append(graph_case(row))
    for case in cases:
        groups[case["source"],case["model"],"baseline"].append(case)
    for (source,model,arm),group in sorted(groups.items()):
        yield dict(source=source,model=model,arm=arm,**shape_summary(group))


def dependencies(cases):
    """Which prior failures alone block verification? Do not infer downstream task status."""
    grouped = defaultdict(dict)
    for row in cases:
        grouped[row["id"]]["R1-"+row["model"]] = row["state"]
    for condition in t.r.REFINE:
        parents = set(t.r.upstream(condition)) & {"R1-Q","R1-G"}
        tally = Counter()
        for pair in grouped.values():
            need(set(pair)=={"R1-Q","R1-G"},"missing graph source")
            failed = {k for k in parents if pair[k] not in ("empty","nonempty")}
            key = "both" if len(failed)==2 else next(iter(failed),"clear")
            tally[key] += 1
        yield dict(condition=condition,required_r1="|".join(sorted(parents)) or "-",images=len(grouped),
                   q_only=tally["R1-Q"],g_only=tally["R1-G"],both=tally["both"],
                   blocked=len(grouped)-tally["clear"],not_blocked_by_r1=tally["clear"])


def reference():
    import bin_eval as evaluation
    docs = {}
    for name in t.parent.SPECS:
        group = evaluation.after(name,t.parent.planning(name))
        need(not docs.keys() & group.keys(),"reference overlap")
        docs.update({k:dict(v,tag=name) for k,v in group.items()})
    return docs, evaluation.GOLD


def compare_report(folder,rows):
    """Optional cross-check after the full 390-row graph comparison is sealed."""
    summary = read(folder/"summary.json")
    path = folder/"observed.jsonl"
    need(summary["hashes"][path.name]==sha(path),"invalid full report")
    observed = [json.loads(line) for line in path.read_bytes().splitlines()]
    lookup = {x["task_id"]:x for x in observed}
    need(len(observed)==len(lookup)==390,"incomplete full report")
    for r in rows:
        old = lookup[r["task_id"]]
        need(old["evidence"]["attempt"]==r["selected"] and old["evidence"]["answer_sha256"]==r["response"]
             and old["outcome"]==r["outcome"] and old["counts"]==r["counts"],"official graph differs")


def build():
    rows,pin = raw.current()
    previous,prior_pin = raw.prior()
    # Only confirmed response states and the ordinary count rules may reach this join.
    docs,truth = reference()
    cases = join(rows,docs)
    views = list(paired_views(cases))
    need(len(cases)==60 and len(views)==24,"pair coverage")
    files = {"evidence.jsonl":lines(rows),"cases.tsv":table(cases),"groups.tsv":table(list(group_rows(cases))),
             "dependencies.tsv":table(list(dependencies(cases))),
             "views.tsv":table(views),"history.tsv":table(list(history(cases,previous)))}
    need(digest(files["evidence.jsonl"])==pin["rows"],"changed prediction-only trace")
    code = [HERE/"inspect_raw.py",HERE/"diagnose.py",EXP/"schema_order/order_probe.py",
            EXP/"schema_order/order_transport.py",EXP/"schema_order.py"]
    receipt = dict(calls=Counter(r["condition"]+"/"+r["outcome"] for r in rows),records=pin,truth=truth,
                   earlier=prior_pin,earlier_graphs=len(previous),files={k:digest(v) for k,v in files.items()},
                   code={f.relative_to(EXP).as_posix():sha(f) for f in code})
    files["receipt.json"] = (json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode()
    return files,rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true",help="create missing outputs, never overwrite")
    p.add_argument("--check-report",action="store_true",help="also require the complete parent report")
    options = p.parse_args()
    files,rows = build()
    if options.check_report:
        compare_report(GRAPH/"reports"/t.RUN,rows)
    for name,data in files.items():
        t.store(OUTPUT/name,data,options.save)
    need({p.name for p in OUTPUT.iterdir()}==set(files),"unexpected outputs")
    print("Verified",len(rows),"C and R1 calls",digest(files["receipt.json"]))


if __name__=="__main__":
    main()
