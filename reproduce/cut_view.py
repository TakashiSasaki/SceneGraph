"""Build a time-limited comparison viewer. Uses registered reports, never starts an encoder."""
import argparse
import base64
import json
import os
from pathlib import Path
import re

import cut_metrics as cm
from tum_lookup import check,sha,write_or_verify

ROOT=cm.EX.parents[1]
TEMPLATE=Path(__file__).with_name("cut-screen.html")
LOCAL=ROOT/".local/reports/deadlines.html"
MODES=[(c,l,m)for c in cm.CONDITIONS for l in cm.LEVELS for m in cm.METHODS]
DEMO_CLIP="freiburg1_desk"
DEMOS=((1,"01"),(1,"08"),(2,"07"))
DEMO_MODE=("R2-geo","I4","fusion")


def photo_path(f,r):
    stem=f.replace(":","_")
    ds=r["dataset"]
    check(ds in ("tum","ego") and f==r["frame_id"] and stem==r["id"]and
          re.fullmatch(r"(?:freiburg[123]_[a-z0-9_]+|ego_[0-9a-f]{12})_[0-9]{8}",stem),
          "unexpected frame id")
    if r["mode"]=="full-k2":
        folder=ROOT/(".local/data/"+ds+"016/K2")
    else:
        check(r["mode"]=="additional","wrong frame selection")
        folder=(cm.EX/".local/complement")if r["clip_id"]==cm.BOX else cm.BASE/".local/frames"
    path=folder/(stem+".png")
    check(path==path.resolve() and path.is_relative_to(ROOT) and not path.is_symlink(),"indirect pixel path")
    return path


def embedded(file):
    if not file.exists():
        return {}
    m=re.search(r'<script id="records" type="application/json">([^\n]+)</script>',file.read_text(encoding="utf8"))
    check(m is not None,"missing viewer data")
    return {k:r["src"] for k,r in json.loads(m[1])["frames"].items()
            if r["src"].startswith("data:image/png;base64,")}


def photos(frames,sample,local,saved):
    result={}
    for k,r in sorted(frames.items()):
        path=photo_path(k,r)
        link=""
        if local or k in sample:
            if path.is_file():
                blob=path.read_bytes()
            else:
                check(not local and k in saved,"missing registered input "+k)
                blob=base64.b64decode(saved[k].split(",",1)[1],validate=True)
            check(blob.startswith(b"\x89PNG\r\n\x1a\n") and sha(blob)==r["sha256"],"wrong image "+k)
            if local:
                link=Path(os.path.relpath(path,LOCAL.parent)).as_posix()
            else:
                link="data:image/png;base64,"+base64.b64encode(blob).decode()
        result[k]=dict(src=link,t=r["t_ms"],hash=r["sha256"],file=path.relative_to(ROOT).as_posix())
    return result


def credit():
    credits={}
    clips={}
    for ds in ("tum","ego"):
        meta=json.loads((cm.EX/(ds+"_sources.json")).read_bytes())
        check(meta["license"]=="CC BY 4.0" and meta["license_url"]=="https://creativecommons.org/licenses/by/4.0/"
              and meta["attribution_source"].startswith("https://"),"credit metadata")
        credits[ds]=[meta[k]for k in ("credit","attribution_source","license_url")]
        for info in meta["clips"]:
            url=info.get("original",info.get("url"))
            if ds=="ego":
                check(re.fullmatch("[a-f0-9]{32}",url),"source clip ID")
            else:
                check(url.startswith("https://webshare.cvg.cit.tum.de/"),"source URL")
            check(info["clip_id"]not in clips,"duplicate clip")
            clips[info["clip_id"]]=dict(set=ds,source=url)
    return credits,clips


def bundle(local=False,only=()):
    credits,clips=credit()
    sample=set()
    frames={}
    events={}
    blocks=[]
    pairs=[]
    row_count=0

    def pack(t):
        event=None
        if t["returned"]:
            f=t["frame"]
            check(f in frames and frames[f]["t_ms"]==t["seen_ms"],"unregistered time")
            signature=(f,t["event"],t["name"],t["bbox"])
            event=events.setdefault(signature,len(events))
        route=None if t["path"]=="-" else json.loads(t["path"])
        return [event,t["pool"],t["candidates"],t["tied"],t["literal"],t["lexical_top"],t["lexical_state"],route,t["issues"]]

    for j in cm.plan():
        cid,cut=j["clip"],j["quarter"]
        if only and cid not in only:
            continue
        idx=j["frames"]
        g=j["control"]|j["causal"]
        frames.update({f:idx[f]for f in g})
        series=sorted(g,key=lambda f:(idx[f]["t_ms"],f))
        check(all(idx[f]["clip_id"]==cid and idx[f]["t_ms"]<=j["at_ms"]for f in series),"timeline")
        a=cm.unique(cm.load(j,"control"),*cm.AXES)if cut<4 else {}
        b=cm.unique(cm.load(j,"causal"),*cm.AXES)
        row_count+=len(a)+len(b)
        qlist=[]
        for (q,),info in sorted(j["questions"].items()):
            check(q.startswith(cid+"-q")and q[-2:].isdigit(),"unknown query")
            comparisons=[]
            for setting in MODES:
                key=(*setting,q)
                old=a.get(key)
                new=b[key]
                transition=None
                if old:
                    result=cm.pair(j,old,new)
                    pairs.append(result)
                    transition=result["transition"]
                    if cid==DEMO_CLIP and (cut,q[-2:])in DEMOS and setting==DEMO_MODE:
                        check(result["changed"] and result["both_shared_changed"]==int(q[-2:]!="01"),
                              "sample changed")
                        sample.update([old["frame"],new["frame"]])
                comparisons.append([pack(old)if old else None,pack(new),transition])
            qlist.append(dict(id=q,text=info["text"],ranks=comparisons))
        blocks.append(dict(clip=cid,quarter=cut,limit=j["at_ms"],series=series,
            left=sorted(j["control"]-j["causal"]),right=sorted(j["causal"]-j["control"]),
            questions=qlist,causal=next(iter(b.values()))["trial"],control=next(iter(a.values()))["trial"]if a else ""))
    known={b["clip"]for b in blocks}
    check(known==(set(only)if only else set(clips))and len(blocks)==len(known)*4 and
          len(pairs)==len(known)*480 and row_count==len(known)*1120,"incomplete selection")
    check(DEMO_CLIP not in known or len(sample)==5,"sample count")
    compact=[[f,e,name,json.loads(box)]for f,e,name,box in events]
    check(all(events[k]==i for i,k in enumerate(events)),"wrong event pointer")
    saved={}if local else (embedded(cm.DEST/"first/view.html")or embedded(cm.DEST/"view.html"))
    pix=photos(frames,sample,local,saved)
    return dict(modes=MODES,events=compact,frames=pix,blocks=blocks,credit=credits,
                clips={k:clips[k]for k in sorted(known)},local=local,
                stats=list(cm.summary(pairs,"all")),rankings=row_count)


def render(data):
    source=TEMPLATE.read_text(encoding="utf8")
    check(source.count("CUT_DATA_HERE")==1,"template")
    packed=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    return source.replace("CUT_DATA_HERE",packed.replace("<",r"\u003c").replace("&",r"\u0026")).encode()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--first",action="store_true",help="the initial three clips only")
    p.add_argument("--local",action="store_true",help="verify the registered photos and link to restored PNGs")
    p.add_argument("--save",action="store_true",help="write the complete portable table when absent")
    o=p.parse_args()
    check(not(o.local and o.save),"one output at a time")
    data=bundle(o.local,cm.FIRST if o.first else ())
    target=LOCAL if o.local else cm.DEST/"view.html"
    if o.first:
        target=LOCAL.with_name("deadlines-first.html")if o.local else cm.DEST/"first/view.html"
    n=sum(bool(r["src"])for r in data["frames"].values())
    ranks,count=(3360,274)if o.first else (15680,2289)
    check(data["rankings"]==ranks and len(data["frames"])==count and n==(count if o.local else 5),"scope")
    payload=render(data)
    print(data["rankings"],"rankings,",len(data["events"]),"unique top events,",n,"photos,",len(payload),"bytes")
    write_or_verify(target.parent,{target.name:payload},o.local or o.save)
