"""Compare Qwen and Gemma as relation judges with fixed object candidates (dev40 only)."""
import argparse
import csv
import gzip
import io
from itertools import product
from pathlib import Path

import check_order as base
import order_labels as labels
import pair_design as design
from check import EXP, HERE, read, require, table, unique
from check_order import core, digest, packed, plan, sha
from order_labels import audit
from pair_design import POOLS, RULES, VIEWS, JUDGES

OUT = design.ORDER / "paired"
ROOT = HERE.parent
np = core.np
KEY = audit.kr.edge_key
MEASURES = ("n", "edges", "both", "hit", "only_forward", "reverse", "bidirectional",
            "failed_image", "missing", "parser_issue_image", "absent", "annotated", "covered",
            "matched", "unidirectional", "opposite", "complete_images")


def edge_sets(nodes, groups):
    """Same candidate IDs, same predicate, same direction. No geometric merging."""
    ids = {n["uid"] for n in nodes}
    require(len(ids) == len(nodes), "repeated candidate")
    edges = {}
    for m in JUDGES:
        edges[m] = {KEY(e): e for e in groups[m]}
        require(len(edges[m]) == len(groups[m]) and all(
            a in ids and b in ids and a != b for a,_,b in edges[m]), "invalid or duplicate edge")
    q, g = (edges[m] for m in JUDGES)
    both = q.keys() & g.keys()
    union = q.keys() | g.keys()
    require(len(union) + len(both) == len(q)+len(g), "edge totals")
    return dict(groups, union=[q[k] if k in q else g[k] for k in sorted(union)],
                intersection=[q[k] for k in sorted(both)])


def record(gt, early, pool, judge, view, nodes, edges, outcomes, positives, absent):
    i = gt["id"]
    selected, sums, _, _ = audit.kr.measure(positives, nodes, edges, absent)
    subset, _ = audit.overlap.collapse(positives,90)
    values, _, _ = audit.overlap.stats(subset, audit.overlap.candidates(positives, nodes, edges))
    if judge in JUDGES:
        expected = outcomes[judge]
        require(all(selected[k] == expected[k] for k in selected) and expected["e"] == len(edges)
                and expected["n"] == len(nodes), "unexpected individual match")
    used = [outcomes[judge]] if judge in JUDGES else list(outcomes.values())
    hit, reverse = selected["hit"], selected["reverse"]
    return dict(pool=pool,rule=judge,view=view,image=i,group=gt["group"],first8=int(i in early),
                n=len(nodes),edges=len(edges),both=int(selected["both"]),hit=int(hit),
                only_forward=int(hit and not reverse),reverse=int(reverse),bidirectional=int(hit and reverse),
                failed_image=int(any(x["state"]!="ok" or x["missing"] for x in used)),
                missing=sum(x["missing"] for x in used),parser_issue_image=int(any(x["issues"] for x in used)),
                absent=sums["edges_touching_absent"],
                **{k:values[k] for k in MEASURES[MEASURES.index("annotated"):]},
                triples_sha256=digest(sorted(map(KEY,edges))))


def read_panels(cfg, mapping):
    cells = {(r["condition"],r["image"]):r for r in table(plan.LEDGER) if r["condition"] in mapping.values()}
    by_id = {}
    for phase in base.PHASES:
        report = read(base.ORDER/"reports"/phase/"summary.json")
        require(report["phase"] == phase and report["registration"] == digest(cfg), "panel provenance")
        rows, index = base.panel_files(phase, report)
        for row in rows:
            if row["condition"] not in mapping.values():
                continue
            key = row["condition"],row["image"]
            require(key not in by_id and row["variant"] == "fields" and cells[key]["phase"] == phase,
                    "unregistered cell")
            require(all(set(row[v]["requests"]) <= index.keys() for v in VIEWS[1:]), "unknown request")
            by_id[key] = row
    require(len(by_id)==720 and by_id.keys() == cells.keys(), "incomplete pair panels")
    return cells, by_id


def cases(gts, early, shots, refs, mapping, cells, panels):
    positives, absent = labels.labels("git")
    original = {cid:unique(refs[cid],"id") for cid in mapping.values()}
    require(set(positives)=={r["id"] for r in gts}, "different reference cohort")
    for pool in POOLS:
        for gt in gts:
            i = gt["id"]
            shot = shots[i]
            nodes = shot["pools"][pool]
            answers, scores = {}, {}
            requests = {}
            for judge in JUDGES:
                cid = mapping[pool, judge]
                condition = plan.SCOPES[cid]
                cell, row = cells[cid,i], panels[cid,i]
                graph = shot["graphs"][cid]
                require(graph["pool"] == cell["pool"] == condition["nodes"] == pool and
                        len(nodes)==int(cell["candidates"]) and row["first8"] == (i in early), "wrong candidates")
                claims = {a+"/"+t for a,t in plan.claims(None,condition,i,shot["pools"],"fields")}
                require(len(claims) == int(cell["claims"]) and digest(sorted(claims)) == cell["claim_set_sha256"],
                        "different request set")
                prefix = f"fields/link/{judge}/P/{i}/"
                require(all(k.startswith(prefix) for k in claims), "unexpected claim form")
                requests[judge] = {k.removeprefix(prefix) for k in claims}
                parent = base.before(gt,shot,cid,original[cid][i])
                require(packed(parent)==packed(row["baseline"]), "baseline drift")
                scores[judge,"baseline"] = parent
                answers[judge,"baseline"] = graph["edges"]
                for v in VIEWS[1:]:
                    scores[judge,v] = base.after(gt, shot["pools"], condition, row[v], claims)
                    answers[judge,v] = (row[v]["graph"] or {}).get("edges",[])
            require(requests["Q"] == requests["G"], "different candidate-pair queries")
            for view in VIEWS:
                edges = edge_sets(nodes, {j:answers[j,view] for j in JUDGES})
                outcomes = {j:scores[j,view] for j in JUDGES}
                for judge in RULES:
                    yield record(gt,early,pool,judge,view,nodes,edges[judge],outcomes,positives[i],absent[i])


def totals(rows):
    return dict(images=len(rows),**{k:sum(r[k] for r in rows) for k in MEASURES})


def summarize(series, gts):
    groups = sorted({r["group"] for r in gts})
    require(len(groups)==4, "expected four predicate groups")
    for (pool,rule,view),rows in series.items():
        for name in ("all","first8","other32",*groups):
            chosen = [r for r in rows if name == "all" or name == r["group"]
                      or name == ("first8" if r["first8"] else "other32")]
            counts = totals(chosen)
            require(counts["images"]==dict(all=40,first8=8,other32=32).get(name,10), "strata")
            require(name!="all" or counts["annotated"]==72, "grouping drift")
            yield dict(pool=pool,rule=rule,view=view,stratum=name,**counts)


def point_interval(d, weights):
    require(weights.shape[1] == len(d), "sample mismatch")
    samples = weights @ d
    bounds = np.percentile(100.0*samples/len(d),[2.5,97.5])
    return (round(100*int(d.sum())/len(d),4), *(round(float(x),4) for x in bounds))


def pair_stats(left,right,base_left,base_right,weights):
    ids = [r["image"] for r in left]
    require(len(set(ids)) == len(ids) and all([r["image"] for r in x]==ids
            for x in (right,base_left,base_right)), "unpaired images")
    def vector(rows,field):
        return np.array([r[field] for r in rows],dtype=np.int16)
    plain, interaction = dict(n=len(ids)), dict(n=len(ids))
    for field in ("hit","reverse"):
        a, b = vector(left,field), vector(right,field)
        require(np.isin(a,[0,1]).all() and np.isin(b,[0,1]).all(),"nonbinary")
        d = b-a
        old = vector(base_right,field)-vector(base_left,field)
        for dest,delta in ((plain,d),(interaction,d-old)):
            pp,lo,hi = point_interval(delta,weights)
            dest.update({field+"_"+k:v for k,v in dict(delta=int(delta.sum()),pp=pp,lo=lo,hi=hi).items()})
        plain[field+"_a"] = int(a.sum())
        plain[field+"_b"] = int(b.sum())
        plain[field+"_kept"] = int((a*b).sum())
        for label,sign in (("gain",1),("loss",-1)):
            names = [i for i,x in zip(ids,d) if x==sign]
            plain[field+"_"+label] = len(names)
            plain[field+"_"+label+"_ids"] = ",".join(names) or "-"
        interaction[field+"_base_delta"] = int(old.sum())
        interaction[field+"_changed_delta"] = int(d.sum())
    for field in MEASURES:
        if field not in ("hit","reverse"):
            plain[field+"_delta"] = int((vector(right,field)-vector(left,field)).sum())
    return plain, interaction


def compare(agenda,series,gts):
    weights = core.bootstrap_weights(gts)
    require(weights.shape==(10000,40) and core.SEED==20261215 and (weights.sum(axis=1)==40).all(), "resampling")
    paired, interactions = [], []
    for j,row in enumerate(agenda,1):
        keys = [(row["pool_"+s],row["rule_"+s],row["view_"+s]) for s in ("a","b")]
        a,b = (series[k] for k in keys)
        a0,b0 = (series[p,r,"baseline"] for p,r,v in keys)
        stats, changes = pair_stats(a,b,a0,b0,weights)
        paired.append(dict(pair=j,**row,**stats))
        if row["axis"] != "fields" and row["view_a"] != "baseline":
            require(row["view_a"] == row["view_b"],"wrong interaction")
            interactions.append(dict(pair=j,**row,**changes))
    require(len(paired)==303 and len(interactions)==154, "paired design")
    return paired, interactions


def encode(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def sources():
    files = [Path(__file__),Path(design.__file__),design.PLAN,plan.CONFIG,plan.LEDGER,core.ALIASES,
             plan.STAMP.parent/"dev40-v1.json",base.predictions("dev40-v1"),EXP/"015/conditions.tsv",
             EXP/"015/dataset/dev8.jsonl",labels.REFERENCES/"references.jsonl",labels.NEGATIVE,
             Path(audit.kr.__file__),Path(audit.overlap.__file__),Path(core.__file__),
             Path(base.__file__),Path(labels.__file__)]
    for phase in base.PHASES:
        files += [base.ORDER/"reports"/phase/"summary.json", base.DATA/phase/"graphs.jsonl.gz",
                  base.DATA/phase/"index.json.gz"]
    return {p.resolve().relative_to(ROOT).as_posix():sha(p) for p in files}


def calculate():
    agenda = design.verify()
    cfg,gts,early,shots,refs = base.load_source()
    mapping = design.conditions()
    cells,panels = read_panels(cfg,mapping)
    series = {k:[] for k in product(POOLS,RULES,VIEWS)}
    for row in cases(gts,early,shots,refs,mapping,cells,panels):
        series[row["pool"],row["rule"],row["view"]].append(row)
    ids = [x["id"] for x in gts]
    require(all([r["image"] for r in rows]==ids for rows in series.values()), "image order")
    images = encode([r for rows in series.values() for r in rows])
    paired, changes = compare(agenda,series,gts)
    outputs = {"images.tsv.gz":gzip.compress(images,compresslevel=9,mtime=0),
               "summary.tsv":encode(list(summarize(series,gts))),
               "contrasts.tsv":encode(paired),"interactions.tsv":encode(changes)}
    # The compressed file's wrapper can differ among Python versions. Freeze uncompressed bytes.
    report = dict(images=40,cells=720,rows=4320,comparisons=303,interactions=154,
                  seed=core.SEED,draws=core.REPS,sources=sources(),
                  sha256={k.removesuffix(".gz"):digest(images if k.endswith(".gz") else b)
                          for k,b in outputs.items()})
    outputs["receipt.json"] = packed(report)+b"\n"
    return outputs


def main(save):
    outputs = calculate()
    if save:
        OUT.mkdir(exist_ok=True)
    for k,b in outputs.items():
        p = OUT/k
        if save and not p.exists():
            with p.open("xb") as f:
                f.write(b)
        data = p.read_bytes()
        require((gzip.decompress(data)==gzip.decompress(b)) if k.endswith(".gz") else (data==b),
                "changed paired results "+k)
    print("720 registered graphs, 4320 image rows, 303 contrasts, 154 interactions verified")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    main(cli.parse_args().save)
