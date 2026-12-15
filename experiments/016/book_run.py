"""Recognition on independent still photographs, without TextOCR labels or search targets."""
from pathlib import Path
import argparse
from unittest.mock import patch
from PIL import Image
import recognition as r
from recognition import HERE,ROOT,sha,digest,read,stream_rows,packed
from render_search import stored,require

MEDIA=HERE/"books_media"
WORDS=["book","book spine","bookshelf","shelf","magazine","dvd case","cd case","text","label"]
GROUPS={"common":list(r.VOCAB),"shelf":[". ".join(WORDS)+"."],"single":[x+"." for x in WORDS]}
D=["R2-D","R2-geo","R2-low","R2-cap12"]
CONDITIONS={"common":list(r.CONDITIONS),"shelf":D,"single":D}


def inputs():
    rows=[]
    for item in stream_rows(MEDIA/"inputs.jsonl"):
        require(set(item)=={"id","path","size","sha256","rgb_sha256"},"unexpected input")
        path=(MEDIA/item["path"]).resolve()
        require(path.parent==ROOT/".local/data/books016" and sha(path)==item["sha256"],"photo change")
        with Image.open(path) as f:
            require(list(f.size)==item["size"] and digest(f.convert("RGB").tobytes())==item["rgb_sha256"],"pixel drift")
        clip="photo_"+item["id"]
        rows.append(dict(id=clip+"_00000000",frame_id=clip+":00000000",clip_id=clip,t_ms=0,time_s=0.,
                         path=path.relative_to(ROOT).as_posix(),sha256=item["sha256"]))
    require(len(rows)==len({r["sha256"] for r in rows})==len({r["id"] for r in rows})==8,"wrong photo set")
    return rows


def run_id(group):
    return "book-"+group+"-v1"


def sampling(group):
    return dict(dataset="TextOCR development",photos=inputs(),queries=GROUPS[group],group=group,
                conditions=CONDITIONS[group],source=sha(MEDIA/"inputs.jsonl"),code=sha(Path(__file__)))


def run(group,steps):
    cfg=sampling(group)
    key=digest(cfg)
    print(group,key,len(cfg["photos"])*(len(cfg["queries"])+len(cfg["conditions"])))
    target=HERE/"measurements"/("book-plan-"+group+".json")
    if not steps:
        stored(target,packed(cfg)+b"\n")
        return
    require(read(target)==cfg and (group=="common" or set(steps)<={"prepare","D"}),"unsupported plan")
    args=argparse.Namespace(dataset="books",selection="fixed_"+key[:20],run=run_id(group),stages=steps)
    with patch.object(r,"sources",lambda dataset,selection:cfg["photos"]),patch.object(r,"VOCAB",cfg["queries"]),\
         patch.object(r,"CONDITIONS",cfg["conditions"]):
        r.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("group",choices=[*GROUPS,"all"])
    p.add_argument("step",nargs="*")
    a=p.parse_args()
    require(set(a.step)<={"prepare","D","Q","G","verifyQ","verifyG"},"step")
    if a.group=="all":
        require(set(a.step)<={"prepare","D"},"detector only")
        for g in GROUPS:
            run(g,a.step)
    else:
        run(a.group,a.step)
