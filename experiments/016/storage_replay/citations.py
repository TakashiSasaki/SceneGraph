"""Do the original cited frame IDs include the chosen provisional event endpoints?"""
from collections import defaultdict
import csv
import math

from observations import HERE,NS,require


def checkpoints(events,snapshots):
    lookup={e["event_id"]:e for e in events}
    by_query={}
    with (HERE/"checkpoints.tsv").open(encoding="utf8") as f:
        for line in csv.DictReader(f,delimiter="\t"):
            q=line["question"]
            snap=snapshots[q]
            codes=[line["last_direct"],*line["other_ends"].split()]
            chosen=[lookup["test-"+code] for code in codes if code!="-"]
            anchors=sorted(chosen,key=lambda e:(e["known_ns"],e["event_id"]))
            direct=chosen[0]
            require(q not in by_query and direct["event_id"]==snap["last_direct_location"]["event_id"]
                    and direct["observation"]=="direct" and direct["entity"]==snap["scenario_target"]
                    and all(e["clip"]==q.split("-")[0] and e["known_ns"]<=snap["at_ms"]*NS for e in anchors),
                    "checkpoint outside reference")
            by_query[q]=dict(focus=line["question_focus"],last_id=direct["event_id"],
                      last=direct["evidence"][-1],events=[e["event_id"] for e in anchors],
                      required=list(dict.fromkeys(e["evidence"][-1] for e in anchors)))
    require(by_query.keys()==snapshots.keys(),"question mismatch")
    return by_query


def chance(population,selected,required):
    """Uniform sampling without replacement. Output is an expectation, not a sampled result."""
    n,k=len(population),len(selected)
    m=len(required)
    require(k<=n and m>0,"bad draw size")
    if not required<=set(population) or k<m:
        return 0.
    return math.comb(n-m,k-m)/math.comb(n,k)


def pair_chance(pool,k,last,others):
    """Select the final direct frame AND at least one other chosen checkpoint."""
    if k<2 or last not in pool:
        return 0.
    require(last not in others and k<=len(pool),"pair scope")
    n=len(pool)
    m=len(others&pool)
    return (math.comb(n-1,k-1)-math.comb(n-1-m,k-1))/math.comb(n,k)


def compare(frames,row,anchor,reference):
    clock=lambda fid:frames[fid]["head_relative_ns"]
    direct=anchor["last"]
    required=set(anchor["required"])
    pool=set(row["presented"])
    require(all(frames[f]["segment"]==row["q"].split("-")[0] and clock(f)<=row["known_ns"]
                for f in required|pool),"future or wrong assignment")
    data=dict(**row,**anchor,candidate=reference["provisional_status"],last_ns=clock(direct),
              chain_size=len(required),missing_inputs=sorted(required-pool),last_available=direct in pool,
              chain_available=required<=pool)
    if row["outcome"]!="ok":
        require(not row["cited"] and row["category"] is None,"invalid citation recycled")
        return data
    cite=set(row["cited"])
    require(len(cite)==len(row["cited"]) and cite<=pool,"invalid references")
    k=len(cite)
    ordered=sorted(pool,key=lambda f:(clock(f),f))
    recent=set(ordered[len(pool)-k:])
    first=set(ordered[:k])
    last=max(map(clock,cite),default=None)
    key=[f for f in cite if abs(clock(f)-clock(direct))<=100*NS]
    rest=required-{direct}
    def pair(group):
        return direct in group and bool(group & rest)
    return dict(data,citation_count=k,cited_max_ns=last,last_cited=direct in cite,
                nearby_time_only=bool(key),too_late_for_last=bool(last is not None and last>clock(direct)),
                last_is_latest_citation=direct in cite and last==clock(direct),chain_covered=required<=cite,
                chain_budget=(k>=len(required)),missing_citations=sorted((required&pool)-cite),
                cited_fraction=len(cite&required)/len(required),
                pair_available=pair(pool),pair_cited=pair(cite),recent_pair=pair(recent),first_pair=pair(first),
                uniform_pair=pair_chance(pool,k,direct,rest),
                recent_last=direct in recent,recent_chain=required<=recent,first_last=direct in first,
                first_chain=required<=first,uniform_last=chance(pool,cite,{direct}),
                uniform_chain=chance(pool,cite,required))


def group(rows):
    good=[x for x in rows if x["outcome"]=="ok"]
    bad=len(rows)-len(good)
    result=dict(n=len(rows),valid=len(good),invalid=bad,attempts=len({r["attempt"] for r in rows}),
                reused=sum(r["state"]=="reused" for r in rows),
                points=sum(r["chain_size"] for r in good),no_cites=sum(not r["cited"] for r in good),
                no_input=sum(not r["chain_available"] for r in good),
                budget_short=sum(r["chain_available"] and not r["chain_budget"] for r in good),
                selection_miss=sum(r["chain_available"] and r["chain_budget"] and not r["chain_covered"] for r in good))
    for field in ("citation_count","last_available","last_cited","last_is_latest_citation","too_late_for_last",
                  "nearby_time_only","chain_available","chain_covered","recent_last","first_last",
                  "uniform_last","recent_chain","first_chain","uniform_chain"):
        result[field]=round(sum(x[field] for x in good),4)
    require(result["chain_covered"]+result["selection_miss"]+result["budget_short"]+
            result["no_input"]==result["valid"],"chain accounting")
    unknown=[x for x in good if x["candidate"]=="unknown"]
    result.update(unknown_cases=len(unknown),unknown_label=sum(x["category"]=="unknown" for x in unknown),
                  unknown_with_last=sum(x["category"]=="unknown" and x["last_cited"] for x in unknown),
                  last_with_nonunknown=sum(x["category"]!="unknown" and x["last_cited"] for x in unknown))
    multiple=[r for r in good if r["chain_size"]>1]
    result["multi"]=len(multiple)
    for name in ("pair_available","pair_cited","recent_pair","first_pair","uniform_pair"):
        result[name]=round(sum(x[name] for x in multiple),4)
    return result


def pooled(details):
    buckets=defaultdict(list)
    for row in details:
        stage=row["stage"]
        scopes=["all",row["model"]+"/"+row["mode"],row["q"][:3],
                "one" if row["chain_size"]==1 else "multiple","status/"+row["candidate"]]
        for k in scopes:
            buckets[stage,k].append(row)
    return [dict(stage=stage,scope=scope,**group(entries)) for (stage,scope),entries in sorted(buckets.items())]


def compare_pairs(rows,dimension):
    axes=["q","model","mode","stage"]
    axes.remove(dimension)
    indexed=defaultdict(dict)
    for x in rows:
        group_key=tuple(x[k] for k in axes)
        require(x[dimension] not in indexed[group_key],"duplicate pair")
        indexed[group_key][x[dimension]]=x
    src,dst=("head","both") if dimension=="mode" else ("SEQ","CHECK")
    results=[]
    for key,pair in sorted(indexed.items()):
        a,b=pair[src],pair[dst]
        valid=a["outcome"]==b["outcome"]=="ok"
        same=a["panel"]==b["panel"]
        require(a["required"]==b["required"] and (dimension!="stage" or same),"unmatched comparisons")
        d=dict(zip(axes,key),left=a["task"],right=b["task"],same_panel=same,valid=valid)
        for metric in ("last_available","last_cited","chain_available","chain_covered"):
            d[metric]="invalid" if not valid else {
                (True,True):"both",(False,False):"neither",(False,True):"gain",(True,False):"loss"
            }[a[metric],b[metric]]
        results.append(d)
    return results
