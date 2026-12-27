"""Audit raw edge endpoints and lost parent links in sealed stages of the 288-frame experiment."""
import argparse
from collections import Counter,defaultdict
import csv
import sys

import diagram_trials as d
from diagram_trial_view import localized
from tum_lookup import check,single_line,tsv,unique,write_or_verify

RAW=("neither","source_only","target_only","other_pair","reversed","wrong_relation","correct")
MISSING=("unavailable","item_missing","parent_missing","no_link","reversed","wrong_relation","conflict","correct")


def edge_status(src,dst,rel,gold):
    if src is None:
        return "neither"if dst is None else "target_only"
    if dst is None:
        return "source_only"
    if gold[src]["parent_id"]==dst:
        return "correct"if gold[src]["relation"]==rel else "wrong_relation"
    return "reversed"if gold[dst]["parent_id"]==src else "other_pair"


def target_status(usable,subject,parent,rel,links):
    if not usable:
        return "unavailable"
    if not subject:
        return "item_missing"
    if not parent:
        return "parent_missing"
    candidates=links.get(subject,set())
    if (rel,parent)in candidates:
        return "correct"if len(candidates)==1 else "conflict"
    if any(dest==parent for _,dest in candidates):
        return "wrong_relation"
    if any(dest==subject for _,dest in links.get(parent,set())):
        return "reversed"
    return "no_link"


def audit(condition,frames,truth,data,matches,parents):
    """Use the original assignment. Do not choose a best parent or reassign overlapping boxes."""
    details=defaultdict(list)
    for rec in matches:
        if rec["condition"]==condition:
            details[rec["frame_id"]].append(rec)
    edges,targets,coverage=[],[],[]
    for frame in frames:
        fid=frame["frame_id"]
        p=data[fid]
        valid=p["outcome"]=="ok"
        gold=truth[fid]
        ids=unique(p["nodes"],"id")
        info={v["reference"]:v for v in details.pop(fid,[])}
        check((set(info)==set(gold)if valid else not info and not ids and not p["edges"]),"reference assignment coverage")
        matched={ref:localized(v["event_id"],fid)for ref,v in info.items()if v["event_id"]}
        inverse={v:k for k,v in matched.items()}
        check(len(inverse)==len(matched)and all((key,)in ids for key in inverse),"inconsistent event IDs")
        head=dict(condition=condition,scene=frame["scene_id"],frame=fid,ms=frame["t_ms"])
        links=defaultdict(set)
        for j,e in enumerate(p["edges"],1):
            a,b,r=e["subject_id"],e["object_id"],e["predicate"]
            if r in parents:
                links[a].add((r,b))
            x,y=inverse.get(a),inverse.get(b)
            tag=edge_status(x,y,r,gold)
            edges.append(dict(**head,number=j,subject=a,predicate=r,target=b,parent_link=int(r in parents),
                src_label=single_line(ids[a,]["label"]),dst_label=single_line(ids[b,]["label"]),
                src_gold=x or "-",dst_gold=y or "-",src_role=gold[x]["kind"]if x else "-",
                dst_role=gold[y]["kind"]if y else "-",status=tag))
        counts=Counter(g["kind"]for g in gold.values())
        aligned=Counter(gold[ref]["kind"]for ref in matched)
        coverage.append(dict(**head,status=p["outcome"],valid=int(valid),proposals=len(ids),
                  proposal_containers=sum(n["kind"]=="container"for n in p["nodes"]),edges=len(p["edges"]),
                  conflicts=sum(len(x)>1 for x in links.values()),
                  **{c:counts[c]for c in ("item","container","place")},
                  **{c+"_hit":aligned[c]for c in ("item","container","place")}))
        for ref,record in sorted(gold.items()):
            if record["kind"]!="item":
                continue
            key=record["parent_id"]
            a=matched.get(ref)
            b=matched.get(key)
            pred=record["relation"]
            status=target_status(valid,a,b,pred,links)
            original=info.get(ref,{})
            check(bool(original.get("both"))==bool(a and b) and
                  bool(original.get("edge"))==(status=="correct"),"registered relation score changed")
            targets.append(dict(**head,reference=ref,name=single_line(record["features"]["name"]),
                   expected=pred,parent=key,parent_role=gold[key]["kind"],
                   parent_name=single_line(gold[key]["features"]["name"]),subject=a or "-",target=b or "-",
                   forward="|".join(sorted(rel for rel,to in links.get(a,()) if to==b))or "-",
                   backward="|".join(sorted(rel for rel,to in links.get(b,()) if to==a))or "-",
                   parent_choices=len(links.get(a,()))if a else "-",status=status))
    check(not details and len(targets)==4656 and len(coverage)==288 and
          len(edges)==sum(r["edges"]for r in coverage),"incomplete coverage")
    return coverage,edges,targets


def summary(method,cover,raw,required):
    for scene in ("all",*d.base.SCENES):
        def chosen(rows):
            return [x for x in rows if scene in ("all",x["scene"])]
        images,labels,units=map(chosen,(cover,raw,required))
        ready=[x for x in images if x["valid"]]
        types=Counter(x["status"]for x in labels)
        loss=Counter(x["status"]for x in units)
        check(set(types)<=set(RAW)and set(loss)<=set(MISSING),"unknown edge category")
        head=dict(condition=method,scene=scene,title=d.base.SCENES.get(scene,"全体"))
        both=sum(loss[k]for k in MISSING[3:])
        check(both+loss["parent_missing"]==sum(x["item_hit"]for x in images),"item count")
        check(len(units)==sum(x["item"] for x in images),"object count")
        yield (dict(**head,valid=len(ready),proposals=sum(x["proposals"]for x in ready),
               containers_out=sum(x["proposal_containers"]for x in ready),
               **{v:sum(x[v]for x in ready)for v in ("container","container_hit","place","place_hit","item","item_hit")},
               conflicts=sum(x["conflicts"]for x in ready),edges=len(labels),
               parent_edges=sum(x["parent_link"]for x in labels),
               **{k:types[k]for k in RAW}),
               dict(**head,expected=len(units),both=both,**{k:loss[k]for k in MISSING}))


def tables(phase):
    sys.path.insert(0,str(d.base.EX))
    import bridge
    frames,sources,_,truth,_,_,base=d.fixed_reference()
    outs=dict(base)
    records=d.read_rows(d.base.DEST,"matches")
    for step in d.ORDERS[:d.ORDERS.index(phase)+1]:
        extra,_,_=d.check_inputs(d.DEST/step,step,outs,list(sources.values()))
        outs.update(extra)
        records+=d.read_rows(d.DEST/step,"matches")
    labels,units,detail,all_edges,all_targets=[],[],[],[],[]
    fresh=set(d.METHODS[phase]) if phase!="G" else set(outs)
    with (d.DEST/phase/"graphs.tsv").open(encoding="utf8")as f:
        expected=unique(list(csv.DictReader(f,delimiter="\t")),"condition","scene")
    for key,data in outs.items():
        if key.startswith("R0-"):
            continue
        parts=audit(key,frames,truth,data,records,bridge.PARENTS)
        if key in fresh:
            for piece,values in zip((detail,all_edges,all_targets),parts,strict=True):
                piece.extend(values)
        for q,r in summary(key,*parts):
            labels.append(q)
            units.append(r)
            scr=expected.pop((key,q["scene"]))
            check((q["proposals"],q["edges"],q["valid"],q["item_hit"])==
                  tuple(int(scr[x])for x in ("nodes","edges","valid","matched_frames")),"different result archive")
    check(not expected,"unknown methods")
    return {"edge-sources.tsv":tsv(labels),"edge-losses.tsv":tsv(units),
            "edge-frames.tsv.gz":tsv(detail),"edge-targets.tsv.gz":tsv(all_targets),
            "edge-outputs.tsv.gz":tsv(all_edges) if all_edges else
               b"condition\tscene\tframe\tms\tnumber\tsubject\tpredicate\ttarget\tparent_link\tsrc_label\tdst_label\tsrc_gold\tdst_gold\tsrc_role\tdst_role\tstatus\n"}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage",choices=d.ORDERS[1:])
    ap.add_argument("--save",action="store_true")
    args=ap.parse_args()
    write_or_verify(d.DEST/args.stage,tables(args.stage),args.save)
