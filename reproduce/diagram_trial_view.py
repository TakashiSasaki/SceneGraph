"""Browse the sealed 288-frame trials with their original PNGs and separate query cutoffs."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import diagram_series_view as images
import diagram_trials as d
from tum_lookup import check,unique,write_or_verify

TEMPLATE=Path(__file__).with_name("diagram-trials.html")
VIEW=d.DEST/"view.html"
PHASES={c:k for k in d.ORDERS for c in d.METHODS[k]}


def merged(phase):
    fixed=d.fixed_reference()
    frames,sources,objects,truth,questions,answers,detectors=fixed
    data=dict(detectors)
    tasks,raw=[],[]
    for stage in d.ORDERS[:d.ORDERS.index(phase)+1] if phase else []:
        extra,part,used=d.check_inputs(d.DEST/stage,stage,data,list(sources.values()))
        data.update(extra)
        tasks.extend(part)
        raw.extend(used)
    diag,responses,matches=d.measure(frames,truth,questions,answers,data)
    exams=list(d.search_rows(data,responses,questions))
    timing=list(d.status_rows(data,tasks,raw))
    coverage=list(d.interval_records(frames,objects,data,matches))
    if phase:
        totals=list(d.summarize(data,coverage,timing))
        panels={"graphs.tsv":d.tsv([r for r in totals if not r["condition"].startswith("R0-")]),
                "captions.tsv":d.tsv([r for r in totals if r["condition"].startswith("R0-")]),
                "search.tsv":d.tsv(list(d.search_summary(exams,diag)))}
        write_or_verify(d.DEST/phase,panels,False)
    return frames,sources,objects,truth,data,timing,exams,matches


def localized(v,fid):
    if not v:
        return None
    check(v.startswith(fid+"."),"event links to a different frame")
    return v[len(fid)+1:]


def frame_result(fid,row,clock,linked):
    """Index by reference object, not by detector output order."""
    check(clock["status"]==row["outcome"] and clock["image"]==row["sha256"],"inconsistent prediction")
    nodes={n["id"]:[n["label"],n["kind"],images.rounded(n["bbox"])]for n in row["nodes"]}
    edges=[[v["subject_id"],v["predicate"],v["object_id"]]for v in row["edges"]]
    check(len(nodes)==len(row["nodes"])and all(a in nodes and b in nodes for a,_,b in edges),
          "wrong graph endpoints")
    result={}
    for v in linked:
        key=v["reference"]
        tag=localized(v.get("event_id"),fid)
        check(key not in result and (not tag or tag in nodes),"missing result node")
        if tag:
            result[key]=[tag,round(v["iou"],4),int(v["named"]),int(bool(v.get("edge"))),
                         int(bool(v.get("both"))),v.get("mapped_parent")]
    check(not row["text"] or row["condition"].startswith("R0-"),"text attached to graph")
    check(clock["valid"]or not (result or nodes or row["text"]),"failed output has data")
    return dict(m=result,n=nodes,e=edges,text=row["text"],state=clock["status"],kind=clock["kind"],
                sec=round(clock["seconds"],3),attempt=clock["attempt"],path=row["source_ref"])


def bundle(phase):
    frames,sources,objects,truth,data,timing,exams,matches=merged(phase)
    methods=list(data)
    saved=images.embedded()
    check(set(saved)==set(truth)and len(saved)==288,"different source frames")
    clock=unique(timing,"condition","frame")
    outcomes=defaultdict(list)
    for item in matches:
        outcomes[item["condition"],item["frame_id"]].append(item)
    groups=[]
    for scene,title in d.base.SCENES.items():
        shots=[]
        items={}
        for v in objects:
            clip,key=v["unit_id"].split(".")
            if not clip.startswith(scene+"_"):
                continue
            ref=scene+"."+key
            check(items.setdefault(ref,v["name"])==v["name"],"different object names")
        items=dict(sorted(items.items(),key=lambda p:int(p[0].split("piece")[1])if ".piece"in p[0]else 9999))
        for frame in sorted((f for f in frames if f["scene_id"]==scene),key=lambda f:f["t_ms"]):
            fid=frame["frame_id"]
            labels={k:[v["features"]["name"],v["kind"],images.rounded(v["bbox"]),v.get("parent_id"),
                       v.get("relation")] for k,v in truth[fid].items()}
            trials={}
            for k in methods:
                c=clock.pop((k,fid))
                linked=outcomes.pop((k,fid),[])
                expected=list(labels)if c["valid"]and not k.startswith("R0-")else []
                check(sorted(v["reference"] for v in linked)==sorted(expected),"frame reference coverage")
                trials[k]=frame_result(fid,data[k][fid],c,linked)
            shots.append(dict(id=fid,ms=frame["t_ms"],source=sources[fid,]["sha256"],
                              png=images.image(sources[fid,],saved),gold=labels,r=trials))
        check(len(shots)==36 and len({s["ms"]for s in shots})==36,"wrong shot count")
        prompts={}
        for row in exams:
            if row["scene"]!=scene:
                continue
            if row["method"].startswith("script/"):
                continue
            key=row["method"].split("/")[0]
            q=prompts.setdefault(row["query"],dict(ms=row["ms"],text=row["text"],expected=row["expected"],answers={}))
            check(q["ms"]==row["ms"] and q["text"]==row["text"] and key not in q["answers"],"unpaired question")
            q["answers"][key]={x:row[x]for x in ("gate","strict","diagnosis","limitation","state","top3","tp","fp","fn")}
        check(len(prompts)==10 and all(set(q["answers"])==set(data)and any(f["ms"]==q["ms"]for f in shots)
                                      for q in prompts.values()),"query availability")
        groups.append(dict(id=scene,title=title,items=items,frames=shots,questions=dict(sorted(prompts.items()))))
    check(not outcomes and not clock and sum(len(g["items"])for g in groups)==202,"extra methods")
    return dict(stage=phase or "D",methods=methods,phases={k:PHASES.get(k,"D")for k in methods},groups=groups)


def render(phase):
    doc=TEMPLATE.read_text(encoding="utf8")
    check(doc.count("@TRIALS@")==1,"template changed")
    content=json.dumps(bundle(phase),ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    # Break the HTML at frame boundaries so Git can reuse the 288 PNGs across incremental updates.
    content=content.replace(',"png":',',\n"png":').replace(',"gold":',',\n"gold":')
    return doc.replace("@TRIALS@",content).encode("utf8")


def latest():
    covered=[p for p in d.ORDERS if (d.DEST/p/"graphs.tsv").is_file()]
    check(covered and covered==list(d.ORDERS[:len(covered)]),"need a contiguous series")
    return covered[-1]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    opts=p.parse_args()
    phase=latest()
    content=render(phase)
    if opts.save and VIEW.exists() and VIEW.read_bytes()!=content:
        # Advance only the generated viewer after checking its entire previous version.
        key=d.ORDERS.index(phase)
        check(key>0 and VIEW.read_bytes()==render(d.ORDERS[key-1]),"unexpected earlier viewer")
        temporary=VIEW.with_suffix(".tmp")
        with temporary.open("xb") as f:
            f.write(content)
        temporary.replace(VIEW)
    write_or_verify(d.DEST,{VIEW.name:content},opts.save)
