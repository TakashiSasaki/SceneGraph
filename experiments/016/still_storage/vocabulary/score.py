"""Recheck registered DINO output, compose extended graphs, and compare on the same stills."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch

import detect as a
from detect import ROOT, HERE, sha, digest, packed, require, save_or_check, read
import relations as h
sys.path.insert(0,str(HERE.parent))
import compare as c
import metric as m
from base_runs import ALL
from isolation.replay import check_query
sys.path.insert(0,str(HERE.parent/"coverage"))
import bounds as limit

OUT=HERE/"reports/comparison"


def original():
    originals,costs=c.load_base("detector")
    source={(g["id"],g["condition"]):g for g in originals}
    ledgers={x["key"]:x for x in c.unpack(HERE.parent/"baseline/detector/receipts.jsonl.gz")}
    roots={p.name:p for p in ALL}
    for i in sorted({g["id"] for g in originals}):
        first=source[i,"R2-D"]
        raw=[]
        for j,key in enumerate(first["receipts"][:5]):
            entry=ledgers[key]
            root=roots[entry["run"]]
            path=(root/entry["path"]).resolve()
            require(path.is_relative_to(root.resolve()) and sha(path)==entry["result"] and
                    sha(path.with_name("raw.npz"))==entry["response"],"changed base evidence")
            answer=read(path)["result"]
            check_query(entry["task"],dict(query=a.r.VOCAB[j],image_sha256=first["image"]),
                        answer,path.with_name("raw.npz"),(answer["width"],answer["height"]))
            raw.append(answer)
        for t in a.CUTS:
            control=source[i,"R2-D" if t==.30 else "R2-low"]
            other=source[i,"R2-geo" if t==.30 else "R2-geo-low"]
            nodes,_=a.r.detector_nodes(raw,threshold=t)
            require(len(raw)==5 and control["outcome"]==other["outcome"]=="ok" and
                    nodes==control["nodes"]==other["nodes"] and not control["edges"] and
                    a.r.geometry(nodes)==other["edges"],"base reconstruction "+i)
    return source,costs


def compose(u,g,results):
    keys=u["additional"]
    calls=[results[k] for k in keys if k in results]
    status="ok" if len(keys)==len(calls) else "upstream_failed"
    require(all(x["image_sha256"]==g["image"] for x in calls),"foreign response")
    nodes=h.fuse(g["nodes"],calls,u["mode"],u["threshold"],a.r) if status=="ok" else []
    if u["rule"]=="geo":
        edges,trace=a.r.geometry(nodes),{}
    else:
        edges,trace=h.spatial(nodes)
        require(not m.cyclic({(x["subject_id"],x["predicate"],x["object_id"]) for x in edges}),"cycle")
    return dict(id=g["id"],condition=u["condition"],image=g["image"],outcome=status,nodes=nodes,
                edges=edges,receipts=g["receipts"]+keys),trace


def pairs():
    out=[]
    for t in a.CUTS:
        for rule in a.RULES:
            for x,y in (("base","group"),("base","one"),("base","fixed"),("group","one"),("one","fixed")):
                out.append((a.arm(x,t,rule),a.arm(y,t,rule)))
        for mode in a.MODES:
            out.append((a.arm(mode,t,"geo"),a.arm(mode,t,"relations")))
    for mode in a.MODES:
        for rule in a.RULES:
            out.append((a.arm(mode,.30,rule),a.arm(mode,.20,rule)))
    return out


def term_table(graphs,results,refs):
    counts={}
    labels={w:m.category(dict(label=w)) for w in a.WORDS}
    require(None not in labels.values() and len(set(labels.values()))==14,"vocabulary mapping")
    for g,score in zip(graphs,results,strict=True):
        ref=refs[g["id"]]
        require(g["id"]==ref["id"]==score["id"] and g["condition"]==score["condition"],"image drift")
        for word,label in labels.items():
            key=(ref["medium"],g["condition"],word)
            stats=counts.setdefault(key,Counter())
            pred=sum(m.category(n)==label for n in g["nodes"])
            gt=[r for r in score["objects"] if r["category"]==label]
            hit=sum(bool(r["typed"]) for r in gt)
            require(hit<=min(pred,len(gt)),"duplicate count")
            stats.update(images=1,ok=int(g["outcome"]=="ok"),predictions=pred,targets=len(gt),
                         matched=hit,emitted_images=int(pred>0),positive_images=int(bool(gt)),
                         unmatched=pred-hit,missed=len(gt)-hit)
    return [dict(medium=m,condition=k,word=w,**x) for (m,k,w),x in sorted(counts.items())]


def run(save):
    cfg,jobs,units=a.setup()
    with patch.object(a.b,"MEDIA",ROOT):
        predictions,states,receipts=a.audit.audit(a.RUN,cfg,jobs,True)
    used={q["task"]:q for q in receipts if q["selected"]}
    require(len(used)==len(jobs) and all(q["outcome"]==states[q["task"]] for q in used.values()),"attempts")
    for job in jobs:
        k=job["task_id"]
        if k in predictions:
            raw=predictions[k]
            path=a.RUN/used[k]["path"]
            check_query(k,dict(query=job["query"],image_sha256=job["image"]),raw,
                        path.with_name("raw.npz"),(raw["width"],raw["height"]))
    source,budget=original()
    graphs,costs,traces=[],{},[]
    for u in units:
        i,k,base=u["id"],u["condition"],u["base"]
        graph,trace=compose(u,source[i,base],predictions)
        graphs.append(graph)
        costs[i,k]=dict(budget[i,base])
        costs[i,k].update({t["attempt"]:t["seconds"] for t in receipts if t["task"] in u["additional"]})
        if trace:
            traces.append(dict(id=i,condition=k,trace=trace))
    names=sorted({g["condition"] for g in graphs})
    require(len(names)==16 and len(graphs)==len(costs)==384,"wrong panel")
    title="DINOの語彙を広げた開発24枚の診断"
    note=("base は元の50語。group は追加14語を7語ずつ、one は単語別、fixed は単語別で名前を指定語に固定した。"
          "geo は中心点での包含、relations は支持・隣接・部品などの追加規則。"
          "名前は参照範囲から事後に選んだ。未知の物品を見つける一般性能には換算できない。")
    c.evaluate(graphs,costs,names,pairs(),OUT,title,note,save)
    refs,qs=c.refs()
    details=c.unpack(OUT/"details.jsonl.gz")
    ceilings=[]
    for g,s in zip(graphs,details,strict=True):
        i=g["id"]
        ceilings.extend(limit.measure(g,refs[i],[q for q in qs if q["image"]==i],s,.5))
    require(len(ceilings)==16*(4*24+10+2+230),"lost ceilings")
    table=term_table(graphs,details,refs)
    calls=Counter(x["outcome"] for x in receipts)
    files={"graphs.jsonl.gz":a.audit.compress(graphs),"trace.jsonl.gz":a.audit.compress(traces),
           "attempts.jsonl.gz":a.audit.compress(receipts),"terms.tsv":c.as_tsv(table),
           "bounds.tsv":c.as_tsv(list(limit.totals(ceilings))),
           "ceilings.jsonl.gz":a.audit.compress(ceilings)}
    files["bounds.tsv"]=files["bounds.tsv"].replace(b"detector_missing_word",b"original_missing_word")
    proof=dict(graphs=digest(graphs),scores=sha(OUT/"receipt.json"),outputs=len(graphs),attempts=calls,
               seconds=sum(x["seconds"] for x in receipts),config=digest(cfg),code=sha(Path(__file__)),
               bounds=sha(Path(limit.__file__)),files={k:digest(v) for k,v in files.items()})
    files["evidence.json"]=packed(proof)+b"\n"
    for name,data in files.items():
        save_or_check(OUT/name,data,save)
    print("detector",calls,round(proof["seconds"],2),digest(proof))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    run(parser.parse_args().save)
