"""Separate sampling and query wording for box search. No truth labels used."""
from collections import Counter
import argparse
import re
from pathlib import Path
from PIL import Image
from requery import HERE,ROOT,folder,d_candidates,tid,read,sha,digest,write,stream_rows,iou
from bridge import canonical


def checked_output(run,task,arts):
    if task.get("outcome")!="ok" or task.get("state")!="finished":
        raise ValueError("incomplete task: "+task["task_id"])
    for aid in task["output_artifact_ids"]:
        entry=arts[aid]
        if sha(run/entry["path"])!=entry["sha256"]:
            raise ValueError("corrupt "+aid)
    art=arts[task["response_artifact_id"]]
    src=run/art["path"]
    out=read(src)
    if out["request_sha256"]!=task["request_sha256"]:
        raise ValueError("unaligned response")
    return out["result"],src


def extract(run):
    manifest=read(run/"manifest.json")
    cfg=manifest["config"]
    if digest(cfg)!=manifest["config_sha256"] or cfg["box"]!=.2 or cfg["mock"]:
        raise ValueError("configuration mismatch")
    q,=cfg["plans"]
    tasks={t["task_id"]:t for t in stream_rows(run/"tasks.jsonl")}
    arts={r["artifact_id"]:r for r in stream_rows(run/"artifacts.jsonl")}
    output={}
    for frame in q["full"]:
        key=tid(q,"D",frame)
        task=tasks[key]
        result,src=checked_output(run,task,arts)
        req=read(src.with_name("input.json"))
        if (digest([manifest["config_sha256"],req])!=task["request_sha256"]
            or req["frame_id"]!=frame or req["question"]!=q["question"]
            or result["image_sha256"]!=req["image_sha256"]
            or result["query"]!=". ".join(q["aliases"])+"."
            or result["raw_sha256"]!=sha(src.with_name("raw.npz"))
            or result["candidates"]!=d_candidates(result,.20)):
            raise ValueError("invalid query alignment: "+frame)
        output[frame]=result
    return cfg,q,output


def grouped(q,cfg):
    base=folder(q["before"]["run"])
    snapshot=read(base/"manifest.json")
    items=snapshot["config"]["sources"]
    arts={a["path"]:a for a in stream_rows(base/"artifacts.jsonl")}
    predictions={(p["frame_id"],p["condition"]):p for p in stream_rows(base/"predictions.jsonl")
                 if p["condition"] in ["R2-low","R2-D"]}
    out={}
    for r in items:
        frame=r["frame_id"]
        if frame not in cfg["frames"]:
            continue
        if sha(ROOT/r["path"])!=r["sha256"]:
            raise ValueError("changed image")
        with Image.open(ROOT/r["path"]) as im:
            if digest(im.convert("RGB").tobytes())!=cfg["frames"][frame]["rgb_sha256"]:
                raise ValueError("different pixels")
        pairs={}
        for mode in ["R2-low","R2-D"]:
            row=predictions[frame,mode]
            path=base/row["source_ref"]
            if sha(path)!=arts[row["source_ref"]]["sha256"] or read(path)["result"]["nodes"]!=row["nodes"]:
                raise ValueError("changed source")
            pairs[mode]=[r for r in row["nodes"] if canonical(r["label"])=="箱"]
        out[frame]=pairs
    return out


def summarize(pairs):
    hist=Counter(n.get("decoded",{}).get("0.25",n.get("label","")) for p in pairs for n in p)
    return dict(frames=len(pairs),hit=sum(bool(p) for p in pairs),boxes=sum(len(p) for p in pairs),
                peak=max(map(len,pairs)),over_cap=sum(len(p)>24 for p in pairs),labels=hist)


def compare(groups,focused):
    a=Counter()
    for k,nodes in groups.items():
        target=focused[k]
        a["both" if nodes and target else "group_only" if nodes else "focused_only" if target else "neither"]+=1
        if any(iou(x["bbox"],y["bbox"])>=.5 for x in nodes for y in target):
            a["any_overlap_at_50"]+=1
    return a


def report(name):
    run=folder(name)
    cfg,q,out=extract(run)
    if q["target"]!="箱":
        raise ValueError("box-only diagnostic")
    common=grouped(q,cfg)
    windows=set(q["windows"])
    info=dict(run=name,program=sha(Path(__file__)),manifest=sha(run/"manifest.json"),source=q["before"]["run"],
              question=q["question"],window_count=len(windows),shared=len(common),n=len(out),
              caveat="Candidates only. A decoded name is not required before VLM verification. No precision or recall.",
              thresholds={},elapsed=sum(p["elapsed_seconds"] for p in out.values()))
    for cutoff in [.2,.3,.4,.5]:
        focused={k:d_candidates(v,cutoff) for k,v in out.items()}
        selected={k:v for k,v in focused.items() if k in common}
        metrics=dict(full=summarize(list(focused.values())),common=summarize(list(selected.values())),
             i5_window=summarize([v for k,v in focused.items() if k in windows]),
             extra=summarize([v for k,v in focused.items() if k not in common]))
        if cutoff in (.2,.3):
            group={k:v["R2-low" if cutoff==.2 else "R2-D"] for k,v in common.items()}
            metrics.update(group=summarize(list(group.values())),comparison=compare(group,focused))
        info["thresholds"][str(cutoff)]=metrics
        print(cutoff,[(k,r["hit"],r["boxes"]) for k,r in metrics.items() if "hit" in r],metrics.get("comparison"))
    target=HERE/"measurements"/(name+"-D.json")
    if target.exists() and read(target)!=info:
        raise ValueError("different replay")
    if not target.exists():
        write(target,info)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    report(p.parse_args().run)
