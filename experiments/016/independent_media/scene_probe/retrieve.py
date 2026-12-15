"""CPU search using only the current frozen run and registered query translations."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import sys
from time import perf_counter
import unicodedata

from scene_plan import (EXP, ROOT, ASSETS, E5, LANGS, SEED, CAPTIONS, GRAPHS, UNIONS, VIEWS,
                        CONDITIONS, HISTORY_IOU, PLAN, method_grid, run_folder, verified,
                        rows, questions, require, create, load, digest, packed, now, verify_frozen)
# The shared CPU helpers disable CUDA before importing torch.
import rank
import numpy as np


def clean(s):
    return " ".join(unicodedata.normalize("NFKC",s).split())


def iou(a,b):
    w = max(0,min(a[2],b[2])-max(a[0],b[0]))
    h = max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-w*h)


def validate_node(n):
    x,y,r,b = n["bbox"]
    require(0<=x<r<=1 and 0<=y<b<=1 and clean(n["label"]) and n["id"],"invalid node")


def links(curr,prev):
    """Conservative screen correspondence. Exact class and mutually unique best overlap."""
    a,b = defaultdict(list),defaultdict(list)
    for i,x in enumerate(curr):
        for j,y in enumerate(prev):
            if clean(x["label"]).casefold()!=clean(y["label"]).casefold():
                continue
            overlap = iou(x["bbox"],y["bbox"])
            if overlap>=HISTORY_IOU:
                a[i].append((overlap,j))
                b[j].append((overlap,i))

    def best(matches):
        accepted = {}
        for key,group in matches.items():
            order = sorted(group,reverse=True)
            if len(order)==1 or order[0][0]>order[1][0]:
                accepted[key] = order[0][1]
        return accepted

    forward, backward = best(a), best(b)
    return {i:j for i,j in forward.items() if backward.get(j)==i}


def union(a,b):
    """Direct R1 + R2-D. Keep R1 parent edges, no new relation for D-only nodes."""
    if a["outcome"]!="ok" or b["outcome"]!="ok":
        return dict(outcome="upstream_failed",nodes=[],edges=[])
    kept = []
    for source,graph in (("graph",a),("D",b)):
        for n in graph["nodes"]:
            if not any(n["label"].casefold()==o["label"].casefold()
                       and iou(n["bbox"],o["bbox"])>=.80 for o in kept):
                kept.append({**n,"id":n["id"] if source=="graph" else "D/"+n["id"],"origin":source})
    ids = {n["id"] for n in kept}
    edges = [e for e in a["edges"] if e["subject_id"] in ids and e["object_id"] in ids]
    return dict(outcome="ok",nodes=kept,edges=edges)


def attributes(n):
    return " ".join(s for s in (clean(n["color"]),clean(n["label"]),
                    "text "+clean(n["text"]) if clean(n["text"]) else "") if s)


def position(n,graph):
    nodes = {m["id"]:m for m in graph["nodes"]}
    x,y,r,b = n["bbox"]
    zone = (("upper","middle","lower")[min(2,int((y+b)*1.5))]+" "+
            ("left","center","right")[min(2,int((x+r)*1.5))])
    parts = [attributes(n), "screen "+zone]
    for e in graph["edges"]:
        if e["subject_id"]==n["id"]:
            parts.append(e["predicate"].replace("_"," ")+" "+attributes(nodes[e["object_id"]]))
    return ". ".join(parts)


def build_index(inputs,records):
    source = {s["sha256"]:s for s in inputs}
    require(len(source)==len(inputs) and list(source)==sorted(source),"wrong input order")
    by_condition = defaultdict(dict)
    for r in records:
        key,c = r["sha256"],r["condition"]
        require(key in source and c in CONDITIONS and key not in by_condition[c]
                and r["task_id"]==c+"/"+source[key]["id"]
                and all(r[k]==source[key][k] for k in ("id","frame_id","t_ms","time_s","clip_id")),
                "unknown or duplicate prediction")
        require(r["outcome"] not in ("planned","running"),"incomplete recognition")
        if r["outcome"]!="ok":
            require(not r["nodes"] and not r["edges"] and not r["text"],"failed record contains evidence")
        ids = [n["id"] for n in r["nodes"]]
        for n in r["nodes"]:
            validate_node(n)
        require(len(set(ids))==len(ids) and all(e["subject_id"] in ids and e["object_id"] in ids
                for e in r["edges"]), "broken graph")
        by_condition[c][key] = r
    require(all(set(by_condition[c])==set(source) for c in CONDITIONS),"missing records")
    for c in UNIONS:
        for key in source:
            by_condition[c][key] = union(by_condition["R1-"+c[-1]][key],by_condition["R2-D"][key])

    previous, last = {}, {}
    for f in sorted(inputs,key=lambda f:(f["clip_id"],f["t_ms"])):
        clip,key = f["clip_id"],f["sha256"]
        if clip in last:
            require(source[last[clip]]["t_ms"]<f["t_ms"], "non-increasing timestamp")
            previous[key] = last[clip]
        last[clip] = key

    index, passages, coverage = {}, {}, {}
    def doc(text):
        require(text.strip(),"blank passage")
        return passages.setdefault(text,len(passages))

    for c in CONDITIONS+UNIONS:
        graph = by_condition[c]
        index[c] = {}
        outcomes = Counter()
        total, linked, empty = 0,0,0
        for k in source:
            current = graph[k]
            outcomes[current["outcome"]] += 1
            candidates = []
            if c in CAPTIONS:
                line = clean(current["text"])
                if line:
                    candidates.append(dict(caption=doc(line)))
            else:
                prior = graph.get(previous.get(k),{"nodes":[]})
                matching = links(current["nodes"],prior["nodes"])
                for i,n in enumerate(current["nodes"]):
                    current_pos = position(n,current)
                    evidence = dict(id=n["id"],bbox=n["bbox"],origin=n.get("origin",c),
                                    label=doc(clean(n["label"])),attributes=doc(attributes(n)),
                                    position=doc(current_pos),history=doc(current_pos),previous=None)
                    if i in matching:
                        old = prior["nodes"][matching[i]]
                        evidence["previous"] = dict(key=previous[k],id=old["id"],
                            delta_ms=source[k]["t_ms"]-source[previous[k]]["t_ms"],
                            iou=iou(n["bbox"],old["bbox"]))
                        evidence["history"] = doc(current_pos+". Earlier screen observation: "+position(old,prior))
                        linked += 1
                    candidates.append(evidence)
            total += len(candidates)
            empty += int(not candidates and current["outcome"]=="ok")
            index[c][k] = candidates
        coverage[c] = dict(outcomes=dict(outcomes),valid_empty=empty,candidates=total,
                           available=sum(bool(p) for p in index[c].values()),linked=linked)
    return dict(index=index,passages=list(passages),coverage=coverage)


def methods():
    yield "hash",None,None,None,None
    for name,c,view,cap in method_grid():
        for engine in (["e5_ja","e5_en","literal_en"] if view in ("caption","label") else ["e5_ja","e5_en"]):
            yield engine+"/"+name,c,view,cap,engine


def score_row(index,c,view,cap,values,keys,positive_only):
    ranked = []
    for key in keys:
        candidates = index[c][key]
        if not candidates:
            continue
        score,i = max((float(values[n[view]]),-i) for i,n in enumerate(candidates))
        if positive_only and score<=0:
            continue
        if cap and index[cap][key]:
            score = (score+float(values[index[cap][key][0]["caption"]]))/2
        ranked.append((-score,key,(-i if view!="caption" else None)))
    ranked.sort()
    return ranked


def rankings(inputs,qs,data,vectors):
    keys = [s["sha256"] for s in inputs]
    index,passages = data["index"],data["passages"]
    docs = vectors["documents"].astype(np.float64)
    require(len(docs)==len(passages),"wrong passage embedding count")
    lexical_docs = {n[field] for c in CONDITIONS+UNIONS for nodes in index[c].values()
                    for n in nodes for field in ("caption" if c in CAPTIONS else "label",)}
    for qi,q in enumerate(qs):
        values = {f"e5_{lang}":np.einsum("ij,j->i",docs,vectors["e5_"+lang][qi].astype(np.float64),
                                          optimize=False).round(8) for lang in LANGS}
        values["literal_en"] = {i:rank.literal(q["en"],passages[i]) for i in lexical_docs}
        for method,c,view,cap,engine in methods():
            if method=="hash":
                ranked = sorted((-int(sha256(f"{SEED}|{q['query_id']}|{k}".encode()).hexdigest()[:12],16),
                                 k,None) for k in keys)
            else:
                ranked = score_row(index,c,view,cap,values[engine],keys,engine=="literal_en")
            yield dict(query_id=q["query_id"],form=q["form"],method=method,
                       order=[r[1] for r in ranked],scores=[-r[0] for r in ranked],node=[r[2] for r in ranked])


def model_vectors(folder,qs,data,timing):
    entry, = [e for e in load(ASSETS) if e["repo"]==E5]
    for f in entry["files"]:
        path = ROOT/f["path"]
        require(path.stat().st_size==f["size"] and digest(path)==f["sha256"], "wrong E5 file")
    sys.path.insert(0,str(EXP/".local/encoder"))
    import torch
    import transformers
    torch.set_num_threads(2)
    torch.manual_seed(SEED)
    create(folder/"environment.json",dict(device="cpu",python=sys.version,numpy=np.__version__,
           torch=torch.__version__,transformers=transformers.__version__,seed=SEED))
    batches = {"documents":["passage: "+text for text in data["passages"]],
               **{"e5_"+lang:["query: "+q[lang] for q in qs] for lang in LANGS}}
    vectors,tokens = rank.encode(folder,E5,batches,{},timing)
    create(folder/"tokens.json",tokens)
    return vectors


OUTPUTS = {"environment.json","tokens.json","index.json","manifest.json","documents.npy",
           "e5_ja.npy","e5_en.npy","rankings.jsonl"}


def header(folder,inputs,qs):
    return dict(run=folder.name,plan_sha256=digest(PLAN),frozen_sha256=digest(folder/"frozen.json"),
                frames=[s["sha256"] for s in inputs],queries=[[q["query_id"],q["form"]] for q in qs],
                methods=[m[0] for m in methods()])


def run(name,search_id):
    start = perf_counter()
    folder = run_folder(name)
    inputs,qs = verified(),questions()
    end = verify_frozen(folder)
    stamp = header(folder,inputs,qs)
    data = build_index(inputs,rows(folder/"predictions.jsonl"))
    output = search_folder(folder,search_id)
    output.mkdir(parents=True,exist_ok=False)
    create(output/"manifest.json",stamp)
    create(output/"index.json",data)
    timing = {}
    vectors = model_vectors(output,qs,data,timing)
    begin = perf_counter()
    with (output/"rankings.jsonl").open("xb") as out:
        for i,row in enumerate(rankings(inputs,qs,data,vectors),1):
            out.write(packed(row))
    require(i==len(qs)*len(stamp["methods"]), "incomplete ranking")
    timing["ranking"] = perf_counter()-begin
    require(verified()==inputs and end==verify_frozen(folder) and stamp==header(folder,inputs,qs),
            "inputs changed mid-search")
    create(output/"complete.json",dict(files={n:digest(output/n) for n in sorted(OUTPUTS)},
            rankings=i,finished_jst=now(),timing_s=timing,total_s=perf_counter()-start))
    print("Frozen search SHA-256",digest(output/"complete.json"),flush=True)


def search_folder(folder,name):
    run_folder(name)  # Same ID restrictions.
    target = folder/"search"/name
    require(target.resolve()==target, "unexpected search path")
    return target


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("search_id")
    args = parser.parse_args()
    run(args.run_id,args.search_id)
