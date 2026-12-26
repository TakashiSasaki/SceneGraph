"""Recompare 016 public stills on the same registered boxes and Japanese queries, without inference."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

import restore
from tum_lookup import check, sha, tsv, unique, write_or_verify

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EX = ROOT/"experiments/016"
DATA = HERE/"inventory/public-stills"
GOLD = DATA/"annotations.json"
PRIOR = EX/"measurements/public-v1-D.json"
LABELS = EX/"measurements/public-rank-v2.json"
ORG = "https://storage.googleapis.com/openimages/v5/"
PINS = {
    "classes.csv": ("class-descriptions-boxable.csv",12011,
        "2fa47fb1b87e71c90b9fbee2dc1184eb8c59601bb811ea4424b200653cedff8e"),
    "bbox.csv": ("validation-annotations-bbox.csv",25105048,
        "d8bbd59410af14835d7733165a7bb8a3f0213981b22dd5077b0b9f7878991ff2"),
    "validation-annotations-human-imagelabels.csv": ("validation-annotations-human-imagelabels.csv",24824095,
        "c2bc8b312ee7ed01ac4c58a62c2432c7f6b83b320874cbb0644e2f51aed3faad"),
}
CONDITIONS = {
    "public-v1": ("R2-D","R2-geo","R2-low","R2-cap12"),
    "public-single-v1": ("R2-single","R2-single-low","R2-single-fixed","R2-single-fixed-low"),
    "public-tile-v1": ("R2-tile","R2-full-tile","R2-full-tile-low"),
}
SOURCES = {"public-v1":"016-observations","public-single-v1":"public-single-v1","public-tile-v1":"public-tile-v1"}
SELECT = "K3"
sys.path.insert(0,str(EX))
import bridge
import measure
from evaluate import detection, iou
from history import index_frames


def read(p):
    return json.loads(p.read_bytes())


def rows(p):
    f=gzip.open if p.suffix==".gz" else open
    with f(p,"rb") as source:
        for row in source:
            check(row.endswith(b"\n"),"incomplete file "+p.name)
            yield json.loads(row)


def packed(obj,pretty=False):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2 if pretty else None,
                       separators=None if pretty else (",",":"))+"\n").encode()


def photos():
    groups=bridge.segments("public")
    check(len(groups)==38 and all(len(v)==1 for v in groups.values()),"expected 38 single photos")
    data={k:v[0] for k,v in groups.items()}
    src=unique(rows(EX/"inputs/public.jsonl"),"clip_id")
    check(len(src)==38 and all(s["photo_sha256"]==src[k,]["sha256"] and s["frame_id"]==src[k,]["frame_id"]
          and s["t_ms"]==0 and SELECT in s["selected"] for k,s in data.items()), "image correspondence")
    return data


def questions():
    path=EX/"queries/public.jsonl"
    check(sha(path.read_bytes())==read(PRIOR)["specification"]["questions_sha256"],"query inventory")
    result=defaultdict(list)
    for v in rows(path):
        target=measure.QUERY[v["text"].removesuffix("はどこ")]
        result[v["segment"]].append((v,target))
    check(set(result)==set(photos()) and all(len(v)==10 and len({t for _,t in v})==10 for v in result.values()),
          "question range")
    check(len(unique((q for items in result.values() for q,_ in items),"query_id"))==380,"question id")
    return result


def reference(download=False):
    root=ROOT/".local/data/openimages"
    check(root.resolve()==root,"redirected annotation directory")
    for name,(url,size,digest) in PINS.items():
        restore.fetch(ORG+url,root/name,size,digest,offline=not download)
    truth=list(measure.public_truth())
    with (root/"classes.csv").open(encoding="utf-8",newline="") as f:
        vocab=dict(csv.reader(f))
    ids={(key.removeprefix("still_"),name):q["query_id"] for key,items in questions().items() for q,name in items}
    neg={}
    pos=set()
    with (root/"validation-annotations-human-imagelabels.csv").open(encoding="utf-8",newline="") as f:
        for i,r in enumerate(csv.DictReader(f),2):
            key=r["ImageID"],vocab.get(r["LabelName"])
            if key not in ids:
                continue
            q=ids[key]
            if r["Confidence"]=="0":
                neg[q]={"image":key[0],"class":key[1],"annotation_row":i,"source":r["Source"]}
            elif r["Confidence"]=="1":
                pos.add(q)
    check(neg==read(LABELS)["negatives"] and len(neg)==12 and not set(neg)&pos, "absence labels")
    check(len(truth)==626 and len({next(iter(x["boxes"]))for x in truth})==30,"box count")
    return dict(attribution="Open Images annotations, Google LLC, CC BY 4.0. Selected validation boxes and image labels.",
                source="https://storage.googleapis.com/openimages/web/factsfigures_v6.html",
                license="https://creativecommons.org/licenses/by/4.0/",
                pins={k:dict(url=ORG+v[0],bytes=v[1],sha256=v[2])for k,v in PINS.items()},
                absent=neg,boxes=truth)


def freeze_r2():
    result=[]
    for run,conditions in CONDITIONS.items():
        p=EX/"runs"/run/"predictions.jsonl"
        before=sha(p.read_bytes())
        values=[r for r in rows(p) if r["condition"] in conditions]
        check(before==sha(p.read_bytes()),"changed source "+run)
        idx=unique(values,"condition","clip_id")
        check(len(idx)==38*len(conditions) and all(r["run_id"]==run and r["outcome"]=="ok" for r in values),
              "incomplete detector runs")
        for cond in conditions:
            for clip in sorted(photos()):
                r=idx[cond,clip]
                result.append(packed(r))
    return b"".join(result)


def validate(input_rows,expected):
    source=photos()
    seen=unique(input_rows,"condition","clip_id")
    check(set(seen)=={(k,c)for k in expected for c in source},"missing condition or photo")
    for (k,c),r in seen.items():
        f=source[c]
        check(f["photo_sha256"]==r["sha256"] and r["frame_id"]==f["frame_id"] and r["t_ms"]==0
              and r["id"]==c+"_00000000" and r["task_id"]==k+"/"+r["id"],"wrong input")
        check(r["outcome"] in ("ok","invalid","truncated","incomplete","upstream_failed"),"unknown state")
    return seen


def rank_bounds(top,overlaps):
    """Range of the first matching rank over permutations within exact score ties."""
    check(len(top)==len(overlaps),"rank and box count")
    keys=[(tuple(-d for d in v["score"]),v["entity_id"]) for v in top]
    check(keys==sorted(keys) and len({e for _,e in keys})==len(keys),"unstable lexical rank")
    count=sum(k==keys[0][0] for k,_ in keys)
    hit=next((i for i,u in enumerate(overlaps) if u>=.5),None)
    if hit is None:
        return dict(first="-",earliest="-",latest="-",first_tie=count,hits_in_tie=0)
    best=keys[hit][0]
    above=sum(k<best for k,e in keys)
    missed=sum(k==best and u<.5 for (k,e),u in zip(keys,overlaps,strict=True))
    return dict(first=hit+1,earliest=above+1,latest=above+missed+1,first_tie=count,
                hits_in_tie=sum(u>=.5 for u in overlaps[:count]))


def tie_stats(rows):
    s=Counter(positive=len(rows))
    for x in rows:
        if x["first"]!="-":
            check(1<=x["earliest"]<=x["first"]<=x["latest"]<=x["candidates"], "illegal bounds")
        s["tied"]+=x["first_tie"]>1
        s["ambiguous_match"]+=0<x["hits_in_tie"]<x["first_tie"]
        for limit in (1,3):
            for key in ("first","earliest","latest"):
                s[f"at{limit}_{key}"]+=x[key]!="-" and x[key]<=limit
    return dict(condition=rows[0]["condition"],**s)


def audit_order(candidates,overlaps,row,report):
    """Change only order within existing score ties. Annotation never enters ordering."""
    nodes={v["id"]:v for v in row["nodes"]}
    prefix="track."+row["frame_id"]+"."
    keys=[v["entity_id"].removeprefix(prefix) for v in candidates]
    check(all(e["entity_id"]==prefix+k and k in nodes and k.startswith("n") and k[1:].isdigit()
              and e["links"][0]["bbox"]==nodes[k]["bbox"] for k,e in zip(keys,candidates,strict=True)),
          "unlinked search box")
    primary=[tuple(-x for x in v["score"]) for v in candidates]
    def order(sort_key):
        return sorted(range(len(keys)),key=lambda i:(primary[i],sort_key(i),keys[i]))
    orders={"original":order(lambda i:keys[i]), "numeric":order(lambda i:int(keys[i][1:])),
            "confidence":order(lambda i:-nodes[keys[i]]["score"])}
    check(orders["original"]==list(range(len(keys))),"unmatched scoring order")
    info={k:report[k] for k in ("condition","photo","question","query","candidates","first_tie")}
    for k,indices in orders.items():
        check([primary[i] for i in indices]==primary,"rank outside tie")
        hit=next((n for n,i in enumerate(indices,1) if overlaps[i]>=.5),"-")
        check(hit=="-" and report["first"]=="-" or hit!="-" and report["earliest"]<=hit<=report["latest"],
              "tie rank outside allowed range")
        info[k]=hit
        info[k+"_order"]=",".join(keys[i] for i in indices) or "-"
    check(info["original"]==report["first"],"original order")
    return info


def alt_stats(values):
    info={"condition":values[0]["condition"],"positive":len(values)}
    for n in (1,3):
        def passes(row,k):
            return row[k]!="-" and row[k]<=n
        for name in ("original","numeric","confidence"):
            info[name+str(n)]=sum(passes(r,name)for r in values)
            if name!="original":
                for change,want in (("gain",True),("loss",False)):
                    info[name+str(n)+"_"+change]=sum(passes(r,name)==want and passes(r,"original")!=want
                                                    for r in values)
    return info


def changes(groups,inputs):
    base="R2-D"
    changes=[]
    for method,items in groups.items():
        if method==base or not items[5]:
            continue
        def nodes(method,r):
            data=inputs[method,"still_"+r["photo"]]
            lookup={v["id"]:v for v in data["nodes"]}
            return [lookup[k] for k in r["original_order"].split(",") if k!="-"]
        for a,b in zip(groups[base][5],items[5],strict=True):
            check(a["question"]==b["question"],"unmatched image/question")
            old=nodes(base,a)
            current=nodes(method,b)
            matches=[i for i,v in enumerate(current,1) if old and (v["label"],v["bbox"])==
                     (old[0]["label"],old[0]["bbox"])]
            changes.append(dict(left=base,right=method,photo=a["photo"],question=a["question"],query=a["query"],
                           left_hit=a["original"],right_hit=b["original"],top1_delta=int(b["original"]==1)-
                           int(a["original"]==1),left_candidates=len(old),right_candidates=len(current),
                           left_id=old[0]["id"] if old else "-",left_top_in_right=matches[0] if matches else "-",
                           matching_id=current[matches[0]-1]["id"] if matches else "-",
                           right_first_tie=b["first_tie"],right_numeric_hit=b["numeric"],
                           right_confidence_hit=b["confidence"]))
    return changes


def matching(condition, data, images, truth, qs, absent, *, compare_release=True):
    caption=condition.startswith("R0-")
    frame_stats=[]
    by_question=[]
    bounds=[]
    variants=[]
    all_events=[]
    wanted=defaultdict(list)
    for unit in truth:
        fid,box=next(iter(unit["boxes"].items()))
        wanted[fid,unit["name"]].append(box)
    for c,f in sorted(images.items()):
        r=data[condition,c]
        events,_,problems=bridge.convert([f],{f["frame_id"]:r},"features")
        idx=index_frames([f],events,SELECT)
        all_events.extend(events)
        check(bridge.usable(r) or not events,"failed prediction used in search")
        head=dict(condition=condition,photo=c.removeprefix("still_"),status=r["outcome"])
        frame_stats.append(dict(**head,events=len(events),nodes=len(r["nodes"]),edges=len(r["edges"]),
                           conflicting=problems.get("multiple_parents",0),
                           label_count=len({n["label"] for n in r["nodes"] if n.get("label")}),
                           index=idx["index_id"]))
        for question,label in qs[c]:
            qid=question["query_id"]
            boxes=wanted[f["frame_id"],label]
            check(not (boxes and qid in absent),"positive and absence conflict")
            case="positive" if boxes else "absent" if qid in absent else "unchecked"
            level=0 if caption else 4
            answer=bridge.answer(idx,question,level)
            top=answer["ranked"]
            overlaps=[]
            if not caption and boxes:
                for v in top:
                    links=v["links"]
                    check(not links or links[0]["frame_id"]==f["frame_id"],"cross-image retrieval")
                    box=links[0].get("bbox") if links else None
                    overlaps.append(max(iou(box,b) for b in boxes) if box else 0)
                info=rank_bounds(top,overlaps)
                check((info["first_tie"]>1)==(answer["state"]=="ambiguous"),"tie state")
                bounds.append(dict(**head,question=qid,label=label,query=question["text"],
                                   candidates=len(top),**info))
                if condition.startswith("R2-"):
                    variants.append(audit_order(top,overlaps,r,bounds[-1]))
            def hit(k):
                return int(max(overlaps[:k],default=0)>=.5) if boxes and not caption else "-"
            by_question.append(dict(**head,question=qid,label=label,query=question["text"],case=case,
                level="I"+str(level),state=answer["state"],returned=int(bool(top)),count=len(top),
                has_parent=int(bool(top and top[0].get("path"))) if not caption else "-",
                hit1=hit(1),hit3=hit(3),hit_any=hit(None),
                top_entity=top[0]["entity_id"] if top else "-",
                best_in_first3=f"{max(overlaps[:3],default=0):.6f}" if overlaps else "-",
                order=json.dumps([r["entity_id"] for r in top],ensure_ascii=False,separators=(",",":")),
                ious=json.dumps(overlaps,separators=(",",":")) if boxes and not caption else "-"))
    check(Counter(q["case"]for q in by_question)=={"positive":42,"absent":12,"unchecked":326},"query strata")
    units=[]
    if not caption:
        d=detection(images.values(),[measure.lookup_event(e) for e in all_events],truth,SELECT)
        for match,gold in zip(d["units"],truth,strict=True):
            check(match["unit_id"]==gold["unit_id"] and match["annotated"] and match["sampled"] and
                  len(match["hits"])<=1 and len(match["location_hits"])<=1, "unit matching")
            frame=next(iter(gold["boxes"]))
            units.append(dict(condition=condition,unit=gold["unit_id"],name=gold["name"],
                    photo=frame.split(":")[0].removeprefix("still_"),
                    position=int(bool(match["location_hits"])),named=int(bool(match["hits"])),
                    position_event=next(iter(match["location_hits"]),"-"),named_event=next(iter(match["hits"]),"-")))
        for k in ("position_event","named_event"):
            ids=[u[k]for u in units if u[k]!="-"]
            check(len(ids)==len(set(ids)),"non-unique assigned event")
    by_photo=defaultdict(Counter)
    for item in units:
        by_photo[item["photo"]].update(boxes=1,position=item["position"],named=item["named"])
    for item in frame_stats:
        hits=by_photo[item["photo"]]
        item.update({k:hits[k] if not caption else "-"for k in ("boxes","position","named")})
    pos=[r for r in by_question if r["case"]=="positive"]
    neg=[r for r in by_question if r["case"]=="absent"]
    score=lambda a,k: sum(r[k] for r in a) if not caption else "-"
    summary=dict(condition=condition,photos=len(frame_stats),ok=sum(r["status"]=="ok"for r in frame_stats),
          events=len(all_events),edges=score(frame_stats,"edges"),conflicting=score(frame_stats,"conflicting"),
          boxes=len(units) if not caption else "-",position=score(units,"position"),named=score(units,"named"),
          level=by_question[0]["level"],asked=len(by_question),returned=sum(r["returned"]for r in by_question),
          parent=score(by_question,"has_parent"),positive=len(pos),pos_return=sum(r["returned"] for r in pos),
          top1=score(pos,"hit1"),top3=score(pos,"hit3"),any_hit=score(pos,"hit_any"),
          absent=len(neg),absent_return=sum(r["returned"] for r in neg),
          unchecked_return=sum(r["returned"] for r in by_question if r["case"]=="unchecked"))
    if compare_release and condition in CONDITIONS["public-v1"]:
        original=read(PRIOR)["summary"][condition]
        i4=original["search"]["I4"]
        probe=original["positive_probes"]
        check([summary[k]for k in ("events","boxes","position","named","returned","parent","top1","top3")]==
          [original["events"],626,original["boxes"]["position"],original["boxes"]["named"],
           i4["candidate_returned"],i4["candidate_with_parent"],probe["hit1"],probe["hit3"]],
          "prior detector results differ "+condition)
        neg0=read(LABELS)["summary"].get(condition+"/I4/lexical")
        if neg0:
            check(set(neg0["negative_ids"])=={r["question"]for r in neg if r["returned"]},
                  "different negative ids")
    return summary,frame_stats,by_question,units,bounds,variants


def comparison(left,right,base,alt,ids,fields):
    a=unique(base,*ids)
    b=unique(alt,*ids)
    check(set(a)==set(b),"unpaired samples")
    for label,k in fields:
        c=Counter()
        for ident,x in a.items():
            y=b[ident]
            check(x["photo"]==y["photo"],"different photo")
            if x[k]=="-" or y[k]=="-":
                check(y[k]==x[k],"missing score")
                continue
            check(x[k]in(0,1) and y[k]in(0,1),"non binary")
            c[x[k],y[k]]+=1
        if c:
            yield dict(left=left,right=right,metric=label,n=sum(c.values()),both=c[1,1],
                       left_only=c[1,0],right_only=c[0,1],neither=c[0,0],
                       delta=c[0,1]-c[1,0])


def diffs(left,right,a,b):
    boxes=[("position","position"),("named","named")]
    yield from comparison(left,right,a[3],b[3],["unit"],boxes)
    for part in ("positive","absent"):
        qa,qb=([r for r in v[2] if r["case"]==part]for v in (a,b))
        metrics=[("top1","hit1"),("top3","hit3"),("any_hit","hit_any")] if part=="positive" else [("absent_return","returned")]
        yield from comparison(left,right,qa,qb,["question"],metrics)


def compute(input_rows,expected,gold,pairs,*,compare_release=True):
    data=validate(input_rows,expected)
    images=photos()
    qs=questions()
    truth=gold["boxes"]
    check(len(unique(truth,"unit_id"))==626 and gold["absent"]==read(LABELS)["negatives"],"source counts")
    groups={k:matching(k,data,images,truth,qs,gold["absent"],compare_release=compare_release) for k in expected}
    summaries=[r[0] for r in groups.values()]
    detail=[row for left,right in pairs for row in diffs(left,right,groups[left],groups[right])]
    files={"methods.tsv":tsv(summaries),"pairs.tsv":tsv(detail)}
    for n,name in enumerate(("photos.tsv","queries.tsv.gz","boxes.tsv.gz"),1):
        files[name]=tsv([x for group in groups.values()for x in group[n]])
    ranks=[v[4] for v in groups.values() if v[4]]
    if ranks:
        files["ties.tsv"]=tsv([tie_stats(v)for v in ranks])
        files["ranks.tsv"]=tsv([x for group in ranks for x in group])
    variants=[v[5] for v in groups.values() if v[5]]
    if variants:
        files["order.tsv"]=tsv([alt_stats(v)for v in variants])
        files["orders.tsv.gz"]=tsv([x for group in variants for x in group])
        differences=changes(groups,data)
        if differences:
            files["changes.tsv"]=tsv(differences)
    return files


def dino_pairs():
    names=[m for v in CONDITIONS.values()for m in v]
    return [(a,b)for i,a in enumerate(names)for b in names[i+1:]]


DIRECT=("R0-Q","R0-G","R1-Q","R1-G")
SNAPSHOTS=ROOT/".local/recognition-016/runs"


def freeze_base(folder):
    p=folder/"predictions.jsonl"
    before=sha(p.read_bytes())
    values=list(rows(p))
    check(before==sha(p.read_bytes()),"changed source")
    by=unique(values,"condition","clip_id")
    index=sorted(photos())
    check(Counter(r["condition"]for r in values)==Counter({
          **{k:38 for k in (*DIRECT,*CONDITIONS["public-v1"])},
          **{k+"-"+m:10 for k in ("R3","R4","R6-noD","R6-withD")for m in "QG"}})
          and all(r["run_id"]=="public-v1" for r in values),"wrong public snapshot")
    for r in rows(DATA/"detectors/predictions.jsonl.gz"):
        if r["run_id"]=="public-v1":
            check(by[r["condition"],r["clip_id"]]==r,"detector snapshot disagreement")
    return b"".join(packed(by[k,c]) for k in DIRECT for c in index)


def direct(gold,opt):
    dest=DATA/"direct"
    if opt.runs:
        folder=(EX/"runs" if opt.original else SNAPSHOTS)/"public-v1"
        write_or_verify(dest,{"predictions.jsonl.gz":freeze_base(folder)},opt.save)
    observed=list(rows(dest/"predictions.jsonl.gz"))
    records=validate(observed,DIRECT)
    a,b=DIRECT[-2:]
    data=compute(observed,DIRECT,gold,[(a,b)])
    frames=photos()
    qs=questions()
    def collect(k,rows):
        return matching(k,rows,frames,gold["boxes"],qs,gold["absent"])
    groups={k:collect(k,records) for k in (a,b)}
    dino=[k for ks in CONDITIONS.values() for k in ks]
    saved=validate(rows(DATA/"detectors/predictions.jsonl.gz"),dino)
    aligned=[]
    for method in dino:
        detector=collect(method,saved)
        for k in (a,b):
            aligned.extend(diffs(method,k,detector,groups[k]))
    data["against-dino.tsv"]=tsv(aligned)
    write_or_verify(dest,data,opt.save)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--sources",choices=("git","local","download"),default="git")
    p.add_argument("--runs",action="store_true")
    p.add_argument("--direct",action="store_true",help="also check the completed R0/R1 public stage")
    p.add_argument("--original",action="store_true",help="use the initial local run for --direct --runs")
    opt=p.parse_args()
    check(not opt.original or opt.direct and opt.runs,"--original requires --direct --runs")
    if opt.sources!="git":
        write_or_verify(DATA,{"annotations.json":packed(reference(opt.sources=="download"),True)},opt.save)
    dest=DATA/"detectors"
    if opt.runs:
        write_or_verify(dest,{"predictions.jsonl.gz":freeze_r2()},opt.save)
    obs=list(rows(dest/"predictions.jsonl.gz"))
    expected=[v for vs in CONDITIONS.values()for v in vs]
    files=compute(obs,expected,read(GOLD),dino_pairs())
    write_or_verify(dest,files,opt.save)
    if opt.direct:
        direct(read(GOLD),opt)


if __name__=="__main__":
    main()
