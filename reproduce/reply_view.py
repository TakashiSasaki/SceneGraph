"""Offline 016 graph comparison. Only explicitly verified local media are attached."""
import argparse
import csv
from pathlib import Path
import gzip
import json
import os

import graph_pairs as gp
from reply_evidence import COST,ROOT
from restore import sha
from tum_lookup import check,read_rows,unique,write_or_verify

TEMPLATE=ROOT/"reproduce/graph-compare.html"
LOCAL=ROOT/".local/reports/graphs-016.html"
TITLES={"book-common-v1":"本棚","box-anchor-v1":"箱の動画・8枚","ego-pilot-v1":"手元の動画・代表コマ",
        "extra-views-v1":"合成3D・別の視点","household-common-v1":"日用品","nested-v1":"多段収納",
        "public-v1":"公開静止画","rack-common-v1":"ラック","render-pilot-v1":"合成3D・先行",
        "render-v1":"合成3D・全体","scene-v1":"公開動画から36枚","storage-v1":"収納・54枚",
        "synthetic-pilot-v1":"合成図・8枚","tum-pilot-v1":"机・戸棚の動画"}
METHODS=(*gp.SINGLE,*gp.REFINE)


def tab(name):
    p=COST/name
    with (gzip.open(p,"rt",encoding="utf8",newline="") if name.endswith(".gz")else
          p.open(encoding="utf8",newline=""))as f:
        return list(csv.DictReader(f,delimiter="\t"))


def media(photos,require_all):
    result={}
    extra=ROOT/".local/data/independent016/samples"
    samples={}
    for r in photos:
        p=ROOT/r["path"]
        check(p.is_relative_to(ROOT) and p==p.resolve() and p.suffix in (".jpg",".png"),"unsafe media location")
        if not p.exists() and r["package"]=="source-videos" and extra.is_dir():
            if not samples:
                for file in extra.glob("*.png"):
                    check(file==file.resolve(),"redirected scene image")
                    samples[sha(file)]=file
            p=samples.get(r["source"],p)
        if not p.exists():
            check(not require_all,"missing image "+r["path"])
            continue
        check(sha(p)==r["source"],"unverified media "+r["path"])
        result[r["source"]]=Path(os.path.relpath(p,LOCAL.parent)).as_posix()
    return result


def bundle(local=False,require_all=False):
    photos=tab("photos.tsv")
    check(len(unique(photos,"source"))==424 and {r["run"]for r in photos}==set(TITLES),"photo index")
    paths=media(photos,require_all)if local else {}
    calls=unique(tab("calls.tsv.gz"),"run","task")
    details=unique(tab("outputs.tsv.gz"),"run","unit","condition")
    preds=unique(read_rows(COST,"graphs"),"run_id","task_id")
    packed=[]
    for p in photos:
        name=p["run"]
        uid=p["unit"]
        full=(name,uid,gp.REFINE[0]) in details
        graphs={}
        timings={}
        for c in METHODS if full else gp.SINGLE:
            row=details[name,uid,c]
            z=preds[name,c+"/"+uid]
            check(z["frame_id"]==p["frame"]==row["frame"] and z["t_ms"]==int(p["ms"]) and
                  z["sha256"]==p["source"]==row["source"] and row["complete_panel"]==str(int(full)) and
                  all(str(v)==row[k] for k,v in gp.features(z,row["kind"]).items()),"inconsistent graph")
            graphs[c]=[row["kind"],z["outcome"],z["nodes"],z["edges"]]
        for c in ("R0-Q","R0-G",*graphs):
            k=name,c+"/"+uid
            if c in ("R0-Q","R0-G") or graphs[c][0]=="reply":
                row=calls[k]
                check(row["source"]==p["source"],"wrong timing")
                timings[c]=[row["outcome"],int(row["tokens"]),int(row["call_us"]),row["attempt"]]
        packed.append(dict(run=name,unit=uid,source=p["source"],pkg=p["package"],path=p["path"],
                      ms=int(p["ms"]),frame=p["frame"],file=paths.get(p["source"],""),g=graphs,t=timings))
    check(len(preds)==len(details)==sum(len(r["g"])for r in packed)==4232,"not all graphs")
    check(sum(len(r["t"])for r in packed)==len([v for v in calls.values()if v["mode"]!="repeat"]),"timing coverage")
    return dict(cases=packed,methods=METHODS,titles=TITLES,media=len(paths))


def html(data):
    text=TEMPLATE.read_text(encoding="utf8")
    check(text.count("<!--DATA-->")==1,"template")
    value=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    safe=value.replace("&","\\u0026").replace("<","\\u003c").replace(">","\\u003e")
    return text.replace("<!--DATA-->",safe).encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--local",action="store_true")
    parser.add_argument("--require-all",action="store_true")
    opts=parser.parse_args()
    check(not(opts.save and opts.local)and not(opts.require_all and not opts.local),"choose output")
    data=bundle(opts.local,opts.require_all)
    out=LOCAL if opts.local else COST/"view.html"
    if opts.local and data["media"]<len(data["cases"]):
        from hashlib import sha256
        names="\n".join(r["file"]for r in data["cases"])
        out=LOCAL.with_name("graphs-016-"+sha256(names.encode()).hexdigest()[:12]+".html")
    write_or_verify(out.parent,{out.name:html(data)},opts.save or opts.local)
    print(data["media"],"linked verified photos of",len(data["cases"]),out)
