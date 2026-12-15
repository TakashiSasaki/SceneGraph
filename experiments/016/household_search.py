"""Japanese catalog lookup on local household images. Freeze candidates before opening any reference."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import re
import unicodedata
from household_run import HERE,ROOT,INPUT,PRODUCTS,PROMPTS,name,plan,require,sha,packed,digest,read,write,stream_rows

# Public catalog order, independent of which items occur in the three clips.
CATALOG=[
("コーヒー缶","珈琲の缶","can"),("クラッカーの箱","クラッカーの紙箱","box"),
("砂糖の箱","シュガーの箱","box"),("トマトスープの缶","トマトのスープ缶","can"),
("マスタードのボトル","からしの容器","bottle"),("ツナ缶","まぐろの缶詰","can"),
("プリンの箱","プディングの箱","box"),("ゼリーの箱","ゼラチンの箱","box"),
("肉の缶詰","肉の缶","can"),("バナナ","ばなな","banana"),("ピッチャー","水差し","pitcher"),
("漂白剤のボトル","漂白用洗剤","bottle"),("ボウル","鉢","bowl"),("マグカップ","マグ","mug"),
("電動ドリル","電気ドリル","drill"),("木のブロック","木片","block"),("はさみ","ハサミ","scissors"),
("マーカーペン","マーカー","marker"),("大型クランプ","大きなクランプ","clamp"),
("特大クランプ","特に大きいクランプ","clamp"),("発泡材のブロック","発泡れんが","brick")]
NAMES={jp:(p,k) for (a,b,k),p in zip(CATALOG,PRODUCTS,strict=True) for jp in [a,b]}
MODES=("category","product","prefer","adjacent")
START="どの映像で、"
END="が写っていますか？"


def spec():
    return {"questions":[{"id":i,"text":START+a+END,"alternate":START+b+END}
                         for i,(a,b,k) in enumerate(CATALOG,1)],
            "modes":list(MODES),"order":"rank within each independent video and across videos without clock comparison",
            "program":sha(Path(__file__)),"catalog":sha(HERE/"household_run.py")}


def normalize(text):
    return " ".join(re.findall("[a-z0-9]+",unicodedata.normalize("NFKC",text).casefold()))


def contains(s,t):
    return " "+t+" " in " "+s+" "


def overlap(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0]))
    h=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-w*h)


def find(text,mode,rows):
    require(text.startswith(START) and text.endswith(END) and mode in MODES,"unsupported question")
    product,kind=NAMES[text[len(START):-len(END)]]
    hits=[]
    for r in rows:
        for n in r["nodes"]:
            title=normalize(n["label"])
            observed=normalize(n["label"]+" "+n.get("text",""))
            specific=contains(observed,product) and not (product=="large clamp" and contains(observed,"extra large clamp"))
            broad=contains(title,kind) or any(contains(title,p) and k==kind
                for p,(_,_,k) in zip(PRODUCTS,CATALOG))
            if (mode=="category" and not broad) or (mode=="product" and not specific) or not (broad or specific):
                continue
            hits.append(dict(frame=r["frame_id"],clip=r["clip_id"],time=r["t_ms"],key=n["id"],box=n["bbox"],
                  rank_score=n.get("score") or 0.,label=n["label"],text=n.get("text",""),
                  specific=specific,source=r["source_ref"]))
    if mode=="adjacent":
        # Two immediately adjacent source frames are ~33 ms apart. Never bridge long edit gaps.
        hits=[a for a in hits if any(a["clip"]==b["clip"] and 0<abs(a["time"]-b["time"])<=34 and
                a["specific"]==b["specific"] and overlap(a["box"],b["box"])>=.5 for b in hits)]
    prefer=mode!="category"
    return sorted(hits,key=lambda a:(-int(a["specific"] and prefer),-a["rank_score"],a["frame"],a["key"]))


def read_frames(group,c):
    rows,cfg=plan(group)
    folder=HERE/"runs"/name(group)
    require(read(folder/"sampling.json")==cfg,"sampling drift")
    meta=read(folder/"manifest.json")
    require(digest(meta["config"])==meta["config_sha256"] and meta["config"]["queries"]==cfg["queries"]
            and meta["config"]["sources"]==rows and c in cfg["conditions"],"wrong corpus")
    inputs={x["id"]:x for x in rows}
    artifacts={x["path"]:x for x in stream_rows(folder/"artifacts.jsonl")}
    results=[]
    for x in stream_rows(folder/"predictions.jsonl"):
        if x["condition"]!=c:
            continue
        row=inputs.pop(x["id"])
        require(all(row[k]==x[k] for k in ("sha256","clip_id","frame_id","t_ms")),"wrong frame")
        if x["source_ref"]:
            artifact=artifacts[x["source_ref"]]
            path=folder/artifact["path"]
            require(path.resolve().is_relative_to(folder.resolve()) and sha(path)==artifact["sha256"] and
                    artifact["task_id"]==x["task_id"],"broken evidence")
            data=read(path)
            require(x["outcome"]==data["outcome"] and (data["result"] or {}).get("nodes",[])==x["nodes"],"changed predictions")
        require(x["outcome"]=="ok" or not x["nodes"],"failed nonempty output")
        results.append(x)
    require(not inputs,"unfinished frame set")
    return results


def preserve(path,blob):
    if not path.exists():
        write(path,blob)
    require(path.read_bytes()==blob,"already frozen with other data")


def execute(stem,groups,conditions,score):
    base=HERE/".local"/stem
    protocol=spec()
    require(read(HERE/"measurements/household-questions.json")==protocol,"question version")
    outputs=[]
    status={}
    for g in groups:
        for c in conditions:
            rows=read_frames(g,c)
            status[g+"/"+c]=Counter(r["outcome"] for r in rows)
            for q in protocol["questions"]:
                for mode in MODES:
                    result=find(q["text"],mode,rows)
                    require(result==find(q["alternate"],mode,rows),"alias mismatch")
                    outputs.append(dict(group=g,condition=c,query=q["id"],mode=mode,hits=result))
    path=base/"rankings.jsonl"
    blob=b"".join(packed(r)+b"\n" for r in outputs)
    seal=dict(spec=digest(protocol),groups=groups,conditions=conditions,rankings=digest(blob),status=status)
    if not score:
        preserve(path,blob)
        preserve(base/"complete.json",packed(seal)+b"\n")
        print("Frozen",len(outputs),seal["rankings"])
        return
    require(read(base/"complete.json")==seal and path.read_bytes()==blob,"unfrozen rankings")
    keyfile=INPUT.with_name("truth.jsonl")
    truth={r["frame_id"]:r for r in stream_rows(keyfile)}
    inputs=list(stream_rows(INPUT))
    require(len(inputs)==len(truth)==24 and all(truth[r["frame_id"]]["sha256"]==r["sha256"] for r in inputs),
            "wrong answer key")
    details=[]
    summary=defaultdict(Counter)
    for result in outputs:
        q=result["query"]
        targets={fid:[o for o in t["objects"] if o["obj_id"]==q and o["pixels"]>0] for fid,t in truth.items()}
        present={truth[k]["clip_id"] for k,v in targets.items() if v}
        top=result["hits"][:3]
        def match(h):
            return any(overlap(o["bbox"],h["box"])>=.5 for o in targets[h["frame"]])
        record=dict(q=q,annotated=sorted(present),proposals=len(result["hits"]),
            top1=any(map(match,top[:1])),top3=any(map(match,top)),individual=[])
        group="/".join(result[k] for k in ("group","condition","mode"))
        by=summary[group]
        if present:
            by["positive_queries"]+=1
            for k in ("top1","top3"):
                by[k]+=int(record[k])
        else:
            by["no_annotation"]+=1
            by["unverified_proposals"]+=int(bool(result["hits"]))
        for clip in sorted(present):
            available=[h for h in result["hits"] if h["clip"]==clip]
            latest=max(truth[k]["t_ms"] for k,v in targets.items() if v and truth[k]["clip_id"]==clip)
            # Answer separately within each clock. No absolute time synchronization.
            last=max(available,key=lambda h:h["time"],default=None)
            exact=bool(last and match(last) and last["time"]==latest)
            any_view=any(map(match,available))
            record["individual"].append(dict(clip=clip,any_view=any_view,last_reference=latest,
                                  last=last,correct_last=exact))
            by["positive_product_clips"]+=1
            by["any_view"]+=int(any_view)
            by["last"]+=int(exact)
        details.append(dict(method=group,**record))
    preserve(base/"assessment.jsonl",b"".join(packed(r)+b"\n" for r in details))
    report=dict(seal=seal,answers=sha(keyfile),scores=summary,details=sha(base/"assessment.jsonl"),
                note="Selected development photos only. Times are relative. No physical absence judgments.")
    preserve(HERE/"measurements"/(stem+".json"),packed(report)+b"\n")
    for k,s in summary.items():
        if "R2-D/" in k or len(conditions)==1:
            print(k,s["top1"],s["top3"],s["positive_queries"],s["last"],s["positive_product_clips"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["register","rank","score"])
    p.add_argument("--groups",nargs="+",choices=PROMPTS,default=list(PROMPTS))
    p.add_argument("--conditions",nargs="+",default=["R2-D","R2-low","R2-cap12"])
    p.add_argument("--name",default="household-search-d-v1")
    a=p.parse_args()
    if a.step=="register":
        preserve(HERE/"measurements/household-questions.json",packed(spec())+b"\n")
    else:
        require(re.fullmatch("household-search-[A-Za-z0-9-]+",a.name) and len(a.groups)==len(set(a.groups))
                and len(a.conditions)==len(set(a.conditions)),"invalid settings")
        execute(a.name,a.groups,a.conditions,a.step=="score")
