"""Development survey on frame-only household inputs. Reference masks live outside inference."""
from pathlib import Path
import argparse
from collections import defaultdict
from unittest.mock import patch
import recognition as r
from recognition import HERE,ROOT,digest,sha,packed,read,write,stream_rows

INPUT=HERE/"household_media/inputs.jsonl"
# Fixed for the complete YCB-V collection. No per-video or per-frame selection.
PRODUCTS=["coffee can","cracker box","sugar box","tomato soup can","mustard bottle",
          "tuna can","pudding box","gelatin box","canned meat","banana","pitcher",
          "bleach bottle","bowl","mug","power drill","wood block","scissors",
          "marker","large clamp","extra large clamp","foam brick"]
KINDS=["can","box","bottle","banana","pitcher","bowl","mug","drill","block",
       "scissors","marker","clamp","brick"]
R2=["R2-D","R2-geo","R2-low","R2-cap12"]


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def queries(vocab,each):
    return [". ".join(vocab[i:i+each])+"." for i in range(0,len(vocab),each)]


PROMPTS={"common":list(r.VOCAB),"kinds":queries(KINDS,7),"onekind":queries(KINDS,1),
         "products":queries(PRODUCTS,7),"oneproduct":queries(PRODUCTS,1)}


def sources():
    rows=list(stream_rows(INPUT))
    clips=defaultdict(list)
    for x in rows:
        require(set(x)=={"id","clip_id","frame_id","t_ms","path","time_s","sha256"},"unexpected field")
        path=(ROOT/x["path"]).resolve()
        require(path.parent==(ROOT/".local/data/household016/rgb").resolve() and path.name==x["id"]+".png"
                and sha(path)==x["sha256"] and x["frame_id"]==x["id"].replace("_",":")
                and x["frame_id"].split(":")[0]==x["clip_id"] and x["t_ms"]>=0
                and abs(x["t_ms"]-x["time_s"]*1000)<1,"image or clock")
        clips[x["clip_id"]].append(x["t_ms"])
    require(len(clips)==3 and len(rows)==len({x["frame_id"] for x in rows})==24 and
            all(len(set(v))==8 and v==sorted(v) for v in clips.values()),"incomplete survey")
    return rows


def name(group):
    return "household-"+group+"-v1"


def plan(group):
    rows=sources()
    conditions=list(r.CONDITIONS) if group=="common" else R2
    cfg=dict(phase="development",source=sha(INPUT),frames=digest(rows),queries=PROMPTS[group],
             group=group,code=sha(Path(__file__)),conditions=conditions)
    return rows,cfg


def run(group,steps):
    rows,cfg=plan(group)
    print(group,len(rows),len(cfg["queries"]),digest(cfg),flush=True)
    if not steps:
        return
    require(group=="common" or all(t in ("D","prepare") for t in steps),"catalog contrast is D only")
    target=HERE/"runs"/name(group)/"sampling.json"
    if not target.exists():
        write(target,cfg)
    require(read(target)==cfg,"changed condition")
    args=argparse.Namespace(dataset="ycb-video",selection="fixed_"+digest(cfg)[:20],run=name(group),stages=steps)
    with patch.object(r,"sources",lambda dataset,selection:rows),patch.object(r,"VOCAB",cfg["queries"]),\
         patch.object(r,"CONDITIONS",cfg["conditions"]):
        r.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("group",choices=[*PROMPTS,"all"])
    p.add_argument("steps",nargs="*")
    a=p.parse_args()
    require(set(a.steps)<={"prepare","D","Q","G","verifyQ","verifyG"},"stage")
    if a.group=="all":
        require(set(a.steps)<={"prepare","D"},"only detector panorama may be grouped")
        for g in PROMPTS:
            run(g,a.steps)
    else:
        run(a.group,a.steps)
