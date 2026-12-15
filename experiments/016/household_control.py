"""Test the product query and clock logic with masks and ideal labels; not a detection metric."""
import argparse
from collections import Counter
from pathlib import Path
from household_search import (START,END,CATALOG,PRODUCTS,MODES,INPUT,HERE,find,overlap,read,sha,digest,
                              packed,stream_rows,require,spec,preserve)


def scenes(rows,condition):
    for r in rows:
        nodes=[]
        for i,o in enumerate(r["objects"]):
            if o["pixels"]<=0:
                continue
            k=o["obj_id"]-1
            label=CATALOG[k][2]
            text=""
            if condition=="product":
                label=PRODUCTS[k]
            if condition=="with_text":
                text=PRODUCTS[k]
            if condition=="missing_difficult" and o["fraction"]<.5:
                continue
            if condition=="missing_difficult":
                label=PRODUCTS[k]
            nodes.append(dict(id=f"n{i}",label=label,text=text,bbox=o["bbox"]))
        yield dict(frame_id=r["frame_id"],clip_id=r["clip_id"],t_ms=r["t_ms"],source_ref="annotation",nodes=nodes)


def trials(rows):
    truth={r["frame_id"]:r for r in rows}
    for condition in ("category","product","with_text","missing_difficult"):
        stream=list(scenes(rows,condition))
        for q in spec()["questions"]:
            item=q["id"]
            wanted={k:[o for o in r["objects"] if o["obj_id"]==item and o["pixels"]>0]
                    for k,r in truth.items()}
            clips=sorted({truth[k]["clip_id"] for k,x in wanted.items() if x})
            for mode in MODES:
                def matched(h):
                    return any(overlap(o["bbox"],h["box"])>=.5 for o in wanted[h["frame"]])
                hits=find(q["text"],mode,stream)
                require(hits==find(q["alternate"],mode,stream),"alias mismatch")
                targets=[]
                for clip in clips:
                    latest=max(truth[k]["t_ms"] for k,o in wanted.items() if o and truth[k]["clip_id"]==clip)
                    last=max((h for h in hits if h["clip"]==clip),key=lambda h:h["time"],default=None)
                    targets.append(dict(clip=clip,latest=latest,returned=last["time"] if last else None,
                                   correct=bool(last and matched(last) and last["time"]==latest)))
                yield dict(group=condition,mode=mode,id=item,text=q["text"],clips=targets,returned=len(hits),
                      top1=any(map(matched,hits[:1])),top3=any(map(matched,hits[:3])))


def validate():
    rows=list(stream_rows(INPUT.with_name("truth.jsonl")))
    require([r["sha256"] for r in stream_rows(INPUT)]==[r["sha256"] for r in rows],"input mismatch")
    require(read(HERE/"measurements/household-questions.json")==spec(),"different protocol")
    for p,(a,b,kind) in zip(PRODUCTS,CATALOG,strict=True):
        frame=dict(frame_id="a",clip_id="u",t_ms=0,source_ref="mock",
                   nodes=[dict(id="n1",label=p,bbox=[0.,0.,1.,1.])])
        text=START+a+END
        for mode in ("category","product","prefer"):
            require(len(find(text,mode,[frame]))==1,"class lookup failed")
        require(not find(text,"adjacent",[frame]),"single frame cannot self-confirm")
        require(not find(text,"adjacent",[frame,dict(frame,frame_id="x",clip_id="z",t_ms=33)]),"wrong clip")
        require(not find(text,"adjacent",[frame,dict(frame,frame_id="b",t_ms=60)]),"clock gap")
        require(len(find(text,"adjacent",[frame,dict(frame,frame_id="b",t_ms=33)]))==2,"adjacency")
    results=list(trials(rows))
    summary={}
    for r in results:
        out=summary.setdefault(r["group"]+"/"+r["mode"],Counter())
        if r["clips"]:
            out["n"]+=1
            out["top1"]+=int(r["top1"])
            out["top3"]+=int(r["top3"])
            out["last"]+=sum(t["correct"] for t in r["clips"])
            out["clocks"]+=len(r["clips"])
        else:
            out["unannotated"]+=1
            out["returned_unannotated"]+=int(r["returned"]>0)
    for k,v in summary.items():
        require(v["n"]==10 and v["clocks"]==15 and v["unannotated"]==11,"unpaired catalog")
        print(k,v["top1"],v["top3"],v["last"],v["returned_unannotated"])
    for variant in ("product","with_text"):
        ctrl=summary[variant+"/product"]
        require(ctrl["top1"]==10 and ctrl["last"]==15 and ctrl["returned_unannotated"]==0,"positive control")
    detail=HERE/".local/household-control-v1/details.jsonl"
    preserve(detail,b"".join(packed(r)+b"\n" for r in results))
    report=dict(synthetic_predictions=True,source=sha(INPUT.with_name("truth.jsonl")),
                program=sha(Path(__file__)),protocol=digest(spec()),scores=summary,details=sha(detail))
    preserve(HERE/"measurements/household-control-v1.json",packed(report)+b"\n")


if __name__=="__main__":
    validate()
