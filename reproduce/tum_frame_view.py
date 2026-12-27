"""Compare simultaneous direct graph and standard DINO outputs, without assuming either is correct."""
import argparse
import base64
from collections import Counter
import gzip
import io
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment

import tum_direct as td
from tum_direct import di, audit, check, ev, tsv, unique, write_or_verify
import replay_recognition as replay

TEMPLATE = Path(__file__).with_name("tum-frames.html.in")
SLOT = b"@@FRAME_DATA@@"
GROUPS = ("all","pilot","new","truncated","invalid","empty","nodes","edges","most_repeated")


def iou(a,b):
    x,y,r,s = a
    left,top,right,bottom = b
    inter = max(0,min(r,right)-max(x,left))*max(0,min(s,bottom)-max(y,top))
    return inter/((r-x)*(s-y)+(right-left)*(bottom-top)-inter)


def match(a,b):
    """Maximize pairs with IoU >= .50, then the summed overlap. Labels never select a pair."""
    if not a or not b:
        return []
    matrix = np.array([[iou(p["bbox"],q["bbox"]) for q in b] for p in a])
    score = np.where(matrix>=.5, min(matrix.shape)+1+matrix, 0.0)
    ii,jj = linear_sum_assignment(score,maximize=True)
    return [(int(i),int(j),float(matrix[i,j])) for i,j in zip(ii,jj) if matrix[i,j]>=.5]


def check_nodes(items):
    check(len({o["id"] for o in items})==len(items),"duplicate node ID")
    for o in items:
        x,y,a,b = o["bbox"]
        check(0<=x<a<=1 and 0<=y<b<=1 and o["label"].strip(),"malformed box")


def preview(s):
    path = audit.ROOT/s["path"]
    check(path.resolve()==path==audit.ROOT/".local/data/tum016/K2"/(s["id"]+".png"),"input path")
    if path.is_file():
        data = path.read_bytes()
        check(audit.digest(data)==s["sha256"],"source changed")
        with Image.open(io.BytesIO(data)) as im:
            rgb = im.convert("RGB")
        check(rgb.size==(640,480),"unexpected source dimensions")
        stamp = audit.digest(rgb.tobytes())
        small = rgb.resize((400,300),Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        small.save(buf,"JPEG",quality=75,optimize=True)
        return stamp,base64.b64encode(buf.getvalue()).decode()
    raise ValueError("preview requires a restored frame")


def saved_images(path):
    if not path.is_file():
        return {}
    a,b = TEMPLATE.read_bytes().replace(b"\r\n",b"\n").split(SLOT)
    doc = path.read_bytes().replace(b"\r\n",b"\n")
    check(doc.startswith(a) and doc.endswith(b),"different display template")
    records = json.loads(base64.b64decode(doc[len(a):-len(b)],validate=True))
    saved = {}
    for r in records["frames"]:
        check(r["id"] not in saved and re.fullmatch("[0-9a-f]{64}",r["rgb"]),"frame or pixel hash")
        jpeg = base64.b64decode(r["img"],validate=True)
        with Image.open(io.BytesIO(jpeg)) as im:
            check(im.size==(400,300) and im.format=="JPEG","unexpected thumbnail")
            im.verify()
        saved[r["id"]] = r["rgb"],r["img"]
    return saved


def compress_view(data):
    a,b = TEMPLATE.read_bytes().replace(b"\r\n",b"\n").split(SLOT)
    body = json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    return a+base64.b64encode(body)+b


def boxes(node):
    return [node["id"],node["label"],node["bbox"],node.get("score"),node.get("kind","-")]


def select_frame(s,d,caption,graph,reply,old,photo,corpus):
    uid = s["id"]
    raw = json.loads(reply["raw"])
    text = raw["choices"][0]["message"]["content"]
    check(d["condition"]=="R2-D" and d["id"]==uid and d["sha256"]==s["sha256"]==
          caption["source"]==graph["source"] and d["outcome"]=="ok" and
          reply["attempt"]==graph["attempt"] and audit.digest(text.encode())==graph["body"],
          "different image or response")
    valid = graph["outcome"]=="ok"
    decoded = replay.r.decode(graph["model"],json.loads(text)) if valid else dict(nodes=[],edges=[],issues=[])
    a,b = d["nodes"],decoded["nodes"]
    edges = decoded["edges"]
    check(not valid or (len(b)==graph["nodes"] and len(edges)==graph["edges"] and
                        len(decoded["issues"])==graph["issues"]), "decoded graph mismatch")
    check_nodes(a)
    check_nodes(b)
    pair = match(a,b)
    links = [dict(detector=a[i]["id"],direct=b[j]["id"],iou=value,
                  same_label=int(a[i]["label"].strip().casefold()==b[j]["label"].strip().casefold()))
             for i,j,value in pair]
    file = {"frame":s["frame_id"],"ms":s["t_ms"],"source":s["sha256"],"rgb":photo[0],
            "jpeg":audit.digest(base64.b64decode(photo[1],validate=True)),
            "pilot":int(old),"status":graph["status"],"caption":caption["status"],
            "dino":len(a),"nodes":len(b),"edges":len(edges),"matched":len(pair),
            "named":sum(k["same_label"] for k in links),
            "repeats":corpus[graph["body"]],"body":graph["body"],
            "self_edges":graph["self_edges"],"full_edges":graph["complete_edges"],
            "attempt":graph["attempt"],"caption_id":caption["attempt"],"dino_task":d["task_id"]}
    body = {"id":uid,"d":[boxes(n) for n in a],"v":[boxes(n) for n in b],"links":links,
            "relations":edges,"img":photo[1],**file}
    return file,body


def summary(clip,records,primary):
    for group in GROUPS:
        a = [x for x in records if group=="all" or (group=="pilot" and x["pilot"]) or
             (group=="new" and not x["pilot"]) or (group=="most_repeated" and primary and x["body"]==primary)
             or x["status"]==group]
        def positive(k):
            return sum(x[k]>0 for x in a)
        counts = {k:sum(x[k] for x in a) for k in ("dino","nodes","edges","matched","named")}
        yield dict(clip=clip,sample=group,frames=len(a),sources=len({x["source"] for x in a}),
                   rgb=len({x["rgb"] for x in a}),texts=len({x["body"] for x in a}),
                   dino_frames=positive("dino"),node_frames=positive("nodes"),
                   edge_frames=positive("edges"),common_frames=positive("matched"),**counts)


def compare(model,clip,inputs,history,predictions,pixels,save):
    folder = td.where(model,clip)
    methods = td.conditions(model)
    tasks, records = ev.block(folder, False)
    td.check_complete(model,[clip],tasks,inputs)
    replies = unique(records,"task")
    calls = list(di.material(tasks,records,clip,folder,True))
    series = unique(calls,"unit","condition")
    corpus = Counter(r["body"] for r in calls if r["condition"]==methods[1])
    # Stable tie-breaking, independent of filesystem order.
    head = min(corpus,key=lambda tag:(-corpus[tag],tag))
    if corpus[head]==1:
        head = ""
    saved = {} if pixels else saved_images(folder/"compare.html")
    table = []
    render = []
    nodes = []
    for s in inputs:
        if s["clip_id"]!=clip:
            continue
        uid = s["id"]
        caption,graph = [series[uid,k] for k in methods]
        old = (s["sha256"],methods[1]) in history
        photo = preview(s) if pixels else saved[uid]
        raw = replies[graph["task"],]
        if pixels:
            for k in methods:
                v = replies[k+"/"+uid,]
                audit.verify_pixels(s,v["request"],v["payload"])
        row,view = select_frame(s,predictions[uid,],caption,graph,raw,old,photo,corpus)
        table.append(row)
        render.append(view)
        for side in ("d","v"):
            for ident,label,rect,score,kind in view[side]:
                source,target = ("detector","direct") if side=="d" else ("direct","detector")
                link = next((x for x in view["links"] if x[source]==ident),None)
                nodes.append(dict(frame=row["frame"],ms=row["ms"],condition="R2-D" if side=="d" else methods[1],
                                  node=ident, label=label, kind=kind,x1=rect[0],y1=rect[1],x2=rect[2],y2=rect[3],
                                  partner=link[target] if link else "-",iou=link["iou"] if link else "-",
                                  same_label=link["same_label"] if link else "-",graph_attempt=row["attempt"]))
    check(len(table)==td.CLIPS[clip] and sum(x["pilot"] for x in table)==1 and
          (pixels or len(saved)==len(table)),"truncated frame table")
    check(len(nodes)==sum(r["dino"]+r["nodes"] for r in table) and
          sum(r["matched"] for r in table)*2==sum(x["partner"]!="-" for x in nodes),"missing nodes")
    info = list(summary(clip,table,head))
    page = compress_view(dict(clip=clip,model=model,frames=render,common=head))
    write_or_verify(folder,{"compare.html":page, "compared.tsv":tsv(table), "boxes.tsv.gz":tsv(nodes),
                            "overview.tsv":tsv(info)},save)
    print(clip,len(table),"frames",len(nodes),"nodes",info[0]["matched"],"paired",len(page),"bytes")
    return info


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=["Q","G"])
    p.add_argument("--through",type=int,choices=range(1,7),required=True)
    p.add_argument("--write",action="store_true")
    p.add_argument("--pixels",action="store_true",help="verify PNG, payload, RGB and reduced JPEG")
    opt = p.parse_args()
    items,_,_ = td.inputs()
    history = td.prior()
    with gzip.open(td.DETECTOR/"predictions.jsonl.gz","rb") as f:
        detections = unique((r for r in map(json.loads,f) if r["condition"]=="R2-D"),"id")
    combined = []
    for clip in td.indices(opt.through):
        combined += compare(opt.model,clip,items,history,detections,opt.pixels,opt.write)
    folder = td.BASE/opt.model/("through-"+str(opt.through))
    write_or_verify(folder,{"alignment.tsv":tsv(combined)},opt.write)


if __name__=="__main__":
    main()
