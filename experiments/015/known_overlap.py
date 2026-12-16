"""Sensitivity of dev40 public-positive counts to nearly identical annotations of the same relation."""
import argparse
from collections import Counter
from pathlib import Path

import known_relations as kr
from known_relations import check, digest, packed, read, sha, table, ec, OUT
from detector import iou

CUTS=(80,90,95,100)


def collapse(items,cut):
    keep,mapping=[],{}
    for t in sorted(items,key=lambda r:(not r["primary"],r["line"])):
        matches=[k for k in keep if k["id"]==t["id"] and k["predicate"]==t["predicate"] and
                 all(k[s]["label"]==t[s]["label"] and iou(t[s]["bbox"],k[s]["bbox"])>=cut/100
                     for s in ("subject","object"))]
        if not matches:
            keep.append(t)
        mapping[t["line"]]=(matches[0] if matches else t)["line"]
    return keep,mapping


def candidates(refs,ns,es):
    result={}
    for r in refs:
        det=ec.detect(r,ns)
        pos,rev,_,_=ec.match(r,det,es)
        result[r["line"]]=dict(covered=int(det["both"]),p={kr.edge_key(e) for e in pos},
                               r={kr.edge_key(e) for e in rev})
    return result


def stats(items,possible):
    pos={t["line"]:possible[t["line"]]["p"] for t in items}
    rev={t["line"]:possible[t["line"]]["r"] for t in items}
    match=kr.assign(pos)
    clean=kr.assign({l:s for l,s in pos.items() if not rev[l]})
    result=dict(annotated=len(items),covered=sum(possible[k]["covered"] for k in pos),matched=len(match),
                unidirectional=len(clean),opposite=len(kr.assign(rev)),
                competing=sum(bool(v) for v in pos.values())-len(match),
                complete_images=int(len(match)==len(items)),strict_complete_images=int(len(clean)==len(items)))
    for p in ec.CONFIG["predicates"]:
        result[p]=sum(r["line"] in match and r["predicate"]==p for r in items)
    return result,match,clean


def calculate():
    core,extra=read(kr.BASE),read(kr.EXTRA)
    refs,_=kr.facts()
    saved=read(OUT/"inputs.json")
    check(all(sha(kr.src.ROOT/path)==v for path,v in saved.items()),"evidence changed")
    ref_index={}
    scope=[]
    for i,items in sorted(refs.items()):
        for cut in CUTS:
            reduced,links=collapse(items,cut)
            check(sum(t["primary"] for t in reduced)==1,"selected reference dropped")
            ref_index[i,cut]=reduced
            for n,k in links.items():
                scope.append(dict(image=i,iou_percent=cut,line=n,retained=k))
    graphs=kr.Graphs(core,extra)
    cases,totals=[],[]
    for code,rows in sorted({**core["selected"]["rows"],**extra["selected"]["rows"]}.items()):
        if code.startswith(("X02-","V00-")):
            continue
        summary={cut:Counter() for cut in CUTS}
        for x in rows:
            i=x["id"]
            _,ns,es=graphs.get(code,i,x.get("pool"))
            data=candidates(refs[i],ns,es)
            for cut in CUTS:
                values,matched,clean=stats(ref_index[i,cut],data)
                summary[cut].update(values)
                if cut==90:
                    cases.append(dict(condition=code,image=i,annotated=values["annotated"],matched=packed(matched).decode(),
                                      unidirectional=packed(clean).decode()))
        for cut,counter in summary.items():
            totals.append(dict(condition=code,images=len(rows),iou_percent=cut,**counter))
    check(len(totals)==1080 and len(cases)==10288,"missing comparisons")
    return {"overlap.tsv":table(totals),"overlap_cases.tsv":table(cases),"grouping.tsv":table(scope),
            "grouping.json":packed(dict(code=sha(Path(__file__)),inputs=sha(OUT/"inputs.json"),
                                   outputs=[digest(table(t)) for t in (totals,cases,scope)]))+b"\n"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    opt=p.parse_args()
    for k,data in calculate().items():
        f=OUT/k
        if opt.save and not f.exists():
            with f.open("xb") as s:
                s.write(data)
        check(f.read_bytes()==data,k)
    print(sha(OUT/"grouping.json"))
