"""Create a local, single-clip offline viewer for the saved image detections."""
import argparse
from pathlib import Path
import os
import json
from collections import Counter
from frames import HERE,load,digest,save,lines
from bridge import LEXICON,canonical
from model_inputs import DATASETS,ROOT

ALIAS=dict(LEXICON)
ALIAS.update({"収納容器":["container","bin"],"段ボール":["box","carton","package"],
              "カメラ":["camera"],"マウス":["mouse"],"スマホ":["phone"],"荷物":["package","bag"],
              "台車":["cart"],"家具":["cabinet","shelf","table","desk","chair","rack"]})


def export(run,out):
    folder=HERE/"runs"/run
    manifest=load(folder/"manifest.json")
    cfg=manifest["config"]
    cids={r["clip_id"] for r in cfg["sources"]}
    if len(cids)!=1:
        raise ValueError("expected a single continuous episode")
    cid=cids.pop()
    sources,frames=DATASETS[cfg["dataset"]]
    clip,=[c for c in load(sources)["clips"] if c["clip_id"]==cid]
    media=(sources.parent/clip["path"]).resolve()
    if digest(media)!=clip["sha256"]:
        raise ValueError("wrong clip")
    refs={r["frame_id"]:r for r in lines(frames) if r["clip_id"]==cid}
    records={(r["frame_id"],r["condition"]):r for r in lines(folder/"predictions.jsonl")}
    mapping={r["path"]:r["sha256"] for r in lines(folder/"artifacts.jsonl")}
    def url(path):
        return os.path.relpath(path,out).replace("\\","/")
    rows=[]
    for r in cfg["sources"]:
        im=ROOT/r["path"]
        ref=refs[r["frame_id"]]
        if digest(im)!=r["sha256"] or ref["t_ms"]!=r["t_ms"] or ref["video_sha256"]!=clip["sha256"]:
            raise ValueError("frame mismatch")
        row=dict(fid=r["frame_id"],frame=ref["number"],t=r["t_ms"],image=url(im),
                 pts=ref["pts"],timebase=ref["time_base"],results={})
        for c in ["R2-D","R2-low","R2-cap12","R2-geo"]:
            value=records[r["frame_id"],c]
            src=folder/value["source_ref"]
            if digest(src)!=mapping[value["source_ref"]]:
                raise ValueError("wrong response")
            artifact=load(src)
            if artifact["outcome"]!=value["outcome"]:
                raise ValueError("outcome mismatch")
            for key in ("edges","nodes"):
                if (artifact["result"] or {}).get(key,[])!=value[key]:
                    raise ValueError("prediction mismatch")
            row["results"][c]=dict(src=url(src),status=value["outcome"],nodes=value["nodes"],edges=value["edges"])
        rows.append(row)
    out.mkdir(parents=True,exist_ok=True)
    report={}
    for c in rows[0]["results"]:
        hits=[]
        for row in rows:
            ans=row["results"][c]
            for n in ans["nodes"]:
                if canonical(n["label"])=="箱":
                    hits.append(dict(frame=row["frame"],t_ms=row["t"],label=n["label"],local_id=n["id"],
                                     bbox=n["bbox"],score=n["score"]))
        report[c]=dict(n_frames=len(rows),hit_frames=len({h["frame"] for h in hits}),n_crops=len(hits),
                       grades=dict(Counter(h["label"] for h in hits)),hits=hits)
    data=dict(run=run,clip=cid,video=url(media),credit=load(sources)["credit"],license=load(sources)["license"],
               refs=url(sources),rows=rows,aliases=ALIAS)
    page=(HERE/"timeline.html").read_text("utf8").replace("/*DATA*/{}",json.dumps(data,ensure_ascii=False).replace("<",r"\u003c"))
    index=out/"index.html"
    if index.exists() and index.read_text("utf8")!=page:
        raise ValueError("changed version")
    if not index.exists():
        index.write_text(page,encoding="utf8",newline="\n")
    path=out/"counts.json"
    if path.exists() and load(path)!=report:
        raise ValueError("changed counts")
    if not path.exists():
        save(path,report)
    for key,r in report.items():
        print(key,r["n_frames"],r["hit_frames"],r["n_crops"],r["grades"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("out",type=Path)
    args=p.parse_args()
    export(args.run,args.out)
