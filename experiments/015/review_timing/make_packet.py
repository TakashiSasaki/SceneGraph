"""Blinded human-timing pilot. No judgments are written to the experimental runs."""
import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from origins import (HERE, RUN, ROOT, EXP, OLD, METHODS, CURRENT, LEGACY, blind, origins,
                     require, sha, digest, packed, read, ref)

BASE=HERE/".local/dev8-v1"
PUBLIC=BASE/"blind"
PRIVATE=BASE/"audit"
PROTOCOL="015-time-014-v1"


def page(public):
    original=(EXP/"review.html").read_text(encoding="utf8")
    data=json.dumps(public,ensure_ascii=False,allow_nan=False).replace("<",r"\u003c")
    clock="""
let active=0,started=null,generation=0;
function pauseClock(){
 if(started!==null){active+=performance.now()-started;started=null;}
}
function startClock(){
 if(ready&&!document.hidden&&document.hasFocus()&&started===null)started=performance.now();
}
function times(){
 pauseClock();
 const elapsed_ms=Math.max(0,Math.round(performance.now()-opened));
 const active_ms=Math.min(elapsed_ms,Math.round(active));
 return {elapsed_ms,active_ms,away_ms:elapsed_ms-active_ms};
}
window.addEventListener("blur",pauseClock);
window.addEventListener("focus",startClock);
document.addEventListener("visibilitychange",()=>document.hidden?pauseClock():startClock());
"""
    changes=[
        ('protocol="015-blind-v1"', 'protocol="'+PROTOCOL+'"'),
        ("function show(){",clock+"\nfunction show(){\n const version=++generation;pauseClock();active=0;"),
        ("if(pos!==index)return;", "if(pos!==index||version!==generation)return;"),
        ('ready=true;opened=Date.now();','ready=true;opened=performance.now();startClock();'),
        ("elapsed_ms:Date.now()-opened,note", "...times(),note"),
        ('dirty=true;el("next").click()', '''dirty=true;
 const done=new Set(historyRows.filter(r=>r.reviewer===reviewer).map(r=>r.case_id));
 const next=cases.findIndex((c,i)=>i>pos&&!done.has(c.case_id));
 pos=next>=0?next:Math.max(0,cases.findIndex(c=>!done.has(c.case_id)));
 show();
 if(done.size===cases.length)el("warn").textContent="全件を記録しました。判定履歴を保存してください。"'''),
        ('historyRows.push(...rows);show();','''historyRows.push(...rows);
 const done=new Set(historyRows.filter(r=>r.reviewer===el("reviewer").value.trim()).map(r=>r.case_id));
 pos=Math.max(0,cases.findIndex(c=>!done.has(c.case_id)));show();'''),
        ('"review-"+Date.now()', '"timing-review-"+Date.now()'),
        ("画像で確認できる範囲を判定してください。",
         "審査者IDを先に入力してください。画像が表示されてから記録までの時間と、この画面を離れた時間を保存します。"),
        ("/*ITEMS*/[]",data)]
    for a,b in changes:
        require(original.count(a)==1,"review template changed near "+a[:40])
        original=original.replace(a,b)
    return original.encode("utf8")


def key_for(src,edge,lookup):
    key=blind.case_key(src,edge,lookup)
    for o in ("a","b"):
        x,y,r,b=key[o]["bbox"]
        require(0<=x<r<=1 and 0<=y<b<=1 and key[o]["label"].strip(),"bad bounding box")
    return digest([PROTOCOL,key])[:24],key


def build():
    sources={}
    mappings=defaultdict(list)
    grouped=defaultdict(dict)
    history={}
    counts=defaultdict(Counter)
    for src,(method,lookup,edges,raw) in origins():
        ident=src["id"]
        require(sources.setdefault(ident,src)==src,"image changed")
        tag=method+"/"+ident
        require(tag not in history,"repeated unit")
        history[tag]=raw
        counts[method].update(images=1,outputs=len(edges),empty=int(not edges),
                              missing=int(raw.get("status",{}).get("missing",0)),
                              failed=len(raw.get("failed",[])),issues=len(raw.get("issues",[])))
        for e in edges:
            edge=e["edge"]
            if edge["subject_id"]==edge["object_id"]:
                counts[method]["self"]+=1
                raw.setdefault("excluded",[]).append(e)
                continue
            uid,key=key_for(src,edge,lookup)
            public=dict(case_id=uid,a=key["a"],b=key["b"],predicate=key["predicate"])
            require(grouped[ident].setdefault(uid,public)==public,"case ID collision")
            mappings[uid].append(dict(method=method,image=ident,tag=tag,**e))
    require(len(sources)==8 and all(counts[m]["images"]==8 for m in METHODS),"missing condition")
    rng=random.Random(blind.SEED)
    public,files=[],{}
    order=list(sources)
    rng.shuffle(order)
    for ident in order:
        src=sources[ident]
        im=digest([PROTOCOL,src["sha256"]])[:16]+".jpg"
        body=(ROOT/src["path"]).read_bytes()
        require(digest(body)==src["sha256"] and PUBLIC/im not in files,"image mismatch")
        items=list(grouped[ident].values())
        rng.shuffle(items)
        if items:
            files[PUBLIC/im]=body
        public.extend(dict(image=im,**v) for v in items)
    require(len(public)==len(mappings) and set(mappings)=={v["case_id"] for v in public},"blind coverage")
    for method in METHODS:
        counts[method]["cases"]=sum(any(r["method"]==method for r in refs) for refs in mappings.values())
        counts[method]["exclusive"]=sum({r["method"] for r in refs}=={method} for refs in mappings.values())
    files[PUBLIC/"index.html"]=page(public)
    files[PUBLIC/"cases.json"]=packed(public)+b"\n"
    files[PRIVATE/"mapping.json"]=packed(mappings)+b"\n"
    files[PRIVATE/"origins.json"]=packed(history)+b"\n"
    files[PRIVATE/"images.json"]=packed(sources)+b"\n"
    files[PRIVATE/"checks.json"]=packed([ref(p) for p in [RUN/f for f in
        ("manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl")]+
        [OLD/"analysis_v2.json",OLD/"pairs.jsonl",EXP/"review.html",EXP/"review_human.py",
         HERE/"origins.py",Path(__file__)]])+b"\n"
    summary=dict(protocol=PROTOCOL,seed=blind.SEED,images=len(sources),conditions=counts,
                 predicted=sum(v["outputs"] for v in counts.values()),shown=sum(map(len,mappings.values())),
                 unique=len(public),by_image=sorted(len(v) for v in grouped.values()),
                 multi_method=sum(len({x["method"] for x in refs})>1 for refs in mappings.values()),
                 hashes={p.relative_to(BASE).as_posix():digest(b) for p,b in files.items()})
    files[HERE/"summary.json"]=packed(summary)+b"\n"
    return summary,files


def verify(files,save):
    for p,x in files.items():
        if save and not p.exists():
            p.parent.mkdir(exist_ok=True,parents=True)
            with p.open("xb") as out:
                out.write(x)
        require(p.read_bytes()==x,"different output "+str(p))
    require(set(PUBLIC.iterdir())=={p for p in files if p.parent==PUBLIC},"unexpected public files")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    summary,files=build()
    verify(files,args.save)
    print(summary["predicted"],summary["shown"],summary["unique"],summary["multi_method"],digest(summary))
