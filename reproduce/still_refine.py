"""Follow a fixed candidate through selection, naming and ranked search on 38 annotated photos."""
import argparse
from collections import Counter,defaultdict
import csv
from itertools import combinations
import json

import still38 as s
import recognition as model
from tum_lookup import check,sha,tsv,write_or_verify,unique,single_line

RUN="public-v1"
FULL=s.ROOT/".local/recognition-full-016/runs"/RUN
DEST=s.DATA/"refine"
PRED="predictions.jsonl.gz"
DIRECT=s.DIRECT
DINO=tuple(k for methods in s.CONDITIONS.values()for k in methods)
BASE=tuple(model.BASE)
NEW=tuple(model.REFINE)
TOTAL=BASE+NEW
PREFIX=s.DATA/"direct/versions.tsv"
OUTCOMES=("ok","invalid","truncated","upstream_failed","incomplete")


def versions():
    with PREFIX.open(encoding="utf8",newline="")as f:
        saved=list(csv.DictReader(f,delimiter="\t"))
    check(Counter(x["condition"]for x in saved)=={c:38 if c in BASE else 10 for c in TOTAL},"base stage coverage")
    return unique(saved,"task")


def inputs():
    direct=list(s.rows(s.DATA/"direct"/PRED))
    detectors=list(s.rows(s.DATA/"detectors"/PRED))
    s.validate(direct,DIRECT)
    s.validate(detectors,DINO)
    return [x for x in direct+detectors if x["run_id"]==RUN]


def validated(data,run=RUN,initial=False):
    old=versions()
    chosen=unique(data,"condition","clip_id")
    files=s.photos()
    targets={x[0]for x in old} if initial else {k+"/"+c+"_00000000"for k in TOTAL for c in files}
    check(set(x["task_id"]for x in data)==targets and len(chosen)==len(targets),"missing or repeated photo request")
    if not initial:
        s.validate(data,TOTAL)
    for (k,c),row in chosen.items():
        task=row["task_id"]
        f=files[c]
        check(k in TOTAL and row["run_id"]==run and row["id"]==c+"_00000000" and
              task==k+"/"+row["id"] and row["t_ms"]==0 and row["sha256"]==f["photo_sha256"] and
              row["frame_id"]==f["frame_id"] and row["outcome"] in OUTCOMES,"image or task identity")
        check(row["outcome"]=="ok" or not (row["edges"] or row["nodes"]),"unusable output has a graph")
        if run==RUN and (task,)in old:
            prior=old[task,]
            check(sha(s.packed(row))==prior["record_sha256"] and row["outcome"]==prior["outcome"],
                  "changed output from the earlier snapshot")
    for row in inputs() if run==RUN else []:
        check(chosen[row["condition"],row["clip_id"]]==row,"changed base graph")
    return chosen


def export(folder):
    p=folder/"predictions.jsonl"
    initial=sha(p.read_bytes())
    cfg=s.read(folder/"manifest.json")
    summary=s.read(folder/"summary.json")
    check(folder.name==cfg["run_id"] and cfg["config"]["dataset"]=="public"
          and cfg["config"]["selection"]=="all" and tuple(cfg["config"]["conditions"])==TOTAL
          and cfg["config"]["sources"]==list(s.rows(s.EX/"inputs/public.jsonl")),"wrong inputs")
    check(summary["logical_tasks"]==798 and summary["first_open"] is None and
          summary["attempts"]==summary["attempt_ends"],"unfinished refinement")
    data=list(s.rows(p))
    by=validated(data,folder.name)
    check(sha(p.read_bytes())==initial,"updated while exporting")
    return b"".join(s.packed(by[k,c])for k in NEW for c in sorted(s.photos()))


def prepare(index,k,c):
    check(k in NEW,"not a verification method")
    a=index[k,c]
    src=model.upstream(k)
    failed=[m for m in src if index[m,c]["outcome"]!="ok"]
    pool,trace=([],[]) if failed else model.merge([(m,index[m,c]["nodes"])for m in src])
    check((a["outcome"]=="upstream_failed")==bool(failed),"upstream availability")
    check(pool or failed or a["outcome"]=="ok"and not a["nodes"],"unexpected empty proposal response")
    proposed=unique(pool,"id")
    retained=unique(a["nodes"],"id")
    check(retained.keys()<=proposed.keys() and all(proposed[uid]["bbox"]==r["bbox"]for uid,r in retained.items()),
          "candidate changed or invented")
    check(all((e["subject_id"],)in retained and (e["object_id"],)in retained and
              e["subject_id"]!=e["object_id"] and e["predicate"]in model.PRED for e in a["edges"]),
          "invalid edge endpoints")
    return a,src,failed,pool,trace,retained


def flow(index,cases):
    prior=versions()
    frames=[]
    detail=[]
    for k in NEW:
        for c in sorted(cases):
            a,src,failed,pool,trace,retained=prepare(index,k,c)
            n=len(trace)
            head=dict(condition=k,photo=c[6:],status=a["outcome"],phase="previous"if(a["task_id"],)in prior else "later")
            changed=0
            colored=0
            marked=0
            for candidate in pool:
                tag=candidate["id"]
                out=retained.get((tag,))
                changed_here=bool(out and candidate["label"].strip().casefold()!=out["label"].strip().casefold())
                changed+=changed_here
                colored+=bool(out and out.get("color","").strip())
                marked+=bool(out and out.get("text","").strip())
                detail.append(dict(**head,node=tag,origin=candidate["origin"],kept=int(bool(out)),
                    before=single_line(candidate["label"]),after=single_line(out["label"])if out else "-",
                    renamed=int(changed_here) if out else "-",
                    bbox=json.dumps(candidate["bbox"],separators=(",",":"))))
            frames.append(dict(**head,parents="|".join(src),failed="|".join(failed)or "-",
                proposed=n if not failed else "-",merged=n-len(pool) if not failed else "-",
                offered=len(pool) if not failed else "-",from_dino=sum(x["origin"]=="R2-D" for x in pool) if not failed else "-",
                requested=int(bool(pool)),no_candidates=int(not failed and not pool),
                nodes=len(retained),renamed=changed,colors=colored,texts=marked,edges=len(a["edges"]),
                with_nodes=int(bool(retained)),with_edges=int(bool(a["edges"])),source=a["source_ref"]or "-"))
    check(len(unique(frames,"condition","photo"))==len(NEW)*len(cases),"not all verification branches")
    return frames,detail


def rollup(frames):
    for k in NEW:
        group=[r for r in frames if r["condition"]==k]
        count=Counter(r["status"]for r in group)
        check(sum(count.values())==sum(r["requested"]+r["no_candidates"] for r in group)+count["upstream_failed"],
              "request coverage")
        columns="requested no_candidates proposed merged offered from_dino nodes renamed colors texts edges with_nodes with_edges".split()
        yield dict(condition=k,images=len(group),**{name:count[name]for name in OUTCOMES},
                   **{name:sum(r[name] for r in group if r[name]!="-")for name in columns})


def duplicated(index,cases):
    for c in sorted(cases):
        for l,r in (("R3-Q","R4-Q"),("R3-G","R4-G"),("R4-Q","R6-withD-Q"),("R4-G","R6-withD-G"),
                    ("R6-noD-Q","R6-withD-Q"),("R6-noD-G","R6-withD-G")):
            a,_,fa,pa,_,_=prepare(index,l,c)
            b,_,fb,pb,_,_=prepare(index,r,c)
            requested=bool(pa and pb)
            check(l[-1]==r[-1],"model changed")
            same=(model.graph_request(l[-1],None,pa)==model.graph_request(r[-1],None,pb))if requested else None
            yield dict(photo=c[6:],left=l,right=r,outcome_a=a["outcome"],outcome_b=b["outcome"],
                       offered_a="-"if fa else len(pa),offered_b="-"if fb else len(pb),
                       both_requests=int(requested),same_prompt=int(same) if requested else "-",
                       same_output=int(all(a[p]==b[p]for p in ("outcome","nodes","edges")))if requested else "-",
                       same_ref=int(a["source_ref"]==b["source_ref"])if requested else "-")


def competing(frame,row):
    """Use the registered bridge's own definition of contradictory parent assignments."""
    events,links,problems=s.bridge.convert([frame],{frame["frame_id"]:row},"features")
    flags={v["local_id"]:v["conflicts"]for v in links if "conflicts" in v}
    status={e["event_id"].rsplit(".",1)[-1]:e.get("status")for e in events}
    check(len(flags)==problems.get("multiple_parents",0)and all(status[k]=="unknown"for k in flags),
          "parent conflict evidence mismatch")
    return flags


def without_competing(frame,row):
    flags=competing(frame,row)
    if not flags:
        return row,[]
    edges=[e for e in row["edges"]if not(e["subject_id"]in flags and e["predicate"]in s.bridge.PARENTS)]
    alt=dict(row,edges=edges)
    check(not competing(frame,alt),"remaining conflicts")
    nodes=unique(row["nodes"],"id")
    details=[]
    for tag,parents in sorted(flags.items()):
        edges_removed=[e for e in row["edges"]if e["subject_id"]==tag and e["predicate"]in s.bridge.PARENTS]
        names=sorted({e["predicate"]+"."+e["object_id"]for e in edges_removed})
        check(len(names)==len(parents)>1,"distinct competing options")
        details.append(dict(condition=row["condition"],photo=frame["clip_id"][6:],node=tag,
            label=single_line(nodes[tag,]["label"]),options=len(parents),removed=len(edges_removed),parents="|".join(names)))
    check(sum(r["removed"]for r in details)==len(row["edges"])-len(alt["edges"]),"unrelated edges removed")
    return alt,details


def parent_tables(index,groups,context,methods=NEW):
    """Post hoc diagnostic. Drop all disputed parent edges, never choose a winning parent."""
    delta=[]
    subjects=[]
    changes=[]
    for k in methods:
        test={}
        for c,frame in sorted(context[0].items()):
            test[k,c],entries=without_competing(frame,index[k,c])
            subjects.extend(entries)
        before=groups[k]
        after=s.matching(k,test,*context,compare_release=False)
        flags=[v for v in subjects if v["condition"]==k]
        check(len(flags)==before[0]["conflicting"]and after[0]["conflicting"]==0
              and before[0]["events"]==after[0]["events"],"conflict count changed")
        for r in s.diffs(k,k+"-omit-disputed",before,after):
            delta.append(dict(**r,subjects=len(flags),photos=len({v["photo"]for v in flags}),
                              before=r["both"]+r["left_only"],after=r["both"]+r["right_only"]))
        a,b=(unique(v[2],"question")for v in (before,after))
        check(a.keys()==b.keys(),"question drift")
        for key,x in a.items():
            y=b[key]
            if x["case"]=="unchecked":
                continue
            check(x["case"]==y["case"]and x["photo"]==y["photo"],"different ground truth")
            changes.append(dict(condition=k,photo=x["photo"],question=key[0],query=single_line(x["query"]),case=x["case"],
                affected=int(any(v["photo"]==x["photo"]for v in flags)),order_changed=int(x["order"]!=y["order"]),
                returned_a=x["returned"],returned_b=y["returned"],top1_a=x["hit1"],top1_b=y["hit1"],
                top3_a=x["hit3"],top3_b=y["hit3"],any_a=x["hit_any"],any_b=y["hit_any"],
                top_a=x["top_entity"],top_b=y["top_entity"]))
    check(len(changes)==len(methods)*54 and len(delta)==len(methods)*6,"missing queries")
    return {"parent-diffs.tsv":tsv(delta),"parent-cases.tsv":(tsv(subjects) if subjects else
            b"condition\tphoto\tnode\tlabel\toptions\tremoved\tparents\n"),"parent-queries.tsv":tsv(changes)}


def explain(index,gold,units):
    ref=unique(gold["boxes"],"unit_id")
    stages={}
    images=s.photos()
    disputed={}
    for r in units:
        k,c=r["condition"],"still_"+r["photo"]
        if(k,c)not in stages:
            stages[k,c]=prepare(index,k,c)
            disputed[k,c]=competing(images[c],index[k,c])
        a,_,failed,pool,_,kept=stages[k,c]
        label=ref[r["unit"],]
        target=label["boxes"][a["frame_id"]]
        candidates=[n["id"]for n in pool if s.iou(n["bbox"],target)>=.5]
        retained=[n for n in candidates if (n,) in kept]
        excluded=[n for n in retained if n in disputed[k,c]]
        hit=r["named_event"].rsplit(".",1)[-1]
        check(r["name"]==label["name"] and (not r["named"] or hit in retained)
              and (not r["position"] or r["position_event"].rsplit(".",1)[-1] in retained),"match outside candidates")
        if failed:
            why="upstream_failed"
        elif not candidates:
            why="no_matching_box"
        elif a["outcome"]!="ok":
            why="generation_failed"
        elif not retained:
            why="not_retained"
        elif len(retained)==len(excluded):
            check(not r["position"]and not r["named"],"conflict scored")
            why="parent_conflict"
        elif not r["named"]:
            why="name_or_assignment"
        else:
            why="named"
        yield dict(condition=k,photo=r["photo"],unit=r["unit"],name=r["name"],reason=why,
                   status=a["outcome"],offered="|".join(candidates)or "-",kept="|".join(retained)or "-",
                   excluded="|".join(excluded)or "-",after="|".join(single_line(kept[n,]["label"])for n in retained)or "-",
                   position=r["position"],named=r["named"],position_event=r["position_event"],named_event=r["named_event"])


def reasons(data):
    for k in NEW:
        group=[r for r in data if r["condition"]==k]
        labels=Counter(x["reason"]for x in group)
        check(len(unique(group,"unit"))==626,"wrong box denominator")
        yield dict(condition=k,boxes=len(group),
                   **{p:labels[p]for p in ("upstream_failed","no_matching_box","generation_failed",
                                            "not_retained","parent_conflict","name_or_assignment","named")})


def stages(index):
    seen=versions()
    early={c for (k,c),r in index.items() if k in NEW and (r["task_id"],) in seen}
    check(len(early)==10,"wrong early image group")
    return {c[6:]:"previous" if c in early else "later" for k,c in index}


def portions(groups,index):
    by=stages(index)
    for k,v in groups.items():
        _,images,questions,units,_,_=v
        for block,n,pos,neg,boxes in [("previous",10,12,2,135),("later",28,30,10,491)]:
            selected=lambda r:by[r["photo"]]==block
            shots=list(filter(selected,images))
            asked=list(filter(selected,questions))
            truth=list(filter(selected,units))
            have=[q for q in asked if q["case"]=="positive"]
            missing=[q for q in asked if q["case"]=="absent"]
            check(len(shots)==n and len(asked)==10*n and len(truth)==boxes and len(have)==pos
                  and len(missing)==neg,"panel strata drift")
            yield dict(condition=k,phase=block,photos=n,ok=sum(r["status"]=="ok"for r in shots),
                       upstream=sum(r["status"]=="upstream_failed"for r in shots),
                       boxes=boxes,position=sum(x["position"]for x in truth),named=sum(x["named"]for x in truth),
                       positive=pos,hit1=sum(x["hit1"]for x in have),hit3=sum(x["hit3"]for x in have),
                       hit_any=sum(x["hit_any"]for x in have),absent=neg,absent_return=sum(x["returned"]for x in missing))


def probe_changes(groups):
    for left,right in (("R2-D","R3-Q"),("R2-D","R3-G"),("R3-Q","R3-G"),
                       ("R3-Q","R4-Q"),("R3-G","R4-G"),("R1-G","R4-G"),("R1-Q","R4-Q"),
                       ("R6-noD-Q","R6-withD-Q"),("R6-noD-G","R6-withD-G")):
        a,b=groups[left],groups[right]
        before,after=(unique(v[2],"question") for v in (a,b))
        check(before.keys()==after.keys()and len(before)==380,"different query lists")
        for q in before:
            x,y=before[q],after[q]
            check(all(x[k]==y[k] for k in ("photo","label","query","case")),"different ground truth")
            if x["case"]=="unchecked":
                continue
            positive=x["case"]=="positive"
            field="hit1" if positive else "returned"
            outcome=("both" if x[field] and y[field] else "lost" if x[field] else "gained" if y[field] else "neither")
            yield dict(left=left,right=right,photo=x["photo"],question=q[0],query=single_line(x["query"]),
                       case=x["case"],measure=field,change=outcome,status_a=x["status"],status_b=y["status"],
                       returned_a=x["returned"],returned_b=y["returned"],hit1_a=x["hit1"],hit1_b=y["hit1"],
                       any_a=x["hit_any"],any_b=y["hit_any"])


def by_photo(group):
    """Place each observation on one photo without assigning a score to unchecked questions."""
    report,shots,queries,units,_,_=group
    out={}
    for label,source,field in (("position",units,"position"),("named",units,"named"),
                    ("top1",queries,"hit1"),("top3",queries,"hit3"),("any_hit",queries,"hit_any"),
                    ("absent_return",queries,"returned")):
        eligible=626 if source is units else 12 if label=="absent_return" else 42
        part=defaultdict(list)
        for v in source:
            if source is queries and v["case"]!=("absent" if label=="absent_return"else "positive"):
                continue
            check(v[field]in (0,1),"non binary score")
            part[v["photo"]].append(v[field])
        check(sum(map(len,part.values()))==eligible and sum(map(sum,part.values()))==report[label],
              "photo counts differ from the total")
        out[label]={k:(sum(v),len(v))for k,v in sorted(part.items())}
    return out


def sensitivity(pair,counts):
    """Drop one whole photo at a time and record the range of the recomputed percentage point gap."""
    k=pair["metric"]
    a=counts[pair["left"]][k]
    b=counts[pair["right"]][k]
    check(a.keys()==b.keys()and all(a[i][1]==b[i][1]for i in a),"incompatible denominators")
    n,delta=pair["n"],pair["delta"]
    gaps={p:b[p][0]-a[p][0] for p in a}
    check(sum(gaps.values())==delta and sum(v[1]for v in a.values())==n,"unpaired images")
    ranges=[(100*(delta-v)/(n-a[p][1]),p)for p,v in gaps.items()if a[p][1]<n]
    check(len(ranges)==len(gaps)>1,"insufficient images")
    lo,lp=min(ranges)
    hi,hp=max(ranges)
    return dict(**pair,photos=len(gaps),decreased=sum(v<0 for v in gaps.values()),
                equal=sum(v==0 for v in gaps.values()),increased=sum(v>0 for v in gaps.values()),
                delta_pp=round(100*delta/n,6),
                equal_photo_pp=round(100*sum(gaps[p]/a[p][1]for p in gaps)/len(gaps),6),
                min_pp=round(lo,6),min_drop=lp,max_pp=round(hi,6),max_drop=hp)


def scorecard(groups):
    counts={k:by_photo(g)for k,g in groups.items()}
    contrasts=[]
    by=[]
    for method,scores in counts.items():
        for measure,samples in scores.items():
            for photo,(v,n) in samples.items():
                by.append(dict(condition=method,metric=measure,photo=photo,count=v,n=n))
    for first,second in combinations(groups,2):
        for pair in s.diffs(first,second,groups[first],groups[second]):
            contrasts.append(sensitivity(pair,counts))
    check(len(contrasts)==1260 and len(groups)==21,"missing pairs")
    return {"comparisons.tsv":tsv(contrasts),"photo-counts.tsv.gz":tsv(by)}


def compare(index,prior_data,gold):
    inputs=list(index.values())+[r for r in prior_data if r["condition"] not in TOTAL]
    actual=s.validate(inputs,(*DIRECT,*DINO,*NEW))
    context=s.photos(),gold["boxes"],s.questions(),gold["absent"]
    results={k:s.matching(k,actual,*context) for k in (*DINO,*DIRECT[2:],*NEW)}
    detail=[]
    for l in (*DINO,*DIRECT[2:]):
        for r in NEW:
            detail.extend(s.diffs(l,r,results[l],results[r]))
    examples=list(explain(index,gold,[r for k in NEW for r in results[k][3]]))
    check(len(examples)==5008 and len(detail)==13*8*6,"incorrect comparison count")
    captions=[s.matching(k,actual,*context)[0]for k in DIRECT[:2]]
    return {**scorecard(results),**parent_tables(index,results,context),"all-methods.tsv":tsv(captions+[g[0]for g in results.values()]),
            "against-baselines.tsv":tsv(detail),"losses.tsv.gz":tsv(examples),
            "reasons.tsv":tsv(list(reasons(examples))),"phases.tsv":tsv(list(portions(results,index))),
            "probe-changes.tsv":tsv(list(probe_changes(results)))}


def candidate_rows(detail):
    if detail:
        return tsv(detail)
    return b"condition\tphoto\tstatus\tphase\tnode\torigin\tkept\tbefore\tafter\trenamed\tbbox\n"


def tables(data=None):
    data=list(s.rows(DEST/PRED)) if data is None else data
    index=validated(inputs()+data)
    frames,detail=flow(index,s.photos())
    gold=s.read(s.GOLD)
    result=s.compute(data,NEW,gold,list(combinations(NEW,2)))
    result.update(compare(index,s.rows(s.DATA/"detectors"/PRED),gold))
    result.update({"stages.tsv":tsv(list(rollup(frames))),"flow.tsv":tsv(frames),
                   "candidates.tsv.gz":candidate_rows(detail),"paired-inputs.tsv":tsv(list(duplicated(index,s.photos())))})
    return result


def pilot():
    """Only audit the ten previously available images. Never score missing responses."""
    index=validated(list(s.rows(s.SNAPSHOTS/RUN/"predictions.jsonl")),initial=True)
    subset={c for k,c in index if k in NEW}
    check(len(subset)==10,"wrong pilot")
    stats,details=flow(index,subset)
    print(tsv(list(rollup(stats))).decode())
    print(len(details),"candidates",len(list(duplicated(index,subset))),"pairs checked")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--runs",action="store_true",help="validate the completed recognition snapshot against the export")
    p.add_argument("--initial",action="store_true",help="audit the earlier ten images only")
    opt=p.parse_args()
    if opt.initial:
        check(not opt.save and not opt.runs,"pilot is a read-only check")
        pilot()
    else:
        if opt.runs:
            write_or_verify(DEST,{PRED:export(FULL)},opt.save)
        write_or_verify(DEST,tables(),opt.save)
