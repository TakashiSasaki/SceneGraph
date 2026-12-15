"""Development follow-up. Fixed, overlapping 2x2 and 4x4 windows on all six warehouse photos."""
import argparse
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import rack_run as rack
from rack_run import HERE,ROOT,r,read,sha,digest,packed,require,stored

SCALES=[2,4]
OUTPUT=HERE/".local/rack-windows-v1"
CONDITIONS=["R2-D","R2-low"]


def rects(size,n):
    w,h=size
    def bounds(total,k):
        width=round(total*1.2/n)
        lo=round(k*(total-width)/(n-1))
        return lo,lo+width
    for y in range(n):
        t,b=bounds(h,y)
        for x in range(n):
            l,u=bounds(w,x)
            yield [l,t,u,b]


def derive():
    rows=[]
    for photo in rack.inputs():
        with Image.open(ROOT/photo["path"]) as source:
            im=source.convert("RGB")
        for factor in SCALES:
            for k,region in enumerate(rects(im.size,factor)):
                key=f"{photo['id']}_{factor}_{k:02d}"
                p=OUTPUT/(key+".png")
                stream=BytesIO()
                im.crop(region).save(stream,format="PNG",compress_level=3)
                data=stream.getvalue()
                stored(p,data)
                rows.append(dict(id=key,clip_id=photo["id"],frame_id=key+":00000000",t_ms=0,time_s=0.,
                                 sha256=digest(data),path=p.relative_to(ROOT).as_posix(),extent=list(im.size),
                                 parent_sha256=photo["sha256"],factor=factor,index=k,rect=region))
    require(len(rows)==len({x["id"] for x in rows})==120,"window coverage")
    return rows


def config(rows,group):
    spec=dict(ids=rows,code=sha(Path(__file__)),parent=sha(Path(rack.__file__)),queries=rack.GROUPS[group],
              scales=SCALES,group=group,conditions=CONDITIONS)
    return dict(run="rack-tiles-"+group+"-v1",dataset="rack-tiles",selection="fixed_"+digest(spec)[:20],
                spec=spec,requests=len(rows)*len(rack.GROUPS[group]))


def check_plan(prepare=False):
    rows=derive()
    specs={k:config(rows,k) for k in rack.GROUPS}
    path=HERE/"measurements/rack-windows-plan-v1.json"
    if prepare:
        stored(path,packed(specs)+b"\n")
    require(read(path)==specs,"plan change")
    return specs


def run(group,cfg,steps):
    spec=cfg["spec"]
    with patch.object(r,"sources",lambda dataset,selection:spec["ids"]),patch.object(r,"VOCAB",spec["queries"]),\
         patch.object(r,"CONDITIONS",CONDITIONS):
        args=argparse.Namespace(dataset=cfg["dataset"],selection=cfg["selection"],run=cfg["run"],stages=steps)
        r.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["plan","prepare","D"])
    a=p.parse_args()
    settings=check_plan(a.mode=="plan")
    for g,conf in settings.items():
        print(g,conf["requests"],conf["selection"])
        if a.mode!="plan":
            run(g,conf,[a.mode])
