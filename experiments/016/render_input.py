"""Pass only approved image bytes and index keys to the frozen recognition pipeline."""
import argparse
from pathlib import Path
import re
import recognition as base
from recognition import HERE,ROOT,read,write,digest,sha

DATA=HERE/".local/render3d-v2"
PLAN="c7ef8f3b05087eb4d2ae6ca5e5a651715c49087b6db8cf9909e3715828519de5"
SEGMENTS={"pilot":["r22"],"rest":[f"r{i:02d}" for i in range(1,25) if i!=22]}


def sources(selection):
    plan=read(DATA/"plan.json")
    if digest(plan)!=PLAN:
        raise ValueError("different renderer plan")
    rows=[]
    for clip in SEGMENTS[selection]:
        for j in range(6):
            key=f"{clip}_{j:08d}"
            receipt=read(DATA/(key+".receipt.json"))
            image=DATA/(key+".png")
            if (receipt["id"]!=key or receipt["clip_id"]!=clip or receipt["frame_id"]!=clip+":"+key[-8:]
                    or receipt["t_ms"]!=j//2*60000+j%2*700 or receipt["sha256"]!=sha(image)
                    or image.resolve()!=ROOT/receipt["path"] or not image.resolve().is_relative_to(DATA)
                    or receipt["spec"]!=sha(DATA/(key+".json"))
                    or plan["inputs"][key]!=digest(read(DATA/(key+".json")))):
                raise ValueError("different render "+key)
            fields=("id","frame_id","clip_id","t_ms","sha256","path")
            rows.append(dict(**{k:receipt[k] for k in fields},time_s=receipt["t_ms"]/1000))
    if selection=="rest":
        seal=read(DATA/"complete.json")
        if (seal["plan"]!=sha(DATA/"plan.json") or seal["inputs"]!=sha(DATA/"inputs.jsonl")
                or seal["receipts"]!=sha(DATA/"receipts.jsonl") or seal["total"]!=144
                or sorted(rows+sources("pilot"),key=lambda r:r["id"])!=list(base.stream_rows(DATA/"inputs.jsonl"))):
            raise ValueError("unverified final dataset")
    return rows


def run(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",args.run):
        raise ValueError("name")
    rows=sources(args.group)
    print(args.group,len(rows),digest(rows),flush=True)
    if not args.stages:
        return
    dest=HERE/"runs"/args.run/"sampling.json"
    cfg=dict(stage="development",design="synthetic 3D images",code=sha(Path(__file__)),
             group=args.group,sources=digest(rows),plan=PLAN)
    if dest.exists():
        if read(dest)!=cfg:
            raise ValueError("different inputs")
    else:
        write(dest,cfg)
    args.dataset="render3d"
    args.selection="fixed_"+digest(cfg)[:16]
    base.sources=lambda dataset,selection: rows
    base.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("group",choices=SEGMENTS)
    p.add_argument("stages",nargs="*")
    args=p.parse_args()
    if set(args.stages)-{"prepare","D","Q","G","verifyQ","verifyG"}:
        raise ValueError("invalid stages")
    run(args)
