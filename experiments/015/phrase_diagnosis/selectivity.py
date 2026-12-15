"""How often does a V03 pair accept several predicates? Post-hoc dev diagnostics only."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import gzip
import io
import json

FOLDER=Path(__file__).resolve().parent/"reports/spatial-v1"
PREDICATES=("holding","wearing","riding","on")


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def data(name,expected):
    b=(FOLDER/name).read_bytes()
    require(sha256(b).hexdigest()==expected,"changed "+name)
    return b


def triple(x):
    return x["subject_id"],x["predicate"],x["object_id"]


def per_pair(record,pair):
    a,b=[v["id"] for v in pair["local"]]
    require(pair["status"]=="ok" and not pair["failed_first"] and a!=b,"failed or ambiguous pair")
    candidates={triple(d):d for d in pair["decisions"]}
    require(len(pair["decisions"])==8 and set(candidates)=={
        (s,v,t) for s,t in [(a,b),(b,a)] for v in PREDICATES},"wrong directed decisions")
    passed={k for k,d in candidates.items() if d["reason"]=="accepted"}
    require(len(passed)==len(pair["edges"]) and passed==set(map(triple,pair["edges"])),"edge mismatch")
    # Never use a reference to decide the top predicate. Reject exact ties for first place.
    def top(key):
        if not passed:
            return None
        best=max(key(k) for k in passed)
        choices=[k for k in passed if key(k)==best]
        return choices[0] if len(choices)==1 else None
    scores=lambda k:pair["scores"][int(k[0]==b)][k[1]]["score"]
    weakest=lambda k:min(candidates[k]["against_nouns"],candidates[k]["against_reverse"])
    choices={"one":next(iter(passed)) if len(passed)==1 else None,"max_score":top(scores),"max_margin":top(weakest)}
    return dict(id=record["id"],pair=pair["pair"],slot=pair["slot"],accepted=sorted(passed),
                direction_count=len({k[0] for k in passed}),**choices)


def reduce():
    summary=json.loads((FOLDER/"summary.json").read_bytes())
    records=list(map(json.loads,gzip.decompress(data("predictions.jsonl.gz",summary["predictions"])).splitlines()))
    rows=[per_pair(r,x) for r in records for x in r["pairs"]]
    require(len(rows)==len({(r["id"],r["pair"]) for r in rows})==240,"pair coverage")
    # Scoring starts only after the three diagnostic choices have been made.
    labels=list(map(json.loads,data("selected.jsonl",summary["selected"]["details"]).splitlines()))
    truth={(r["id"],r["pair"]):triple(r["decision"]) for r in labels}
    require(len(truth)==len(labels)==22 and set(truth)<={(r["id"],r["pair"]) for r in rows},"target coverage")
    counts=Counter()
    errors=Counter()
    table=[]
    for r in rows:
        key=r["id"],r["pair"]
        accepted=r["accepted"]
        counts[len(accepted)]+=1
        ref=truth.get(key)
        text=lambda triple:">".join(triple) if triple else "-"
        item=dict(id=r["id"],pair=r["pair"],slot=r["slot"],directions=r["direction_count"],
                  edges=len(accepted),emissions="|".join(map(text,accepted)) or "-",target=text(ref),
                  included=int(ref in accepted) if ref else "-")
        for m in ("one","max_score","max_margin"):
            item[m]=text(r[m])
            errors[f"{m}_outputs"]+=int(bool(r[m]))
            errors[f"{m}_hits"]+=int(bool(ref) and ref==r[m])
        errors["mixed_direction"]+=int(r["direction_count"]>1)
        errors["hits"]+=int(ref in accepted)
        errors["edges"]+=len(accepted)
        table.append(item)
    require(all(errors[k]==summary["selected"]["totals"][v] for k,v in
                [("hits","hit"),("edges","edges")]),"baseline")
    totals=dict(emissions_per_pair=counts,reductions=errors,
        reference_decision=Counter(r["decision"]["reason"] for r in labels),
        gap_failure=Counter(f"noun_failed={r['noun_gap']<.05},reverse_failed={r['reverse_gap']<.05}"
                            for r in labels if r["decision"]["reason"]=="margin"))
    tsv=io.StringIO()
    out=csv.DictWriter(tsv,fieldnames=list(table[0]),delimiter="\t",lineterminator="\n")
    out.writeheader()
    out.writerows(table)
    return totals,tsv.getvalue().encode("utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    totals,tsv=reduce()
    for name,obj in [("selectivity.json",(json.dumps(totals,sort_keys=True,indent=2)+"\n").encode()),
                     ("selectivity.tsv",tsv)]:
        file=FOLDER/name
        if args.save and not file.exists():
            with file.open("xb") as f:
                f.write(obj)
        require(obj==file.read_bytes(),"changed "+name)
    print(totals)
