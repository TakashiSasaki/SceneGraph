"""Attribute misses to visibility, size, class, identification and missing relations on checked still graphs."""
import argparse
from collections import Counter,defaultdict
import csv
import gzip
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import compare as c
import metric as m
from panel import require,sha,digest,packed,save_or_check,stream_rows
from base_runs import D_ONLY,VLM

THRESHOLDS=(.3,.5,.7)
MODES=("detector","all","transfer")


def area(box):
    x,y,r,b=box
    return (r-x)*(b-y)


def covered_by(box,container):
    x,y,r,b=box
    a,d,s,t=container
    return max(0,min(r,s)-max(x,a))*max(0,min(b,t)-max(y,d))/area(box)


def merge_and_duplicates(nodes,truth,matches):
    merged={}
    duplicates={}
    used=set(matches.values())
    for n in nodes:
        name=m.category(n)
        if not name:
            continue
        same=[r for r in truth if r["category"]==name]
        inside=[r for r in same if covered_by(r["bbox"],n["bbox"])>=.8]
        if len(inside)>1 and sum(area(r["bbox"]) for r in inside)>=.5*area(n["bbox"]):
            merged[n["id"]]=sorted(r["id"] for r in inside)
        if n["id"] not in used:
            duplicates_for=[r["id"] for r in same if r["id"] in matches and
                            m.iou(n["bbox"],r["bbox"])>=.5]
            if duplicates_for:
                duplicates[n["id"]]=sorted(duplicates_for)
    return merged,duplicates


def load_pixels():
    proof=json.loads((HERE/"camera.json").read_bytes())
    path=HERE/"pixels.tsv"
    require(proof["table"]==sha(path) and proof["reference"]==sha(HERE.parent/"evaluation/lock.json")
            and proof["code"]==sha(HERE/"camera.py"),"visibility source drift")
    with path.open(encoding="utf8",newline="") as f:
        table=list(csv.DictReader(f,delimiter="\t"))
    lookup={(r["image"],r["id"]):r for r in table if int(r["visible_px"])}
    require(len(table)==218 and len(lookup)==191,"wrong visibility matrix")
    return lookup


def attributes(key,x,px):
    if px is None:
        require(x["box_basis"]!="mask","missing segmentation")
        portion=area(x["bbox"])
        vis=printing="-"
    else:
        require(px["image"]==key and px["id"]==x["id"] and px["category"]==x["category"] and
                int(px["visible_px"])==x["pixels"] and (x["code"] or "-")==px["code"],"visibility mismatch")
        portion=int(px["solo_px"])/int(px["frame_px"])
        visible=int(px["visible_px"])/int(px["solo_px"])
        vis="low" if visible<.5 else "partial" if visible<.9 else "clear"
        chars=int(px["visible_text_px"])
        printing=("-" if not x["code"] else "none" if not chars else "tiny" if chars<16 else "larger")
    size="small" if portion<.01 else "middle" if portion<.05 else "large"
    return size,vis,printing


def miss_status(x,nodes,match):
    if not x["category"]:
        return "unnamed"
    if match:
        return "typed"
    overlap=[n for n in nodes if m.iou(n["bbox"],x["bbox"])>=.5]
    if not overlap:
        return "no_box"
    if not any(m.category(n)==x["category"] for n in overlap):
        return "name"
    return "shared"


def pinpoint(result,q,ans,causes,edges,complete):
    if result["status"]!="ok":
        return "failed_graph"
    if ans["full"]:
        return "full"
    if ans["expected"][0] is None:
        return "target_"+causes[q["target"]]
    if not ans["found"]:
        return "ranking"
    parents=m.parents_of(edges,{"left_of"} if q["predicates"][0]=="left_of" else m.PARENTS)
    for j,p in enumerate(q["predicates"]):
        a,b=ans["expected"][j:j+2]
        if b is None:
            return "parent_"+causes[q["path"][j+1]]
        available=parents.get(a,set())
        if len(available)>1:
            return "competing"
        if (p,b) in available:
            continue
        if (b,p,a) in edges:
            return "reverse"
        if any(t==b for _,t in available):
            return "predicate"
        if available:
            return "different_parent" if complete else "outside_segment"
        return "missing_link"
    return "extra_or_invalid_path"


def load(mode):
    source=HERE.parent/"reports"/mode
    receipt=json.loads((source/"receipt.json").read_bytes())
    require(receipt["reference"]==sha(HERE.parent/"evaluation/lock.json") and
            receipt["comparison"]==sha(Path(c.__file__)) and receipt["metric"]==sha(Path(m.__file__))
            and all(sha(source/k)==v for k,v in receipt["sha256"].items()),"unverified previous scores")
    if mode=="transfer":
        graphs=c.unpack(source/"graphs.jsonl.gz")
        expected={(r["id"],r["arm"]) for r in stream_rows(HERE.parent/"transfer/units.jsonl")}
    else:
        graphs,_=c.load_base(mode)
        expected={(r["id"],r["condition"]) for r in stream_rows(HERE.parent/"baseline/units.jsonl")
                  if r["condition"] in (D_ONLY if mode=="detector" else D_ONLY+VLM)}
    official=c.unpack(source/"details.jsonl.gz")
    old={(r["id"],r["condition"]):r for r in official}
    require(len(graphs)==len(old)==len(official)==len(expected)==receipt["count"] and
            {(r["id"],r["condition"]) for r in graphs}==old.keys()==expected and
            digest(graphs)==receipt["source"],"panel drift")
    return graphs,old,source

def describe(g,truth,questions,r,pix):
    medium,scene,code=(r[k] for k in ("medium","scene","condition"))
    nodes=g["nodes"]
    entries={n["id"]:n for n in nodes}
    refs=list(truth["nodes"].values())
    freq=Counter(x["category"] for x in refs)
    evidence={x["id"]:x for x in r["objects"]}
    matches={k:x["typed"] for k,x in evidence.items() if x["typed"]}
    merged,dup=merge_and_duplicates(nodes,refs,matches)
    cause={}
    items=[]
    hints={q["target"]:q["hint"] for q in questions if q["kind"]=="where" and q["hint"] in m.COLORS}
    for x in refs:
        i=x["id"]
        px=pix.get((r["id"],i))
        size,vis,printing=attributes(r["id"],x,px)
        e=evidence[i]
        chosen=entries.get(e["typed"])
        miss=miss_status(x,nodes,chosen)
        cause[i]=miss
        clue=hints.get(i)
        color_match=bool(clue and chosen and m.COLORS[clue].intersection(re.findall(r"\w+",m.norm(chosen.get("color")))))
        located=entries.get(e["matched"])
        counts=Counter(objects=1,named=int(bool(x["category"])),box=int(bool(located)),typed=int(bool(chosen)),
                       codes=int(bool(x["code"])),read=int(e.get("code",False)),
                       hints=int(bool(clue)),color=int(color_match),links=int("hit" in e),hit=int(e.get("hit",False)),
                       attrs_needed=int(bool(clue or x["code"])),
                       attrs_hit=int(bool(clue or x["code"]) and (not clue or color_match)
                                     and (not x["code"] or bool(e.get("code"))) and bool(chosen)))
        if miss!="typed":
            counts[miss]+=1
        groups=[("panel","all"),("scene",scene),("type",x["category"] or "unnamed"),
                ("size",size),("same_class","several" if freq[x["category"]]>1 else "one")]
        if px:
            groups.extend([("visibility",vis),("size_visibility",size+"_"+vis),
                           ("role",x["role"]),("role_visibility",x["role"]+"_"+vis)])
            if printing!="-":
                groups.append(("text_pixels",printing))
        items.append(dict(id=i,predicted=e["typed"],cause=miss,basis=x["box_basis"],
                      size=size,visibility=vis,printing=printing,color_hint=clue,color_hit=color_match,
                      category=x["category"],match=e["matched"],
                      observed=located["label"] if located else None,counts=counts,groups=groups))
    links={(e["subject_id"],e["predicate"],e["object_id"]) for e in g["edges"]}
    answers={v["id"]:v for v in r["answers"]}
    paths=[]
    for q in questions:
        if q["kind"]!="where":
            continue
        a=answers[q["id"]]
        status=pinpoint(r,q,a,cause,links,truth["complete"])
        paths.append(dict(question=q["id"],outcome=status,**a))
    counts=Counter(images=1,valid=int(r["status"]=="ok"),predictions=len(nodes),merged=len(merged),duplicates=len(dup))
    quantities={}
    if truth["complete"]:
        counts["absolute_count_error"]=abs(len(nodes)-len(refs))
        observed=Counter(m.category(n) or "unmapped" for n in nodes)
        quantities={k:[freq[k],observed[k]] for k in sorted(observed.keys()|freq.keys())}
        counts["class_absolute_error"]=sum(abs(a-b) for a,b in quantities.values())
    return dict(image=r["id"],medium=medium,scene=scene,condition=code,status=r["status"],source=r["source"],
                objects=items,where=paths,possible_merges=merged,duplicates=dup,counts=counts,quantities=quantities)


def aggregates(records):
    strata=defaultdict(Counter)
    totals=defaultdict(Counter)
    for r in records:
        for scope in ("all","ok"):
            if r["status"]!="ok" and scope=="ok":
                continue
            key=(r["medium"],r["condition"],scope)
            for x in r["objects"]:
                for split,group in x["groups"]:
                    strata[(*key,x["basis"],split,group)].update(x["counts"])
            for scene in ("*",r["scene"]):
                t=totals[(*key,scene)]
                t.update(r["counts"])
                t.update("where_"+a["outcome"] for a in r["where"])
    obj=[dict(medium=m,condition=c,scope=s,basis=b,split=k,group=g,**counts)
         for (m,c,s,b,k,g),counts in sorted(strata.items())]
    rec=[]
    for (m,cond,scope,scene),counter in sorted(totals.items()):
        out=dict(medium=m,condition=cond,scope=scope,scene=scene,**counter)
        if m!="synthetic":
            out.update(absolute_count_error="partial",class_absolute_error="partial")
        rec.append(out)
    return obj,rec


def evaluate(mode):
    inputs,old,source=load(mode)
    pixels=load_pixels()
    by,qs=c.refs()
    parts=defaultdict(list)
    for q in qs:
        parts[q["image"]].append(q)
    results=[]
    per_image=[]
    details=[]
    for limit in THRESHOLDS:
        totals=[]
        for g in inputs:
            i=g["id"]
            ref=by[i]
            r=m.score(g,ref,parts[i],limit)
            totals.append(r)
            per_image.append(dict(image=i,condition=g["condition"],threshold=limit,status=r["status"],
                                  source=r["source"],counts=r["counts"],answers=r["answers"]))
            if limit==.5:
                require(packed(old[i,g["condition"]])==packed(r),"different original score")
                d=describe(g,ref,parts[i],r,pixels)
                check=Counter()
                for one in d["objects"]:
                    check.update(one["counts"])
                require((check["typed"],check["codes"],check["read"],check["hit"])==
                        tuple(r["counts"][k] for k in ("typed","codes","code_hit","hits")),"counts drift")
                details.append(d)
        costs={(r["id"],r["condition"]):{} for r in totals}
        for sub in c.summary(totals,costs):
            for k in ("seconds","calls_including_cpu"):
                sub.pop(k)
            results.append(dict(iou=limit,**sub))
    strata,counts=aggregates(details)
    confusion=Counter((r["medium"],r["condition"],x["basis"],x["category"],x["observed"],x["cause"])
        for r in details if r["status"]=="ok" for x in r["objects"] if x["category"] and x["observed"]
        and x["cause"] in ("name","shared"))
    names=[dict(medium=m,condition=cond,basis=b,reference=ref,label=raw,reason=why,objects=n)
           for (m,cond,b,ref,raw,why),n in sorted(confusion.items())]
    files={"iou.tsv":c.as_tsv(results),"objects.tsv":c.as_tsv(strata),"where.tsv":c.as_tsv(counts)}
    if names:
        files["names.tsv"]=c.as_tsv(names)
    for stem,xs in (("detail",details),("evaluation",per_image)):
        files[stem+".jsonl.gz"]=gzip.compress(b"".join(packed(x)+b"\n" for x in xs),mtime=0)
    info=dict(mode=mode,graphs=len(inputs),summaries=len(results),traces=len(per_image),
              queries=len(qs),imaged_objects=sum(len(r["objects"]) for r in details),
              inputs=sha(source/"receipt.json"),camera=sha(HERE/"camera.json"),
              code=sha(Path(__file__)),files={k:digest(v) for k,v in files.items()})
    files["receipt.json"]=packed(info)+b"\n"
    print(mode,len(inputs),len(per_image),info["imaged_objects"],digest(files["receipt.json"]))
    return files


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=MODES)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    for name,data in evaluate(args.mode).items():
        save_or_check(HERE/"reports"/args.mode/name,data,args.save)
