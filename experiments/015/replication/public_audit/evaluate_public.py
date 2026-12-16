"""One-to-one matching against additional public relations, without treating unknowns as negatives."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import csv
import gzip
import json

from official import HERE,EXP,DATA,save,read,sha,digest,packed,check,ec,ko,table,stream_rows
import known_relations as kr


def read_sources():
    proof = {}
    for k in ("references","views"):
        seal = read(HERE/k/"receipt.json")
        root = kr.src.ROOT if k=="references" else EXP
        for rel,expected in seal["inputs" if k=="references" else "proof"].items():
            check(sha(root/rel)==expected, "changed source "+rel)
        files = seal["outputs"] if k=="references" else {"graph.jsonl.gz":seal["archive"]}
        for file,value in files.items():
            check(sha(HERE/k/file)==value, "changed input "+file)
        proof[k] = sha(HERE/k/"receipt.json")
    refs,negative,absent = defaultdict(list),defaultdict(list),defaultdict(set)
    for r in stream_rows(HERE/"references/relations.jsonl"):
        refs[r["id"]].append(r)
    for q in stream_rows(HERE/"references/candidates.jsonl"):
        negative[q["image"]].append(q)
    with (HERE/"references/classes.tsv").open(encoding="utf8",newline="") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            if r["state"]=="absent":
                absent[r["image"]].add(r["category"])
    sample = set(read(DATA/"summary.json")["independent"]["sample_ids"])
    with gzip.open(HERE/"views/graph.jsonl.gz","rb") as f:
        graphs = [json.loads(line) for line in f]
    actual = defaultdict(set)
    for g in graphs:
        actual[g["family"],g["condition"]].add(g["image"])
    check(Counter(k for k,_ in actual)=={"fixed":36,"extra":44,"sample":3}
          and len(refs)==60 and len(sample)==20 and len(graphs)==4860 and
          all(v==(sample if fam=="sample" else set(refs)) for (fam,_),v in actual.items()), "panel")
    return proof,graphs,refs,negative,absent,sample


def contrasts(labels,items):
    # Count each image as one unit, even when it has several annotated pairs.
    for group in labels:
        left,right = group
        a,b = items[left],items[right]
        check(a.keys()==b.keys(), "different images")
        for k in ("covered","matched","unidirectional","opposite","edges","absent_boxes","absent_edges"):
            delta = {i:b[i][k]-a[i][k] for i in sorted(a)}
            yield dict(base=left,other=right,images=len(a),metric=k,
                       before=sum(r[k] for r in a.values()),after=sum(r[k] for r in b.values()),
                       added=sum(max(v,0) for v in delta.values()),lost=sum(max(-v,0) for v in delta.values()),
                       gain=" ".join(i for i,v in delta.items() if v>0) or "-",
                       loss=" ".join(i for i,v in delta.items() if v<0) or "-")


def score_cube(g,refs,negative,absent):
    i = g["image"]
    ns,es = g["nodes"],g["edges"]
    first,summary,_,conflicts = kr.measure(refs,ns,es,absent)
    possible = ko.candidates(refs,ns,es)
    nodes = {n["uid"]:ec.norm(n["label"]) for n in ns}
    bad = {k:v for k,v in nodes.items() if v in absent}
    hits = Counter()
    samples = []
    for q in negative:
        trial = dict(q,id=i,group=refs[0]["group"])
        det = ec.detect(trial,ns)
        linked = ec.match(trial,det,es)[0]
        metric = "positive_overlap" if q["decision"]=="positive_overlap" else q["kind"]
        hits[metric] += int(bool(linked))
        samples.append(dict(candidate=q["candidate_id"],kind=q["kind"],decision=q["decision"],
                            both=det["both"],emitted=[kr.edge_key(e) for e in linked]))
    overall = dict(images=1,nodes=len(ns),edges=len(es),primary=int(first["hit"]),absent=len(absent),
                   absent_emitted=len(set(bad.values())),absent_boxes=len(bad),absent_edges=len(conflicts),
                   reversed_candidate=hits["reverse"],other_predicate=hits["predicate"],
                   alternate_object=hits["alternate_object"],positive_overlap=hits["positive_overlap"],
                   upstream=int(g["status"]=="upstream_failed"),partial=int(g["status"]=="partial"))
    check(overall["absent_edges"]==summary["edges_touching_absent"], "absent edge")
    values,witnesses = {},{}
    for cut in ko.CUTS:
        collapsed,_ = ko.collapse(refs,cut)
        stats,matched,unique = ko.stats(collapsed,possible)
        stats.update(overall)
        check(len(set(matched.values()))==len(matched) and
              len(unique)<=len(matched)<=min(stats["annotated"],len(es)) and
              stats["primary"]<=len(matched),"bad assignment")
        values[cut] = stats
        if cut==90:
            witnesses = dict(matched=matched,forward=unique,
                             opposite=kr.assign({r["line"]:possible[r["line"]]["r"] for r in collapsed}),
                             covered=[r["line"] for r in collapsed if possible[r["line"]]["covered"]])
    return values,dict(**witnesses,candidates=samples,absent_nodes=bad,
                       absent_edges=[[list(k),v] for k,v in sorted(conflicts.items())])


def analysis(save_files):
    proof,graphs,refs,negative,absent,sample = read_sources()
    counts = defaultdict(Counter)
    cases,trace,per_image = [],[],defaultdict(dict)
    primary = read(EXP/"measurements/test-v1.json")["first"]
    extra = read(EXP/"measurements/test-extra-v1.json")["first"]
    rows = {**primary["rows"],**extra["rows"],**extra["phrase"]["rows"]}
    for g in graphs:
        code,fam,i = g["condition"],g["family"],g["image"]
        info = dict(family=fam,condition=code,image=i,task=g["task"],status=g["status"])
        values,detail = score_cube(g,refs[i],negative[i],absent[i])
        for cut,stats in values.items():
            counts[fam,code,cut].update(stats)
        per_image[code][i] = values[90]
        cases.append(dict(**info,**values[90]))
        trace.append(dict(**info,**detail))
    summary = []
    for (fam,code,cut),stats in sorted(counts.items()):
        check((stats["images"],stats["primary"],stats["edges"])==
              (len(rows[code]),sum(bool(x["hit"]) for x in rows[code]),sum(x["e"] for x in rows[code])),
              "old counts "+code)
        summary.append(dict(family=fam,condition=code,cut=cut,**stats))
    labels = [(a["base"],a["other"]) for a in primary["comparisons"]]
    labels.extend((c["base"],c["other"]) for c in extra["comparisons"] if c["metric"]=="relation")
    labels.extend((("V01","V02"),("V01","V03"),("V02","V03")))
    pairs = list(contrasts(sorted(set(labels)),per_image))
    data = {"summary.tsv":table(summary),"paired.tsv":table(pairs),
            "images.tsv.gz":gzip.compress(table(cases),mtime=0),
            "matches.jsonl.gz":gzip.compress(b"".join(packed(r)+b"\n" for r in trace),mtime=0)}
    seal = dict(sources=proof,code=sha(Path(__file__)),views=len(cases),conditions=len(per_image),
                contrasts=len(set(labels)),outputs={k:digest(v) for k,v in data.items()})
    data["receipt.json"] = packed(seal)+b"\n"
    save("results",data,save_files)
    print(digest(seal),seal["views"],seal["conditions"],seal["contrasts"])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    analysis(p.parse_args().save)
