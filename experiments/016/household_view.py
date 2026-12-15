"""Build a local, read-only review of frozen Japanese query ranks. Render labels as text."""
from pathlib import Path
import argparse
import re
from household_search import (HERE,ROOT,INPUT,MODES,spec,read,stream_rows,sha,digest,require,overlap,
                              packed,preserve,PRODUCTS,CATALOG)

BASES={"d":"household-search-d-v1","phrase":"household-search-phrase-v1",
       "solo":"household-search-solo-v1","combined":"household-search-combined-v1"}
TEMPLATE=HERE/"household_view.html"


def gather(key,refs):
    stem=BASES[key]
    base=HERE/".local"/stem
    record=read(HERE/"measurements"/(stem+".json"))
    audit=read(HERE/"measurements"/(stem+"-ambiguity.json"))
    seal=read(base/"complete.json")
    require(seal==record["seal"] and seal["spec"]==digest(spec()) and
            seal["rankings"]==sha(base/"rankings.jsonl")==audit["rankings"] and
            record["answers"]==audit["truth"]==sha(INPUT.with_name("truth.jsonl")) and
            record["details"]==sha(base/"assessment.jsonl") and
            sha(base/"ambiguity.jsonl")==audit["evidence"],"changed source")
    scores={(r["method"],r["q"]):r for r in stream_rows(base/"assessment.jsonl")}
    flags={(r["method"],r["query"]):r for r in stream_rows(base/"ambiguity.jsonl")}
    result={}
    for row in stream_rows(base/"rankings.jsonl"):
        q=row["query"]
        method="/".join([row["group"],row["condition"],row["mode"]])
        hits=row["hits"]
        a=scores.pop((method,q))
        rivals=flags.pop((method,q),None)
        require(bool(a["annotated"])==bool(rivals) and a["proposals"]==len(hits),"missing flags")
        def compact(h):
            f=refs[h["frame"]]
            require(h["clip"]==f["clip"] and h["time"]==f["time"] and
                    all(0<=v<=1 for v in h["box"]),"broken frame pointer")
            target=[o for o in f["objects"] if o["id"]==q]
            iou=max([overlap(o["bbox"],h["box"]) for o in target],default=0)
            return dict(frame=h["frame"],key=h["key"],box=h["box"],type=h["label"],text=h["text"],
                        specific=h["specific"],score=h["rank_score"],iou=iou)
        top=[compact(h) for h in hits[:3]]
        if rivals:
            for h,r in zip(top,rivals["top"],strict=True):
                require(h["frame"]==r["frame"] and h["key"]==r["key"] and
                        h["iou"]==r["iou"],"wrong ambiguity result")
                h.update(lead=r["lead"],mask=r["mask"],rival=r["rival"],other=r["other"])
        last=[]
        for clip in sorted(set(f["clip"] for f in refs.values())):
            proposals=[h for h in hits if h["clip"]==clip]
            selected=max(proposals,key=lambda h:h["time"],default=None)
            info=next((v for v in a["individual"] if v["clip"]==clip),None)
            if info:
                require(info["last"]==selected,"last evidence mismatch")
            last.append(dict(clip=clip,hit=compact(selected) if selected else None,
                    expected=info["last_reference"] if info else None,found=info["correct_last"] if info else None))
        rid=method+"/"+str(q)
        require(rid not in result,"duplicate ranking")
        result[rid]=dict(eligible=bool(a["annotated"]),count=len(hits),top=top,last=last)
    require(not scores and not flags and len(result)==len(seal["groups"])*len(seal["conditions"])*len(MODES)*21,
            "incomplete set")
    return result


def build(keys):
    inputs={r["frame_id"]:r for r in stream_rows(INPUT)}
    refs={}
    folder=ROOT/".local/data/household016"
    for f in stream_rows(INPUT.with_name("truth.jsonl")):
        fid=f["frame_id"]
        row=inputs.pop(fid)
        path=(ROOT/row["path"]).resolve()
        require(path.parent==(folder/"rgb").resolve() and path.stem==row["id"] and
                re.fullmatch(r"y[0-9]{3}_[0-9]{8}",path.stem) and
                sha(path)==row["sha256"]==f["sha256"] and f["t_ms"]==row["t_ms"],"wrong local frame")
        objects=[dict(id=o["obj_id"],key=o["id"],bbox=o["bbox"],fraction=o["fraction"])
                 for o in f["objects"] if o["pixels"]]
        refs[fid]=dict(clip=f["clip_id"],time=f["t_ms"],file=path.name,objects=objects)
    require(len(refs)==24 and not inputs and (folder/"inspection.html").is_file(),"missing frame or overlay")
    results={}
    for k in keys:
        batch=gather(k,refs)
        require(not set(results).intersection(batch),"duplicate method")
        results.update(batch)
    data=dict(names=[a for a,_,_ in CATALOG],aliases=[b for _,b,_ in CATALOG],frames=refs,results=results,
              methods=sorted(set("/".join(k.split("/")[:2]) for k in results)))
    json_text=packed(data).decode("utf-8").replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    template=TEMPLATE.read_text("utf-8")
    require(template.count("/*RESULTS*/")==1,"template")
    blob=template.replace("/*RESULTS*/",json_text).encode("utf-8")
    target="household-view-"+"-".join(keys)+"-v1"
    preserve(HERE/".local"/target/"index.html",blob)
    report=dict(total=len(results),methods=data["methods"],photos=24,keys=keys,document=digest(blob),
                code=sha(Path(__file__)),template=sha(TEMPLATE),truth=sha(INPUT.with_name("truth.jsonl")),
                sources={k:sha(HERE/"measurements"/(BASES[k]+".json")) for k in keys})
    preserve(HERE/"measurements"/(target+".json"),packed(report)+b"\n")
    print(target,len(results),len(blob),digest(blob))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("keys",nargs="+",choices=BASES)
    build(p.parse_args().keys)
