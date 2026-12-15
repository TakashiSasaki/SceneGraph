"""Secondary diagnostics: compare two already indexed public runs on identical positives."""
import argparse
from collections import Counter
from pathlib import Path

from frames import digest,lines,load,save
from model_inputs import HERE
from process_predictions import check_archive


def samples(report,condition):
    details=load(report)
    archive=HERE/details["archive"]
    check_archive(archive)
    if details["source"]!="public" or condition not in details["summary"]:
        raise ValueError("Condition is not in this public archive")
    metrics=archive/"metrics"
    cat=load(metrics/"measurement.json")
    by_class=cat["results"]["public/"+condition]["boxes"]["by_label"]
    units=load(metrics/"public"/condition/"detections.json")["units"]
    probes=list(lines(metrics/"public"/condition/"public_queries.jsonl"))
    selected={r["id"]:r for r in lines(archive/"predictions.jsonl") if r["condition"]==condition}
    summary=dict(condition=condition,report=report.name,report_sha256=digest(report),
          image_hashes={k:r["sha256"] for k,r in selected.items()},truth=cat["annotation_hashes"],
          queries=details["specification"]["questions_sha256"])
    sets={"position":{u["unit_id"]:bool(u["location_hits"]) for u in units},
          "named":{u["unit_id"]:bool(u["hits"]) for u in units},
          "hit1":{v["query_id"]:v["hit1"] for v in probes},
          "hit3":{v["query_id"]:v["hit3"] for v in probes},
          "hit_any":{v["query_id"]:max(v["iou_by_candidate"],default=0)>=.50 for v in probes}}
    detections={(i,tuple(n["bbox"]),n["label"]) for i,r in selected.items() for n in r["nodes"]}
    return summary,sets,detections,by_class


def compare(first,last):
    a,x,ca,la=first
    b,y,cb,lb=last
    if any(a[k]!=b[k] for k in ("image_hashes","truth","queries")):
        raise ValueError("Different frame samples, annotations or questions")
    changes={}
    for key in x:
        if x[key].keys()!=y[key].keys():
            raise ValueError("Paired metrics require identical units")
        wins=sorted(i for i in x[key] if not x[key][i] and y[key][i])
        losses=sorted(i for i in x[key] if x[key][i] and not y[key][i])
        changes[key]=dict(before=sum(x[key].values()),after=sum(y[key].values()),
                          gained=len(wins),lost=len(losses),new_units=wins,lost_units=losses)
        print(key,changes[key]["before"],changes[key]["after"],"+",len(wins),"-",len(losses))
    labels={k:dict(n=la[k]["n"],before=int(la[k]["named"]),after=int(lb[k]["named"]))
           for k in sorted(la) if la[k]["named"] or lb[k]["named"] or k in ("Shelf","Bookcase","Box")}
    return dict(reference=a,comparison=b,paired=changes,
                candidates=dict(note="Unique tuples of frame, exact normalized box and label",
                    before=len(ca),after=len(cb),gained=len(cb-ca),lost=len(ca-cb),kept=len(ca&cb),
                    by_label_gained=Counter(k[2] for k in cb-ca),by_label_lost=Counter(k[2] for k in ca-cb)),
                named_by_class=labels)


if __name__=="__main__":
    arg=argparse.ArgumentParser()
    arg.add_argument("first",type=Path)
    arg.add_argument("first_condition")
    arg.add_argument("last",type=Path)
    arg.add_argument("last_condition")
    arg.add_argument("out",type=Path)
    a=arg.parse_args()
    result=compare(samples(a.first,a.first_condition),samples(a.last,a.last_condition))
    if a.out.exists() and load(a.out)!=result:
        raise ValueError("Use a new file for a new comparison")
    if not a.out.exists():
        save(a.out,result)
    print(result["named_by_class"],result["candidates"])
