"""Extend the same still-image comparison with all verified choices and their input candidates."""
import argparse
from collections import defaultdict
from pathlib import Path
import json

import still_refine as m
import still_view as base
from tum_lookup import check,unique,write_or_verify

FLOW=Path(__file__).with_name("refine-view.js")
LABELS={"R3-Q":"DINO → Qwen","R3-G":"DINO → Gemma",
        "R4-Q":"Qwen＋DINO → Qwen","R4-G":"Gemma＋DINO → Gemma",
        "R6-noD-Q":"両モデル → Qwen","R6-noD-G":"両モデル → Gemma",
        "R6-withD-Q":"両モデル＋DINO → Qwen","R6-withD-G":"両モデル＋DINO → Gemma"}
VIEW=m.DEST/"view.html"
LOCAL=m.s.ROOT/".local/reports/public-refined.html"


def bundle(include):
    payload=base.media(include)
    base.load_group(payload,base.DATA/"detectors",m.DINO)
    base.load_group(payload,base.DATA/"direct",m.DIRECT)
    base.load_group(payload,m.DEST,m.NEW)
    check(len(payload["summary"])==23,"wrong method count")
    flow=unique(base.table(m.DEST,"flow.tsv"),"condition","photo")
    pools=defaultdict(list)
    for x in base.table(m.DEST,"candidates.tsv.gz"):
        pools[x["condition"],x["photo"]].append(x)
    conflicts=defaultdict(list)
    queries=defaultdict(dict)
    for row in base.table(m.DEST,"parent-cases.tsv"):
        conflicts[row["condition"],row["photo"]].append([row[k]for k in ("node","label","options","parents")])
    for row in base.table(m.DEST,"parent-queries.tsv"):
        if row["affected"]=="1":
            queries[row["condition"],row["photo"]][row["question"]]={k:row[k]for k in (
                "case","returned_a","returned_b","top1_a","top1_b","order_changed","top_b")}
    for k in m.NEW:
        for photo,rec in payload["cases"][k].items():
            key=k,photo
            row=flow.pop(key)
            proposals=pools.pop(key,[])
            check(row["status"]==rec["state"] and len(proposals)==(0 if row["offered"]=="-"else int(row["offered"])),
                  "candidate count")
            accepted=unique([x for x in proposals if x["kept"]=="1"],"node")
            check({(n,)for n in rec["nodes"]}==set(accepted) and
                  all(json.loads(accepted[n,]["bbox"])==args[2:] for n,args in rec["nodes"].items()),
                  "retained geometry")
            disputes=conflicts.pop(key,[])
            diagnostics=queries.pop(key,{})
            check(all(n in rec["nodes"] for n,*_ in disputes)and (disputes or not diagnostics)
                  and diagnostics.keys()<=rec["questions"].keys(),"unlinked disputed parent")
            rec.update(disputes=disputes,diagnostics=diagnostics,review=row,candidates=[{k:x[k]for k in ("node","origin","before","after","kept","renamed")}
                                              for x in proposals])
    check(not flow and not pools and not queries and not conflicts,"extra records")
    return payload


def render(include=False):
    doc=base.TEMPLATE.read_text(encoding="utf8")
    data=bundle(include)
    edits=[
        ("R1 と R2 は物体の検索 I4", "R1、R2、R3、R4、R6 は物体の検索 I4"),
        ('$("right").replaceChildren();setup();update()', '$("right").replaceChildren();setup();$("right").value="R2-full-tile";update()'),
        ("<h1>検出できた物は、何位に出たか</h1>","<h1>候補を選び直すと、探す物は残るか</h1>"),
        ('/public-stills" target=', '/public-stills/refine" target='),
        ('const book=',"Object.assign(nick,"+json.dumps(LABELS,ensure_ascii=False)+");\nconst book="),
        ('$("left").value="R2-D";$("right").value="R2-full-tile";','$("left").value="R2-D";$("right").value="R3-G";'),
        ('"../../../"+p.path','"../../../../"+p.path'),
        ('<button id="swap">','<button id="desk">机が候補から消えた例</button><button id="emptydesk">机がない例</button><button id="swap">'),
        ('$("file").onchange=', 'for(const [key,photo]of [["desk","6261fb5e6bc208be"],["emptydesk","8da3d7c3edb36065"]])$(key).onclick=()=>{'
            '$("left").replaceChildren();$("right").replaceChildren();setup();$("right").value="R3-Q";'
            'selected="still_"+photo+"-q04";$("scope").value=Q[selected].case;update()};\n$("file").onchange='),
        (' wrap.append(note,img,svg);', ' for(const [key,label]of x.frame.disputes||[])shape(svg,x.frame.nodes[key].slice(2),'
            '"#e73290",3,"2 4",key+" "+label+" 親が競合");\n wrap.append(note,img,svg);'),
        ('function result(k,id){',FLOW.read_text(encoding="utf8")+"\nfunction result(k,id){"),
        (' picture(x,id,pane);',' picture(x,id,pane);\n flowView(fr,pane);'),
        ('"出力　"+fr.raw','"出力　"+(fr.raw||"前段の失敗で未実行")'),
        ("@@DATA@@",m.s.packed(data).decode().replace("<","\\u003c"))]
    for old,new in edits:
        check(doc.count(old)==1,"unexpected comparison template "+old)
        doc=doc.replace(old,new)
    return doc.encode()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local",action="store_true")
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    check(not(args.local and args.save),"choose one output")
    dest=LOCAL if args.local else VIEW
    write_or_verify(dest.parent,{dest.name:render(args.local)},args.save or args.local)
