"""Seal the 144 individually verified artifacts. The renderer's first exports lack newline separators."""
import argparse
from pathlib import Path
import re
import render_input as pilot
from render_input import HERE,ROOT,DATA,PLAN,base,sha,digest,write,read
from sg_log import packed,stream_rows,lock


def normalize(lines,blob):
    if not lines or b"".join(packed(r) for r in lines)!=blob:
        raise ValueError("individual records disagree with packed stream")
    return b"".join(packed(r)+b"\n" for r in lines)


def store(path,data):
    if not path.exists():
        write(path,data)
    if path.read_bytes()!=data:
        raise ValueError("unexpected canonical file "+path.name)


def inputs():
    end=read(DATA/"complete.json")
    plan=read(DATA/"plan.json")
    if (end["total"]!=144 or digest(plan)!=PLAN or sha(DATA/"plan.json")!=end["plan"] or
        end["inputs"]!=sha(DATA/"inputs.jsonl") or end["receipts"]!=sha(DATA/"receipts.jsonl")):
        raise ValueError("unverified image generation")
    records=[]
    rows=[]
    out=DATA/"canonical"
    for m in sorted(plan["frames"],key=lambda x:x["id"]):
        key=m["id"]
        r=read(DATA/(key+".receipt.json"))
        if (not re.fullmatch(r"r[0-9]{2}_[0-9]{8}",key) or any(r[k]!=v for k,v in m.items())
            or r["path"]!=(DATA/(key+".png")).relative_to(ROOT).as_posix()
            or plan["inputs"][key]!=digest(read(DATA/(key+".json")))
            or any(sha(DATA/(key+suffix))!=r[k] for suffix,k in
                   [(".png","sha256"),(".mask.png","mask"),(".json","spec"),(".exr","exr")])):
            raise ValueError("incorrect render: "+key)
        records.append(r)
        rows.append(dict(**{k:r[k] for k in ("id","frame_id","clip_id","t_ms","sha256","path")},
                         time_s=r["t_ms"]/1000))
    if len({r["id"] for r in records})!=144:
        raise ValueError("missing or duplicate ID")
    with lock(DATA/"normalize.lock"):
        seal=dict(total=len(records),parent=sha(DATA/"complete.json"),code=sha(Path(__file__)))
        for k,items in [("inputs",rows),("receipts",records)]:
            name=k+".jsonl"
            raw=normalize(items,(DATA/name).read_bytes())
            store(out/name,raw)
            if list(stream_rows(out/name))!=items:
                raise ValueError("not JSON lines")
            seal[k]=sha(out/name)
        store(out/"complete.json",packed(seal)+b"\n")
    pilot_rows=[r for r in rows if r["clip_id"]=="r22"]
    rest=[r for r in rows if r["clip_id"]!="r22"]
    if pilot_rows!=pilot.sources("pilot") or len(rest)!=138 or set(r["clip_id"] for r in rest)!=set(pilot.SEGMENTS["rest"]):
        raise ValueError("wrong split")
    return rest


def main(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",args.run):
        raise ValueError("invalid run ID")
    rows=inputs()
    print("rest",len(rows),digest(rows),flush=True)
    if not args.stages:
        return
    dest=HERE/"runs"/args.run/"sampling.json"
    cfg=dict(stage="development",design="synthetic 3D images",code=sha(Path(__file__)),
             group="rest",sources=digest(rows),plan=PLAN,seal=sha(DATA/"canonical/complete.json"))
    if dest.exists():
        if read(dest)!=cfg:
            raise ValueError("changed plan")
    else:
        write(dest,cfg)
    args.dataset="render3d"
    args.selection="fixed_"+digest(cfg)[:16]
    base.sources=lambda dataset,selection:rows
    base.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("stages",nargs="*")
    args=p.parse_args()
    if set(args.stages)-{"prepare","D","Q","G","verifyQ","verifyG"}:
        raise ValueError("invalid stages")
    main(args)
