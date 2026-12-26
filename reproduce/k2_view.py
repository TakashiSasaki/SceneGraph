"""Build the offline question-level viewer for the K2 detector. Reading Git files needs only Python."""
import argparse
import base64
import json
from pathlib import Path
import re

import k2_pairs as pairs
from tum_lookup import check, sha, write_or_verify

ROOT=pairs.EX.parents[1]
TEMPLATE=Path(__file__).with_name("k2-screen.html")
LOCAL=ROOT/".local/reports/k2-search.html"
DEMOS=("freiburg1_desk-q01","freiburg1_desk-q03","freiburg1_desk-q10","freiburg3_cabinet-q08")
SETS=pairs.SETS


def checked_path(ds,r):
    uid=r["id"]
    path=ROOT/(".local/data/"+ds+"016/K2")/(uid+".png")
    check(re.fullmatch(r"[a-z0-9_]+_[0-9]{8}",uid) and uid==r["frame_id"].replace(":","_") and
          ROOT/r["path"]==path and path.resolve()==path and not path.is_symlink(),"unexpected local photo")
    return path


def photos(ds,used,frames,demos,local,saved):
    result={}
    for fid in sorted(used):
        r=frames[fid,]
        path=checked_path(ds,r)
        link=""
        if local or fid in demos:
            if path.exists():
                data=path.read_bytes()
            else:
                check(not local and fid in saved,"restore K2 photos first")
                data=base64.b64decode(saved[fid].split(",",1)[1],validate=True)
            check(data.startswith(b"\x89PNG\r\n\x1a\n") and sha(data)==r["sha256"],"wrong PNG "+fid)
            link="../data/"+ds+"016/K2/"+path.name if local else "data:image/png;base64,"+base64.b64encode(data).decode()
        result[fid]=dict(src=link,t=r["t_ms"],hash=r["sha256"],file=path.name)
    return result


def embedded():
    path=pairs.DEST/"view.html"
    if not path.is_file():
        return {}
    match=re.search(r'<script id="records" type="application/json">([^\n]+)</script>',path.read_text(encoding="utf8"))
    check(match is not None,"unexpected file format")
    return {k:v["src"] for k,v in json.loads(match[1])["frames"].items() if v["src"].startswith("data:image/png;base64,")}


def bundle(local=False,datasets=tuple(SETS)):
    d=dict(local=local,sets={},methods=pairs.METHODS,samples=(*pairs.SAMPLES,"one"),levels=pairs.LEVELS,questions={},
           evidence={},hits={},stats={},frames={},credit={},clips={})
    saved={} if local else embedded()
    for ds in datasets:
        meta=json.loads((pairs.EX/(ds+"_sources.json")).read_bytes())
        check(meta["license"]=="CC BY 4.0" and meta["license_url"]=="https://creativecommons.org/licenses/by/4.0/" and
              meta["attribution_source"].startswith("https://"),"missing attribution")
        d["credit"][ds]=[meta[k]for k in ("credit","attribution_source","license_url")]
        qs,frames,decisions,events=pairs.load(ds,include_pilot=True)
        check(len(list(pairs.audit_pairs(ds,qs,decisions)))==96*len(qs),"missing pairs")
        d["sets"][ds]=len(qs)
        d["clips"].update({t["clip_id"]:dict(set=ds,source=t.get("original",t.get("url"))) for t in meta["clips"]})
        shots=set()
        for (qid,),q in sorted(qs.items()):
            check(qid not in d["questions"] and q["segment"]in d["clips"],"clip id")
            d["questions"][qid]=dict(set=ds,clip=q["segment"],name=q["text"],time=q["at_ms"])
        for (c,k,l,q),a in sorted(decisions.items()):
            cited=a["cited"].split("|")if a["returned"]else []
            if q in DEMOS and l=="I4" and (c,k)in (("R2-D","one"),("R2-D","K0"),("R2-D","K2"),("R2-geo","K2")):
                shots.update(events[c,e]["frame"] for e in cited)
            d["hits"]["/".join((q,c,k,l))]=[a["state"],a["candidates"],a["name"],json.loads(a["path"]),a["issues"],cited]
        d["evidence"].update({c+"/"+e:obj for (c,e),obj in events.items()})
        d["frames"].update(photos(ds,{obj["frame"]for obj in events.values()},frames,shots,local,saved))
        stats=pairs.read(pairs.DEST/ds,"history.tsv")
        check(len(pairs.unique(stats,"clip","condition","sample"))==SETS[ds][0]*16,"missing history")
        pilot=pairs.read(pairs.DEST/ds,"pilot-history.tsv")
        check(len(pairs.unique(pilot,"clip","condition","sample"))==SETS[ds][0]*2 and
              all(h["condition"]in pairs.METHODS[:2] and h["sample"]=="one" and h["frames"]=="1"for h in pilot),
              "wrong pilot history")
        for h in stats+pilot:
            d["stats"]["/".join(h[k]for k in ("clip","condition","sample"))]=[int(h[k])for k in
                ("frames","boxes","accepted","tracks","edge_count","last_ms")]
    return d


def render(data):
    txt=TEMPLATE.read_text(encoding="utf8")
    check(txt.count("K2_DATA_HERE")==1,"template")
    body=json.dumps(data,sort_keys=True,allow_nan=False,ensure_ascii=False,separators=(",",":"))
    return txt.replace("K2_DATA_HERE",body.replace("<",r"\u003c").replace("&",r"\u0026")).encode()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local",action="store_true",help="verify every cited PNG and create .local/reports/k2-search.html")
    p.add_argument("--save",action="store_true",help="write an absent portable viewer under reproduce/")
    args=p.parse_args()
    check(not(args.local and args.save),"choose one output")
    target=LOCAL if args.local else pairs.DEST/"view.html"
    data=bundle(local=args.local)
    check(len(data["questions"])==140 and len(data["hits"])==8960+1120 and
          all(data["frames"][e["frame"]]["src"]for e in data["evidence"].values())==args.local,"incomplete")
    payload=render(data)
    print(len(data["frames"]),"distinct cited frames,",sum(bool(t["src"]) for t in data["frames"].values()),
          "available here,",len(payload),"bytes")
    write_or_verify(target.parent,{target.name:payload},args.save or args.local)
