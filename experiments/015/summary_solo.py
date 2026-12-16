"""Tabulate all X views from the same 40 images and check the directions of X06 and X07."""
import argparse
from collections import Counter
import csv
import io

from sg_log import ROOT, HERE, read, packed, digest, stream_rows, sha
from core_tables import check
import evaluate_core as ec

OUT = HERE/"solo_tables"
TEMP = ROOT/".local/solo-dev40-at-assembly.json"


def table(rows):
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def scores(report):
    path = HERE/"dataset/evaluation/dev40-annotations.jsonl"
    check(report["run_id"]=="dev40-v1" and report["planned_images"]==40 and
          sha(path)==report["annotation_sha256"] and sha(ec.ALIASES)==report["aliases_sha256"],"wrong source")
    gt = {r["id"]:r for r in stream_rows(path)}
    totals, raw = [], {}
    for k, stat in sorted(report["first"]["conditions"].items()):
        if not k.startswith("X"):
            continue
        data = report["first"]["rows"][k]
        checked = report["selected"]["conditions"][k]
        check(not stat["pending"] and len(data)==40 and {r["id"] for r in data}==gt.keys(), "pending "+k)
        directions = stat.get("direction",{})
        relation = stat["metric"]=="relation"
        check(not relation or (stat["hits"]==directions.get("forward",0)+directions.get("both",0)
               and stat["reverse"]==directions.get("reverse",0)+directions.get("both",0)), "direction "+k)
        totals.append(dict(condition=k, images=40, candidates=stat["candidates"], endpoints=stat["endpoints"],
                    both_endpoints=stat["both"], target_tested=stat.get("target_in_scope","-"),
                    hits=stat.get("hits","-"), forward_only=directions.get("forward",0) if relation else "-",
                    reverse_only=directions.get("reverse",0) if relation else "-",
                    bidirectional=directions.get("both",0) if relation else "-", edges=stat.get("edges","-"),
                    incomplete=stat["incomplete"], selected_hits=checked.get("hits","-"),
                    same_edges=stat["factors"].get("identical_edge_sets","-"),
                    comparisons=stat["factors"].get("repeat_pairs","-")))
        raw[k] = {r["id"]:r for r in data}
    check(len(raw)==len(totals)==118, "missing solo views")
    details, pairs = [], []
    for model in "QG":
        for method in ("list","direction4","binary8","reverse-options","reverse-options:binary8"):
            family = "X06" if not method.startswith("reverse") else "X07"
            key = f"{family}-{model}-{method}"
            xs = raw[key]
            counts = Counter()
            for ident,x in sorted(xs.items()):
                orig = raw[f"X06-{model}-list"][ident]
                check(all(orig[k]==x[k] for k in ("subject","object","target_in_scope","groups","both")),
                      "different candidates")
                edges = {tuple(e) for e in (x["order_test_edges"] or [])}
                check(len(edges)==x["e"],"missing edge")
                conflicts = {(s,p,o) for s,p,o in edges if (o,p,s) in edges}
                anchored = [dict(subject_id=s,predicate=p,object_id=o) for s,p,o in sorted(edges-conflicts)]
                hits, reverse, _, _ = ec.match(gt[ident],x,anchored)
                record = dict(condition=key,id=ident, group=x["group"],target_in_scope=int(x["target_in_scope"]),
                    positive=int(x["hit"]), reverse=int(x["reverse"]), direction=x["direction"],
                    edges=len(edges), edges_with_opposite=len(conflicts),
                    after_removing_both=len(anchored), still_positive=int(bool(hits)), still_reverse=int(bool(reverse)))
                details.append(record)
                counts.update({k:v for k,v in record.items() if isinstance(v,int)})
            pairs.append(dict(condition=key, **counts))
    return table(totals), table(pairs), table(details), digest(raw)


def main(preliminary, save):
    path = TEMP if preliminary else HERE/"measurements/dev40-v1-extras.json"
    a = read(path)
    check(not preliminary or a["event_seq"]==176290, "not the expected pre-combination checkpoint")
    check(preliminary or a["complete"], "incomplete reports")
    totals, pairs, details, token = scores(a)
    files = {"methods.tsv":totals, "directions.tsv":pairs, "per_image.tsv":details,
             "hashes.json":packed(dict(first_rows=token, methods=digest(totals),
                            directions=digest(pairs), per_image=digest(details)))+b"\n"}
    for name, data in files.items():
        f = OUT/name
        if save and not f.exists():
            OUT.mkdir(exist_ok=True)
            with f.open("xb") as stream:
                stream.write(data)
        check(f.read_bytes()==data,"unexpected change "+name)
    print(a["event_seq"],token)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preliminary",action="store_true")
    p.add_argument("--save",action="store_true")
    opt = p.parse_args()
    main(opt.preliminary,opt.save)
