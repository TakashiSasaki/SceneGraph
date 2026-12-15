"""Separate later capture condition. Never join supplementary views into original timed queries."""
from pathlib import Path
import argparse
import re
import recognition as base
from recognition import HERE,ROOT,read,sha,digest,stream_rows,write
from sg_log import packed

DATA=HERE/".local"
PARENT=DATA/"render3d-v2"
GROUPS={"overhead-v1":18,"second-pass-v1":36}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def supplemental():
    rows=[]
    primary={m["id"]:m for m in read(PARENT/"plan.json")["frames"]}
    for name,n in GROUPS.items():
        root=DATA/name
        seal=read(root/"complete.json")
        cfg=read(root/"plan.json")
        observed=list(stream_rows(root/"receipts.jsonl"))
        require(sha(root/"receipts.jsonl")==seal["receipts"] and sha(root/"plan.json")==seal["plan"] and
            seal["total"]==len(observed)==len(cfg["frames"])==n and cfg["parent"]==digest(read(PARENT/"plan.json")),
            "different supplementary plan")
        for f,row in zip(cfg["frames"],observed,strict=True):
            key=f["id"]
            img=root/(key+".png")
            require(all(f[k]==row[k] for k in f) and key not in primary and f["phase"] in (0,2) and
                row==read(root/(key+".receipt.json")) and row["path"]==img.relative_to(ROOT).as_posix() and
                sha(img)==row["sha256"] and row["t_ms"]>60000*row["phase"]+700,"mismatched shot")
            rows.append(dict(**{k:row[k] for k in ("id","frame_id","clip_id","t_ms","sha256","path")},
                             time_s=row["t_ms"]/1000))
    require(len(rows)==len({r["frame_id"] for r in rows})==len({(r["clip_id"],r["t_ms"]) for r in rows})==54,
            "duplicate extra shot")
    return sorted(rows,key=lambda x:(x["clip_id"],x["t_ms"]))


def run(args):
    rows=supplemental()
    print(len(rows),digest(rows))
    if not args.stages:
        return
    require(re.fullmatch("extra-views-[a-zA-Z0-9-]+",args.run),"run ID")
    path=HERE/"runs"/args.run/"sampling.json"
    spec=dict(scope="additional camera positions only",code=sha(Path(__file__)),images=digest(rows),
           parents={k:sha(DATA/k/"complete.json") for k in GROUPS})
    if not path.exists():
        write(path,spec)
    require(read(path)==spec,"changed sampling")
    args.dataset="render3d-extra"
    args.selection="independent_"+digest(spec)[:16]
    base.sources=lambda d,s:rows
    base.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("stages",nargs="*")
    a=p.parse_args()
    require(not set(a.stages)-{"prepare","D","Q","G","verifyQ","verifyG"},"invalid stage")
    run(a)
