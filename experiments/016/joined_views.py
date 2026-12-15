"""Counterfactual upper bounds using true persistent IDs within one unchanged arrangement.
Never use the hidden inventory as evidence. A relation requires both ends in at least one shot.
"""
from collections import Counter,defaultdict
from pathlib import Path
import copy
from render_search import require,read,QUERIES,DATA,HERE,SETS,reference,stream_rows,stored,sha,packed
from render_ceiling import synthesize
from find_history import locate,trace

MODES=("original","joined","specific","extra","extra_specific")


def capture(clip):
    frames=reference(clip)
    for fid,r in frames.items():
        key=fid.replace(":","_")
        row=read(DATA/(key+".receipt.json"))
        r["pixels"]={s["id"]:s["pixels"] for s in row["visible"]}
    for folder in ("overhead-v1","second-pass-v1"):
        parent=DATA.parent/folder
        require(sha(parent/"receipts.jsonl")==read(parent/"complete.json")["receipts"],"changed source")
        for row in stream_rows(parent/"receipts.jsonl"):
            if row["clip_id"]!=clip:
                continue
            key=parent/(row["id"]+".json")
            require(sha(key)==row["spec"],"changed shot")
            spec=read(key)
            f=row["frame_id"]
            require(f not in frames,"duplicate frame")
            frames[f]=dict(time=row["t_ms"],inv={n["id"]:n for n in spec["inventory"]},
                    boxes={n["id"]:n["bbox"] for n in row["visible"] if n["pixels"]},size=spec["size"],
                    pixels={n["id"]:n["pixels"] for n in row["visible"]})
    return frames


def combine(scenes,maps,refs,specific):
    scenes=sorted(scenes,key=lambda s:s["t_ms"])
    ids={s["clip_id"] for s in scenes}
    times={s["t_ms"]//60000 for s in scenes}
    require(len(ids)==len(times)==1,"mixed locations or phases")
    anchor=scenes[-1]
    merged=copy.deepcopy(anchor)
    merged.update(nodes={},links=defaultdict(list))
    evidence=defaultdict(list)
    edges=defaultdict(list)
    inv=refs[anchor["frame_id"]]["inv"]
    for s in scenes:
        fid=s["frame_id"]
        require(inv==refs[fid]["inv"],"state changed")
        names=maps[fid]
        for nid,n in s["nodes"].items():
            oid=names[nid]
            require(oid in refs[fid]["boxes"],"unseen node")
            evidence[oid].append([s["t_ms"],fid])
            node=dict(n,id=oid)
            if specific and node["category"]=="desk" and inv[oid]["name"]=="サイドテーブル":
                node["category"]="side_table"
            merged["nodes"][oid]=node
        for child,links in s["links"].items():
            for rel,parent in links:
                c,p=names[child],names[parent]
                require(c in refs[fid]["boxes"] and p in refs[fid]["boxes"],"missing endpoint")
                if [rel,p] not in merged["links"][c]:
                    merged["links"][c].append([rel,p])
                edges[c].append([fid,rel,p])
    require(all(not trace(merged,k)[1] for k in merged["nodes"]),"conflicting graph")
    return merged,evidence,edges


def evaluate(q,truth,mode,ctx):
    refs,scenes,maps=ctx
    task=truth["task"]
    query_time=q["at_ms"]
    phase=query_time//60000
    extra=mode.startswith("extra")
    sets=task in ("direct","recursive")
    if extra:
        require(sets,"use additional scans only in the later content survey")
    cutoff=(max(s["t_ms"] for s in scenes if s["t_ms"]//60000==phase) if extra else query_time)
    groups=defaultdict(list)
    for s in scenes:
        t=s["t_ms"]
        if t>cutoff or (t%60000>700 and not extra):
            continue
        if t//60000!=phase and task!="last":
            continue
        groups[t if mode=="original" else t//60000].append(s)
    require(groups,"missing views")
    records=[]
    for k,views in sorted(groups.items(),reverse=not sets):
        merged,ev,edges=combine(views,maps,refs,mode in ("specific","extra_specific"))
        result=locate([merged],q["text"],cutoff,4)
        if not result["ranked"]:
            continue
        candidates=result["ranked"]
        if sets:
            scope=truth["scope"]
            keys=[i for row in candidates for i in (row["members"] if task=="direct" else [row["node"]])]
            scoped=all(scope in [n["id"] for n in (x["path"] if task=="direct" else x["path"][:-1])]
                       for x in candidates)
            exact=scoped and len(keys)==len(set(keys))==truth["count"] and set(keys)=={p["item"] for p in truth["paths"]}
            records.append(dict(items=keys,correct_scope=scoped,exact=exact,views=[v["frame_id"] for v in views],
                        sources={c:edges[c] for c in sorted(set(keys))}))
        else:
            for row in candidates:
                oid=row["node"]
                expected=next((p for p in truth["paths"] if p["item"]==oid),None)
                if task=="last":
                    expected=next((p for p in truth["history"] if p["item"]==oid and
                                   p["phase"]==ev[oid][-1][0]//60000),None)
                path=[n["id"] for n in row["path"]]
                rels=[n["relation"] for n in row["path"][1:]]
                when,fid=ev[oid][-1]
                latest=max((r["time"] for r in refs.values() if r["time"]<=query_time and
                        r["time"]%60000<=700 and oid in r["boxes"]),default=None)
                exact=bool(expected and expected["path"]==path and expected["edges"]==rels
                           and (task!="last" or when==latest))
                records.append(dict(item=oid,frame=fid,when=when,exact=exact,path=path,
                    edge_sources=[edges[i] for i in path[1:]]))
    return dict(query_id=q["query_id"],text=q["text"],task=task,method=mode,question_time=query_time,
         evaluated_at=cutoff,group="sets" if sets else "identity",answers=records,exact=bool(records and records[0]["exact"]))


def run():
    truth={q["query_id"]:q for q in stream_rows(QUERIES/"script_answers.jsonl")}
    trials=[]
    contexts={}
    scores=defaultdict(Counter)
    for form in ("queries","paraphrases"):
        for q in stream_rows(QUERIES/(form+".jsonl")):
            answer=truth[q["query_id"]]
            clip=q["segment"]
            if answer["task"] not in ("name","alias","location","mark","last","direct","recursive"):
                continue
            if clip not in contexts:
                refs=capture(clip)
                contexts[clip]=(refs,*synthesize(clip,refs,"full"))
            for mode in MODES:
                if mode.startswith("extra") and answer["task"] not in ("direct","recursive"):
                    continue
                r=evaluate(q,answer,mode,contexts[clip])
                trials.append(dict(form=form,**r))
                c=scores["/".join([form,r["group"],mode])]
                c["total"]+=1
                c["exact"]+=int(r["exact"])
    require(len(trials)==1200 and set(contexts)==set(SETS["all"]),"incomplete")
    primary=HERE/".local/oracle3d-all/rows.jsonl"
    baseline={(r["form"],r["id"]):r.get("set_top1",r.get("exact_1")) for r in stream_rows(primary)
              if r["condition"]=="ORACLE/full"}
    require(all(t["exact"]==baseline[(t["form"],t["query_id"])] for t in trials if t["method"]=="original"),
            "original disagrees with independent scorer")
    dest=HERE/".local/joined-v2/rows.jsonl"
    stored(dest,b"".join(packed(t)+b"\n" for t in trials))
    sources=[Path(__file__),primary,HERE/"render_ceiling.py",HERE/"render_search.py",HERE/"find_history.py",
             *(QUERIES/(k+".jsonl") for k in ("queries","paraphrases","script_answers")),
             DATA/"canonical/complete.json",DATA.parent/"overhead-v1/complete.json",DATA.parent/"second-pass-v1/complete.json"]
    report=dict(scores=scores,trials=len(trials),details=sha(dest),
            inputs={f.relative_to(HERE).as_posix():sha(f) for f in sources},note="Oracle IDs. Extra comparisons use later cutoffs.")
    stored(HERE/"measurements/joined-v2.json",packed(report)+b"\n")
    for k,s in scores.items():
        print(k,s["exact"],s["total"])


if __name__=="__main__":
    run()
