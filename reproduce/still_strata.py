"""Separate a fixed detector word list from geometric and search errors on the 38 photos."""
import argparse
import json
from collections import Counter,defaultdict

import still38 as s
from still_view import table
from tum_lookup import check,tsv,unique,write_or_verify
from history import norm


def vocabulary(folder):
    calls=table(folder,"calls.tsv.gz")
    names=defaultdict(Counter)
    for r in calls:
        words=[w.strip() for w in r["query"].split(".") if w.strip()]
        check(len(words)==(1 if r["run"]=="public-single-v1" else 10),"unexpected query size")
        names[r["run"]].update(words)
    words=names["public-single-v1"]
    check(len(words)==50 and set(words.values())=={38} and names["public-v1"]==words and
          names["public-tile-v1"]==Counter({k:190 for k in words}),"changed detector vocabulary")
    by=defaultdict(list)
    for w in sorted(words):
        event=s.measure.lookup_event({"features":{"name":w,"aliases":[w]}})
        by[norm(event["features"]["name"])].append(w)
    return by


def info(unit,words,targets):
    (frame,box),=unit["boxes"].items()
    x,y,b,d=box
    area=(b-x)*(d-y)
    check(0<area<=1,"invalid area")
    label=unit["name"]
    candidates=words.get(norm(label),[])
    return dict(photo=frame.split(":")[0][6:],unit=unit["unit_id"],name=label,
                available="yes" if candidates else "no",words="|".join(candidates) or "-",
                queried="yes" if label in targets else "no",area=format(area,".10g"),
                size="under_1pct" if area<.01 else "1_to_under_10pct" if area<.10 else "at_least_10pct")


def portion(v):
    return f"{sum(v)/len(v):.6f}" if v else "-"


def score(k,bucket,subset,reference):
    photos=defaultdict(Counter)
    classes=defaultdict(Counter)
    for x in subset:
        for tgt in (photos[x["photo"]],classes[x["name"]]):
            tgt.update(n=1,position=int(x["position"]),named=int(x["named"]))
    stats=dict(condition=k,group=bucket,photos=len(photos),classes=len(classes),positive_boxes=len(subset))
    for metric in ("position","named"):
        c=Counter((int(reference[x["unit"]][metric]),int(x[metric])) for x in subset)
        stats.update({metric:c[1,1]+c[0,1],metric+"_gain":c[0,1],metric+"_loss":c[1,0],
                      metric+"_per_photo":portion([p[metric]/p["n"] for p in photos.values()]),
                      metric+"_per_class":portion([p[metric]/p["n"] for p in classes.values()])})
    return stats


def search(k,rows,labels):
    for name in labels:
        sub=[x for x in rows if x["label"]==name]
        check(len({x["photo"]for x in sub})==len(sub)==38,"question panel")
        by={a:[x for x in sub if x["case"]==a] for a in ("positive","absent","unchecked")}
        hits=lambda key:sum(int(x[key])for x in by["positive"]) if not k.startswith("R0") else "-"
        yield dict(condition=k,label=name,query=sub[0]["query"],photos=len(sub),positive=len(by["positive"]),
            positive_return=sum(int(x["returned"])for x in by["positive"]),
            top1=hits("hit1"),top3=hits("hit3"),any_hit=hits("hit_any"),absent=len(by["absent"]),
            absent_return=sum(int(x["returned"])for x in by["absent"]),unchecked=len(by["unchecked"]),
            unchecked_return=sum(int(x["returned"])for x in by["unchecked"]))


def link(boxes,lookup,q,definitions):
    """Allocate missed positive queries by the first failed necessary condition."""
    record=lookup[q["condition"],"still_"+q["photo"]]
    expected=[x for x in boxes if x["name"]==q["label"] and x["photo"]==q["photo"]]
    check(expected and not q["condition"].startswith("R0-"),"positive query scope")
    matched=sum(int(x["position"])for x in expected)
    named=sum(int(x["named"])for x in expected)
    nodes={v["id"]:v for v in record["nodes"]}
    order=json.loads(q["order"])
    overlaps=json.loads(q["ious"])
    hit=next((i for i,v in enumerate(overlaps)if v>=.5),None)
    check((hit is not None)==(q["hit_any"]=="1"),"hit status")
    r=dict(condition=q["condition"],photo=q["photo"],question=q["question"],label=q["label"],query=q["query"],
           outcome=q["status"],boxes=len(expected),position=matched,named=named,returned=len(order),
           first=hit+1 if hit is not None else "-",state=q["state"],event="-",unit="-",label_raw="-",
           detection_name="-",search_name="-",same_name="-",iou="-")
    if hit is not None:
        node=nodes[order[hit].split(":00000000.")[-1]]
        raw=node["label"]
        name=s.measure.lookup_event({"features":{"name":raw,"aliases":[raw]}})["features"]["name"]
        best,unit=max((s.iou(node["bbox"],next(iter(definitions[x["unit"],]["boxes"].values()))),x["unit"])
                      for x in expected)
        check(best==overlaps[hit],"not the selected box")
        r.update(event=order[hit],unit=unit,label_raw=raw,detection_name=name,search_name=s.bridge.canonical(raw),
                 same_name=int(norm(name)==norm(q["label"])),iou=f"{best:.6f}")
        stage="top1" if hit==0 else "top3_only" if hit<3 else "later"
    elif q["status"]!="ok":
        stage="failed"
    elif not nodes:
        stage="no_nodes"
    elif not order:
        stage="no_return"
    else:
        stage="no_overlap"
    r["result"]=stage
    return r


def flow_summary(group):
    states=Counter(x["result"] for x in group)
    keys=("failed","no_nodes","no_return","no_overlap","later","top3_only","top1")
    check(sum(states[k]for k in keys)==len(group)==42,"query accounting")
    return dict(condition=group[0]["condition"],positive=len(group),**{k:states[k]for k in keys},
        any_hit=sum(x["first"]!="-" for x in group),
        different_name=sum(x["same_name"]==0 for x in group),
        matched_without_named=sum(x["first"]!="-" and not x["named"] for x in group),
        named_without_match=sum(x["first"]=="-" and x["named"]>0 for x in group))


def summary(direct=False):
    root=s.DATA/"detectors"
    vocab=vocabulary(root)
    terms=sorted(s.measure.QUERY.values())
    definitions=[info(u,vocab,terms) for u in s.read(s.GOLD)["boxes"]]
    units={u["unit"]:u for u in definitions}
    check(len(units)==len(definitions)==626 and sum(u["available"]=="yes" for u in definitions)==268,
          "different box or word coverage")
    groups=["all","in_vocab","outside_vocab","queried","under_1pct","1_to_under_10pct","at_least_10pct"]
    sizes=groups[4:]
    kinds=sorted({u["name"] for u in definitions})
    groups.extend("in_vocab_"+a for a in sizes)
    groups.extend("class_"+name for name in kinds)
    stats=[]
    questions=[]
    links=[]
    gold=unique(s.read(s.GOLD)["boxes"],"unit_id")
    ref=None
    for folder in ([root,s.DATA/"direct"]if direct else [root]):
        boxes=table(folder,"boxes.tsv.gz")
        lookup=unique(s.rows(folder/"predictions.jsonl.gz"),"condition","clip_id")
        allq=table(folder,"queries.tsv.gz")
        for method in table(folder,"methods.tsv"):
            k=method["condition"]
            sub=[x for x in allq if x["condition"]==k]
            check(len(sub)==380,"incomplete search records")
            questions.extend(search(k,sub,terms))
            if k.startswith("R0"):
                continue
            data=[v for v in boxes if v["condition"]==k]
            links.append([link(data,lookup,q,gold)for q in sub if q["case"]=="positive"])
            keyed={x["unit"]:x for x in data}
            check(set(units)==set(keyed) and len(data)==626,"unit coverage")
            if k=="R2-D":
                ref=keyed
            buckets=defaultdict(list)
            for x in data:
                u=units[x["unit"]]
                check(x["name"]==u["name"] and x["photo"]==u["photo"],"changed box identity")
                keys=["all","class_"+u["name"],u["size"]]
                if u["available"]=="yes":
                    keys+=["in_vocab","in_vocab_"+u["size"]]
                else:
                    keys+=["outside_vocab"]
                    if k.startswith("R2-"):
                        check(x["named"]=="0","unanticipated out-of-vocabulary match")
                if u["queried"]=="yes":
                    keys+=["queried"]
                for key in keys:
                    buckets[key].append(x)
            check(set(buckets)==set(groups),"missing or extra category")
            for g in groups:
                row=score(k,g,buckets[g],ref)
                if g=="all":
                    check(all(row[col]==int(method[col]) for col in ("named","position")),"score mismatch")
                stats.append(row)
    return {"paths.tsv":tsv([x for group in links for x in group]),"stages.tsv":tsv([flow_summary(g)for g in links]),
            "units.tsv":tsv(definitions),"strata.tsv":tsv([x for x in stats if not x["group"].startswith("class_")]),
            "by-class.tsv":tsv([x for x in stats if x["group"].startswith("class_")]),
            "by-target.tsv":tsv(questions)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--direct",action="store_true")
    a=p.parse_args()
    write_or_verify(s.DATA,summary(a.direct),a.save)
