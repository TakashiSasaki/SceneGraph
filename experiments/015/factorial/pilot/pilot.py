"""Exploratory replay of compatible development controls. Never rank or select official follow-ups."""
import argparse
from collections import Counter,defaultdict
import gzip
import json
from pathlib import Path

import evidence
from evidence import HERE, EXP, FACTORIAL, DEV, ROOT, require, digest, sha, tab
from outcomes import (AUDIT, NEG, references, measure, totals, shifts, apply_reviews, reviews_from)
from design import GROUPS, CELLS, REGISTRY, registry, contrasts, prospective
from factorial import publish, tsv, jsonl
from score import packet, interactions
from sg_log import stream_rows


# Illustrations fixed independently of scores. Keep the roles stable even if a change is harmful.
EXAMPLES = {
    "solo": ("A-OQ-FQ", "C-FQ", "A-OQ-PQ", "B-JQ-PQ"),
    "with-D": ("A-D-FQ", "A-OQD-FQ", "A-D-PQ", "A-OQD-PQ"),
    "three": ("T03-Q-P-agree", "T03-G-P-agree", "T03-Q-withD", "T03-G-withD"),
}
PROSPECTIVE = FACTORIAL/"reports/design-v1"
FIELDS_OF_INTEREST = ("hit","both","missing_endpoints","miss_after_endpoints","reverse","edges",
                      "nonempty","absent_edges","unresolved_edges","errors")


def design():
    arms = registry()
    cs = contrasts(arms)
    plans = list(prospective(cs,arms))
    require(cs == tab(PROSPECTIVE/"contrasts.tsv") and plans == tab(PROSPECTIVE/"compositions.tsv"),
            "different parent design")
    wanted = [r for r in plans if r["action"] in ("registered","derive_verify","subset_pairs")]
    require(Counter(r["action"] for r in wanted) == {"registered":20,"derive_verify":2,"subset_pairs":72},
            "wrong proposal count")
    for group,(a,b,c,d) in EXAMPLES.items():
        require(sum(r["group"] == group and r["base"] == a and r["both"] == d and
                    {r["change1"],r["change2"]} == {b,c} for r in wanted) == 1,
                "example not in design")
    return wanted,[c for c in cs if c["selection"] == "eligible"]


def interaction(series, metric):
    require(len(series) == 4 and len({tuple(x["image"] for x in col) for col in series}) == 1
            and series[0], "unmatched images")
    values = [totals(col)[metric] for col in series]
    if None in values:
        return dict(neither=values[0],first=values[1],second=values[2],both=values[3],
                    first_alone=None,first_given_second=None,second_alone=None,second_given_first=None,
                    interaction=None)
    a,b,c,d = values
    return dict(neither=a,first=b,second=c,both=d,first_alone=b-a,first_given_second=d-c,
                second_alone=c-a,second_given_first=d-b,interaction=d-b-c+a)


def compare(units, plans):
    cells, examples, paired, grid = [],[],[],[]
    for group in GROUPS:
        names = EXAMPLES[group]
        columns = [units[n] for n in names]
        for cell,code in zip(CELLS,names,strict=True):
            cells.append(dict(reference_key="dev40/"+group+"-"+cell,group=group,cell=cell,
                              condition=code,scope="illustration_only",**totals(units[code])))
        for k in FIELDS_OF_INTEREST:
            examples.append(dict(group=group,metric=k,n=len(columns[0]),**interaction(columns,k)))
        for i,j in ((0,1),(0,2),(2,3),(1,3),(0,3)):
            paired.append(dict(group=group,base=names[i],change=names[j],n=len(columns[0]),
                               **shifts(columns[i],columns[j])))
    # The existing helper takes a 4-row correspondence, not a decision about selection.
    ready = [dict(r,state="registered") for r in cells if not r["failed"] and not r["pending"]]
    ready = [r for r in ready if sum(t["group"] == r["group"] for t in ready) == 4]
    for actual in interactions(ready,units):
        single, = [e for e in examples if e["group"] == actual["group"] and e["metric"] == actual["metric"]]
        require(single["interaction"] == actual["interaction_sum"], "prior factorial code mismatch")
    for p in plans:
        names = [p[k] for k in ("base","change1","change2","both")]
        series = [units[k] for k in names]
        require(len(set(names)) == 4, "duplicated intervention")
        for k in FIELDS_OF_INTEREST:
            grid.append(dict(group=p["group"],action=p["action"],control=names[0],axis1=names[1],
                             axis2=names[2],joint=names[3],metric=k,n=len(series[0]),**interaction(series,k)))
    return cells,examples,paired,grid


def split_units(units,name):
    yield "all",units
    if name == "dev40-v1":
        old = {r["id"] for r in stream_rows(EXP/"dataset/dev8.jsonl")}
        for part,inside,n in (("dev8",True,8),("remaining32",False,32)):
            subset = {k:[r for r in v if (r["image"] in old) == inside] for k,v in units.items()}
            require(all(len(v) == n for v in subset.values()),"cohort coverage")
            yield part,subset


def available(units, pairs):
    for r in pairs:
        a,b = r["base"],r["change"]
        missing = [k for k in (a,b) if k not in units]
        fields = shifts(units[a],units[b]) if not missing else {"ready":0}
        yield dict(group=r["group"],base=a,change=b,missing="|".join(missing),
                   pilot_complete=fields["ready"],new_hit=fields.get("hit_gained"),
                   lost_hit=fields.get("hit_lost"),human_error_reduction=fields.get("errors_reduction"))


def build(name, paths=(), reviewer="", blind=False):
    plans,pairs = design()
    s,targets,source = evidence.inputs(name)
    labels,candidates = references()
    recipes = evidence.candidate_recipes(plans)
    units,cases,missing,gaps = defaultdict(list),{},[],[]
    for gt in targets:
        ident = gt["id"]
        items,needed,absent = evidence.build(s,gt,recipes)
        missing.extend(needed)
        gaps.extend(absent)
        for code,rec in items.items():
            units[code].append(measure(s.by_id[ident],gt,rec,labels,candidates[ident],cases))
    require(len(units) == 134 and all(len(v) == DEV[name] for v in units.values()), "incomplete inventory")
    reviews = reviews_from(paths,reviewer,cases)
    apply_reviews(units,reviews)
    inventory = list(available(units,pairs))
    files = {"observations.jsonl.gz":gzip.compress(jsonl(r for k in sorted(units) for r in units[k]),mtime=0),
             "missing_pairs.jsonl.gz":gzip.compress(jsonl(gaps),mtime=0),
             "missing_recrops.jsonl":jsonl(missing), "eligible_coverage.tsv":tsv(inventory)}
    facts = {}
    for split,section in split_units(units,name):
        cells,examples,paired,grid = compare(section,plans)
        outcomes = [dict(condition=k,**totals(section[k])) for k in sorted(section)]
        suffix = "" if split == "all" else "-"+split
        for stem,rows in (("cells",cells),("effects",examples),("contrasts",paired),
                          ("design_options",grid),("outcomes",outcomes)):
            files[stem+suffix+".tsv"] = tsv(rows)
        facts[split] = dict(images=next(iter(outcomes))["n"],complete_conditions=sum(
            r["observed"] == r["n"] for r in outcomes), examples=len(cells),
            complete_options=Counter(r["group"] for r in grid if r["metric"] == "hit"
                                     and r["interaction"] is not None),
            by_action=Counter(r["action"] for r in grid if r["metric"] == "hit"
                              and r["interaction"] is not None),
            distinct_subset_policies=len({r["joint"] for r in grid if r["action"] == "subset_pairs"
                                          and r["metric"] == "hit" and r["interaction"] is not None}),
            options=Counter(r["group"] for r in plans))
    deps = [HERE/n for n in ("pilot.py","outcomes.py","evidence.py")]
    deps.extend(FACTORIAL/n for n in ("design.py","factorial.py","reuse.py","score.py"))
    deps.extend(EXP/n for n in ("sg_log.py","evaluate_core.py","evaluate_extras.py","combinations.py",
                               "graphs.py","review_human.py","detector.py","vision.py","review.html",
                               "dataset/dev8.jsonl","dataset/dev40.jsonl"))
    deps.extend([REGISTRY,NEG,PROSPECTIVE/"contrasts.tsv",PROSPECTIVE/"compositions.tsv",
                 AUDIT/"receipt.json",AUDIT/"candidate_receipt.json"])
    receipt = dict(scope="exploratory development replay",run=name,source=source,formal_selection=False,
                   formal_rows_completed=0, independent=False, inference_requests=0, first_attempt=True,
                   splits=facts, conditions=len(units), expected_rows=sum(len(v) for v in units.values()),
                   states=Counter(u["state"] for rows in units.values() for u in rows),
                   eligible_arms=len({r[k] for r in pairs for k in ("base","change")}),
                   eligible_deltas=Counter(r["group"] for r in pairs),
                   complete_pilot_deltas=Counter(r["group"] for r in inventory if r["pilot_complete"]),
                   noncore_recalculated=Counter(u["proof"]["origin"] for series in units.values() for u in series
                                               if u["state"] == "ok" and u["proof"]["origin"] != "saved_core"),
                   recrop_needed=len(missing),unique_recrops=len({r["required"] for r in missing}),
                   subset_gaps=len(gaps),distinct_scope_requests=len({r["request_sha256"] for r in gaps}),
                   distinct_missing_requests=len({r["required"] for r in missing} |
                                                 {r["request_sha256"] for r in gaps if r["status"] in evidence.ec.PENDING}),
                   review_protocol="015-blind-v1",reviewer=reviewer,review_files=[sha(f) for f in paths],
                   unique_cases=len(cases),reviewed=len(reviews),
                   edge_occurrences=sum(len(u["cases"]) for series in units.values() for u in series),
                   reference_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in deps},
                   files={k:digest(v) for k,v in files.items()})
    files["summary.json"] = json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2).encode()+b"\n"
    private = packet(cases,{r["sha256"]:r for r in s.by_id.values()}) if blind else {}
    return files,private,receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",choices=DEV)
    parser.add_argument("--blind",action="store_true")
    parser.add_argument("--review",action="append",type=Path,default=[])
    parser.add_argument("--reviewer",default="")
    out = parser.add_mutually_exclusive_group(required=True)
    out.add_argument("--save")
    out.add_argument("--check")
    args = parser.parse_args()
    name = args.save or args.check
    require(bool(args.review) == bool(args.reviewer.strip()), "reviewer and files required together")
    files,blind,receipt = build(args.run,args.review,args.reviewer,args.blind)
    report = HERE/".local/reviewed" if args.review else HERE/"reports"
    publish(report,name,files,bool(args.check))
    if args.blind:
        publish(HERE/".local/blind",name,blind,bool(args.check))
    print(args.run,receipt["states"],"reviewed",receipt["reviewed"],"/",receipt["unique_cases"],
          "missing P",receipt["unique_recrops"],"receipt",digest(files["summary.json"]))


if __name__ == "__main__":
    main()
