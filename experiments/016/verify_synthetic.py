"""Exercise scripted observations, not model predictions or an independent evaluation."""
import argparse
import json
from pathlib import Path
import sys
import platform
import numpy as np
import PIL

import evaluate
import frames
import history
import conditions

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"015"))
from sg_log import Journal, digest, lock, sha, write


def mini_video(folder):
    """Uneven PTS, frame-order verification and prefix reconstruction."""
    from fractions import Fraction
    import av
    video=folder/"vfr.mkv"
    times=[0,40,100,250,550,750,1000,1450,1500,2000]
    with av.open(str(video),"w") as mux:
        stream=mux.add_stream("ffv1",rate=100)
        stream.pix_fmt="yuv420p"
        stream.width=160
        stream.height=128
        stream.time_base=Fraction(1,1000)
        for i,t in enumerate(times):
            image=np.zeros((128,160,3),np.uint8)
            image[:,i*10:i*10+50,0]=255
            f=av.VideoFrame.from_ndarray(image,format="rgb24")
            f.pts=t
            f.time_base=Fraction(1,1000)
            for packet in stream.encode(f):
                mux.mux(packet)
        for packet in stream.encode():
            mux.mux(packet)
    src=folder/"vfr.json"
    write(src,dict(split="synthetic",clips=[dict(kind="video",clip_id="vfr",camera_id="c",
               scene_id="vfr",session_id="T0",offset_ms=0,path=video.name,sha256=sha(video))]))
    rows=list(frames.catalog(src))
    pre=list(frames.catalog(src,through=750))
    if [f["t_ms"] for f in rows]!=times or [f["t_ms"] for f in pre]!=times[:6]:
        raise ValueError("Index does not preserve PTS")
    return dict(verified=frames.replay(src,rows,{f["frame_id"] for f in rows}),
                through_750_ms=len(pre), frame_times_ms=times)


def safeguards(rows, observations):
    sample=rows[0].copy()
    sample["through_ms"]=0
    first=next(e for e in observations if e["frame_id"]==sample["frame_id"]).copy()
    first.pop("valid_until_ms")
    checks={}
    for case, bad in {"future":dict(first,knowledge_ms=1000),
                      "bad_box":dict(first,bbox=[.7,.5,.6,.7]),
                      "self_parent":dict(first,parent_id=first["entity_id"],relation="inside"),
                      "answer_leak":dict(first,ground_truth_id="secret")}.items():
        try:
            history.index_frames([sample],[bad])
        except ValueError:
            checks[case]="rejected"
        else:
            raise ValueError("Expected rejection: "+case)
    x=dict(first,entity_id="a",parent_id="b",relation="inside",kind="container",features={"name":"袋A"})
    y=dict(first,entity_id="b",parent_id="a",relation="inside",kind="container",
           event_id="b",features={"name":"袋B"})
    cycle=history.index_frames([sample],[x,y])
    reply=history.query(cycle,dict(query_id="cycle",text="袋Aはどこ",at_ms=0))
    if reply["state"]!="unknown" or "cycle" not in reply["ranked"][0]["issues"]:
        raise ValueError("Cycle not detected")
    checks["cycle"]="unknown"
    return checks


def run(root,folder):
    import av
    files=["sources.json","scripted_events.jsonl","questions.jsonl",
           "evaluation/answers.jsonl","evaluation/detection.jsonl"]
    cfg=dict(schema_version=1,experiment="016",run_id=folder.name,split="synthetic",
             source="scripted observations, not measured recognition",
             inputs={f:sha(root/f) for f in files},
             programs={p.name:sha(p) for p in [Path(__file__),HERE/"frames.py",HERE/"history.py",
                        HERE/"evaluate.py",HERE/"conditions.tsv",HERE.parent/"015/sg_log.py"]},
             python=platform.python_version(),pyav=av.__version__,numpy=np.__version__,
             pillow=PIL.__version__)
    keys=("K0","K1","K1_equal","K2","K3","K4")
    stages=[("catalog",(),"K0-K4"),("vfr",(),"PTS"),("guard",("catalog",),"prefix"),
            ("replay",("catalog",),"K2")]
    for k in keys:
        stages.extend([(k+"-index",("catalog",),k),(k+"-detect",("catalog",),k)])
        for i in (range(5) if k=="K2" else [4]):
            label=f"{k}-I{i}"
            stages.extend([(label,(k+"-index",),label),(label+"-score",(label,),label)])
    with lock(folder/"writer.lock"):
        log=Journal(folder,digest(cfg))
        write(folder/"manifest.json",cfg)
        for tid,parents,condition in stages:
            log.plan(tid,condition,tid,"synthetic-fixture",parents=parents)
        def do(tid,fn):
            result=log.execute(tid,dict(task=tid,config=digest(cfg)),fn,cacheable=False)
            log.snapshot()
            if result is None:
                raise ValueError("Failed stage "+tid+"; see attempts.jsonl")
            return result
        rows=do("catalog",lambda _:{"frames":list(frames.catalog(root/"sources.json"))})["frames"]
        # Verify source images on resume even when the frame task is already complete.
        for clip in frames.load(root/"sources.json")["clips"]:
            for photo in clip["photos"]:
                frames.checked(root,photo)
        events=list(frames.lines(root/"scripted_events.jsonl"))
        receipt=dict(kind=cfg["source"],sources_sha256=cfg["inputs"]["sources.json"],
                     contrasts=len(list(conditions.plan())),frames=len(rows),
                     vfr=do("vfr",mini_video),guards=do("guard",lambda _:safeguards(rows,events)),
                     detection={},search={})
        exported={r["frame_id"] for r in rows if "K2" in r["selected"]}
        receipt["rgb"]=do("replay",lambda _:{"verified":frames.replay(root/"sources.json",rows,exported)})
        for k in keys:
            selected={r["frame_id"] for r in rows if k in r["selected"]}
            eligible=[e for e in events if e["frame_id"] in selected]
            if k=="K4":
                order={r["frame_id"]:(r["clip_id"],r["k4_order"]) for r in rows}
                eligible.sort(key=lambda e:order[e["frame_id"]])
            idx=do(k+"-index",lambda _:history.index_frames(rows,eligible,k))
            report=do(k+"-detect",lambda _:evaluate.detection(rows,eligible,
                      frames.lines(root/"evaluation/detection.jsonl"),k))
            receipt["detection"][k]=dict(selected=len(selected),**report["counts"])
            if k=="K2":
                write(folder/"index.json",idx)
                write(folder/"frames.jsonl",b"".join((json.dumps(f,ensure_ascii=False)+"\n").encode()
                                                    for f in rows))
            for i in (range(5) if k=="K2" else [4]):
                label=f"{k}-I{i}"
                answers=do(label,lambda _:dict(answers=[history.query(idx,q,i)
                           for q in frames.lines(root/"questions.jsonl")]))["answers"]
                scores=do(label+"-score",lambda _:evaluate.score(answers,
                           frames.lines(root/"evaluation/answers.jsonl")))
                receipt["search"][label]={x:y for x,y in scores.items() if x!="per_query"}
                if label=="K2-I4":
                    write(folder/"answers.jsonl",b"".join((json.dumps(a,ensure_ascii=False)+"\n").encode()
                                                        for a in answers))
                    write(folder/"scores.json",scores)
        receipt["ledger"]={k:v for k,v in log.snapshot().items() if k!="utc"}
        write(folder/"receipt.json",receipt)
        return receipt


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("dataset",type=Path)
    cli.add_argument("run",type=Path)
    cli.add_argument("--receipt",type=Path)
    args=cli.parse_args()
    receipt=run(args.dataset,args.run)
    if args.receipt:
        if args.receipt.exists() and frames.load(args.receipt)!=receipt:
            raise ValueError("Different result: create a new receipt")
        if not args.receipt.exists():
            write(args.receipt,receipt)
    print(receipt["ledger"],receipt["search"]["K2-I4"],receipt["detection"])
