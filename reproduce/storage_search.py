"""Offline search over one recording up to a supplied timestamp. No GPU inference."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

from restore import ROOT, require, sha
from scene_search import search as s, plan, packed, rows, load, write_once
import numpy as np

BASE = ROOT/"experiments/016"
MEDIA = BASE/"storage_media"
TARGET = BASE/"storage_replay/reports/questions.tsv"
RUN = BASE/"runs/storage-v1"
OUT = ROOT/"reproduce/inventory/storage-v1"
TMP = ROOT/".local/storage-search-016"
SNAP = ROOT/".local/recognition-016/runs/storage-v1"
SCOPES = ("head","both")
VIEWS = ("label","attributes","screen","position","history")
CONTROL = ("newest","oldest","hash")
REGISTERED = "840d001bc54846dc1c1bd788233fa73bc0562bc2ef37ad32056976aa85eb5766"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def methods():
    for c in CONTROL:
        yield c,c,None
    for c in s.CAPTIONS:
        yield c+"/caption",c,"caption"
    for c in s.GRAPHS+s.UNIONS:
        for key in VIEWS:
            yield c+"/"+key,c,key


def allowed(f,q,scope):
    return (f["clip_id"].split("_")[0]==q["segment"]
            and 0<=f["head_relative_ns"]<=q["at_ms"]*1_000_000
            and (scope=="both" or f["camera_id"]=="head"))


def study():
    all_frames = rows(MEDIA/"sample_frames.jsonl")
    clock = {x["sha256"]:x for x in all_frames}
    sources = sorted(rows(MEDIA/"inputs.jsonl")+rows(MEDIA/"wrist_inputs.jsonl"),
                     key=lambda x:(x["clip_id"],x["t_ms"],x["frame_id"]))
    require(len(clock)==len(all_frames)==len({x["frame_id"] for x in all_frames})==59 and
            len(sources)==len({x["sha256"] for x in sources})==54 and
            sum(clock[x["sha256"]]["camera_id"]=="head" for x in sources)==44,"input scope changed")
    last = {}
    for x in sources:
        f = clock[x["sha256"]]
        require(all(f[k]==v for k,v in x.items()) and f["head_relative_ns"]>last.get(f["clip_id"],-1),
                "nonmonotone camera clock or changed inputs")
        last[f["clip_id"]]=f["head_relative_ns"]
    qs = rows(MEDIA/"queries.jsonl")
    require(len(qs)==len({q["query_id"] for q in qs})==15 and
            Counter(q["segment"] for q in qs)=={f"u{i:02d}":3 for i in range(1,6)}
            and all(set(q)=={"query_id","at_ms","text","segment"} and q["text"].strip()
                    and q["query_id"].startswith(q["segment"]+"-") for q in qs),"questions changed")
    return sources,clock,qs


def registration():
    sources,clock,qs = study()
    grid = [name for name,c,key in methods()]
    require(len(set(grid))==len(grid)==85,"method count")
    files = [OUT/"PLAN.md",MEDIA/"sample_frames.jsonl",MEDIA/"inputs.jsonl",MEDIA/"wrist_inputs.jsonl",
             MEDIA/"queries.jsonl",TARGET,plan.ASSETS,Path(s.__file__),Path(s.rank.__file__),Path(plan.__file__)]
    return dict(schema=1,files={f.relative_to(ROOT).as_posix():sha(f) for f in files},model=plan.E5,
                manifest=REGISTERED,seed=plan.SEED,batch=1,methods=grid,comparisons=15*2*len(grid),
                observations=[dict(query=q["query_id"],scope=scope,
                                   eligible=sorted(f["frame_id"] for f in sources
                                                   if allowed(clock[f["sha256"]],q,scope)))
                              for q in qs for scope in SCOPES])


def index_for(cur,predictions):
    """Never access the graphs of later frames. History stays within one camera."""
    selected = sorted(cur,key=lambda f:f["sha256"])
    records = [predictions[x["sha256"],c] for x in selected for c in s.CONDITIONS]
    data = s.build_index(selected,records)
    text = data["passages"]
    def unpack(c,n):
        item = {v:text[n[v]] for v in ("caption",) if v in n}
        if item:
            return item
        item = {v:text[n[v]] for v in ("label","attributes","position","history")}
        # Use the same zone expression, omitting only relation edges.
        node = dict(bbox=n["bbox"],id=n["id"],label=item["attributes"],color="",text="")
        item["screen"] = s.position(node,dict(nodes=[node],edges=[]))
        item.update(id=n["id"],bbox=n["bbox"],previous=n["previous"])
        if item["previous"]:
            require(item["previous"]["key"] in data["index"][c],"history out of scope")
        return item
    return {c:{k:[unpack(c,n) for n in nodes] for k,nodes in frames.items()}
            for c,frames in data["index"].items()}


def contexts(records):
    sources,clock,qs = study()
    preds = {(x["sha256"],x["condition"]):x for x in records}
    require(len(preds)==len(records)==54*16 and all(r["run_id"]=="storage-v1" and
            r["outcome"] not in ("planned","running") for r in records),"recognition incomplete")
    require(set(preds)=={(f["sha256"],c) for f in sources for c in s.CONDITIONS},"different predictions")
    windows = []
    passages = set()
    for qi,q in enumerate(qs):
        for scope in SCOPES:
            frames = [x for x in sources if allowed(clock[x["sha256"]],q,scope)]
            require(frames,"empty time window")
            index = index_for(frames,preds)
            for c,by_img in index.items():
                for nodes in by_img.values():
                    for node in nodes:
                        passages.update(node[v] for v in VIEWS+("caption",) if v in node)
            windows.append((qi,scope,sorted(f["sha256"] for f in frames),index))
    return windows,clock,qs,sorted(passages)


def encoding(folder,qs,docs):
    assets, = [m for m in load(plan.ASSETS) if m["repo"]==plan.E5]
    for a in assets["files"]:
        f = ROOT/a["path"]
        require(f.resolve()==f and f.stat().st_size==a["size"] and sha(f)==a["sha256"],"encoder drift")
    sys.path.insert(0,str(BASE/".local/encoder"))
    import torch
    import transformers
    torch.set_num_threads(1)
    torch.manual_seed(plan.SEED)
    timing = {}
    groups = dict(documents=["passage: "+d for d in docs],queries=["query: "+q["text"] for q in qs])
    with patch.object(s.rank,"BATCH",1):
        vectors,tokens = s.rank.encode(folder,plan.E5,groups,{},timing)
    write_once(folder/"encoding.json",packed(dict(model=plan.E5,batch=1,seed=plan.SEED,device="cpu",
               torch=torch.__version__,transformers=transformers.__version__,numpy=np.__version__,
               python=sys.version,tokens=tokens,timing=timing)))
    return vectors


def control_order(keys,q,clock,c):
    if c=="hash":
        return sorted(keys,key=lambda k:(digest(f"{plan.SEED}|{q['query_id']}|{k}".encode()),k))
    sign = -1 if c=="newest" else 1
    return sorted(keys,key=lambda k:(sign*clock[k]["head_relative_ns"],k))


def rank_windows(ctx,vectors):
    windows,clock,qs,docs = ctx
    mat = vectors["documents"].astype(np.float64)
    queries = vectors["queries"].astype(np.float64)
    for a,n in ((mat,len(docs)),(queries,len(qs))):
        require(a.shape==(n,384) and np.isfinite(a).all() and
                np.allclose(np.linalg.norm(a,axis=1),1.,atol=1e-4),"bad E5 vectors")
    lookup = {p:i for i,p in enumerate(docs)}
    for qi,scope,keys,index in windows:
        q = qs[qi]
        require(all(allowed(clock[k],q,scope) for k in keys),"future input")
        for method,c,view in methods():
            chosen = []
            if c in CONTROL:
                chosen = [dict(key=k,score=None,candidate=None) for k in control_order(keys,q,clock,c)]
            else:
                # A dot product depends only on this query and this frame's own indexed evidence.
                for k in keys:
                    nodes = index[c][k]
                    if not nodes:
                        continue
                    ids = [lookup[n[view]] for n in nodes]
                    sims = np.einsum("ij,j->i",mat[ids],queries[qi],optimize=False).round(8)
                    i = int(np.argmax(sims))
                    chosen.append(dict(key=k,score=float(sims[i]),candidate=nodes[i].get("id")))
                chosen.sort(key=lambda entry:(-entry["score"],entry["key"]))
            yield dict(query=q["query_id"],scope=scope,method=method,
                       eligible=[clock[k]["frame_id"] for k in keys],
                       ranked=[dict(frame=clock[i["key"]]["frame_id"],score=i["score"],candidate=i["candidate"])
                               for i in chosen])

def answers():
    # Called only after the full ranking has been fixed.
    _,clock,qs = study()
    frames = {x["frame_id"]:x for x in clock.values()}
    with TARGET.open(encoding="utf-8-sig",newline="") as f:
        targets = list(csv.DictReader(f,delimiter="\t"))
    require([q["query_id"] for q in qs]==[t["query"] for t in targets],"different questions")
    for t,q in zip(targets,qs,strict=True):
        points = t["checkpoints"].split()
        last = t["role_frame"]
        require(int(t["cutoff_ms"])==q["at_ms"] and last in points and
                frames[last]["head_relative_ns"]==int(t["role_last_ns"]) and
                len(set(points))==len(points) and all(allowed(frames[k],q,"both") for k in points),
                "question clock or references changed")
    return {t["query"]:t for t in targets}


def measure(row,target):
    present = set(row["eligible"])
    order = [x["frame"] for x in row["ranked"]]
    require(len(order)==len(set(order)) and set(order)<=present and len(present)==len(row["eligible"])
            and row["query"]==target["query"],"invalid rank list")
    direct,check = target["role_frame"],set(target["checkpoints"].split())
    rank = 1+order.index(direct) if direct in order else 0
    return dict(query=row["query"],scope=row["scope"],method=row["method"],direct=direct,
                checkpoints=" ".join(sorted(check)),eligible=len(present),candidates=len(order),
                direct_eligible=int(direct in present),direct_candidate=int(rank>0),
                all_eligible=int(check<=present),all_candidates=int(check<=set(order)),
                abstain=int(not order),rank=rank or "",top1=int(rank==1),top3=int(0<rank<=3),
                rr=1/rank if rank else 0.,all5=int(check<=set(order[:5])),
                frames=" ".join(order[:5]))


def contrasts():
    for c in s.GRAPHS+s.UNIONS:
        for a,b in zip(VIEWS,VIEWS[1:]):
            yield c+"/"+a,c+"/"+b
    for m in "QG":
        for a,b in (("R1-"+m,"U-"+m),("R1-"+m,"R4-"+m),("R6-noD-"+m,"R6-withD-"+m),
                    ("R2-D","R3-"+m),("U-"+m,"R4-"+m)):
            for v in VIEWS:
                yield a+"/"+v,b+"/"+v
    for name,c,view in methods():
        if c not in CONTROL:
            yield "newest",name


def paired(a,b):
    require(len(a)==len(b)==15 and {x["query"] for x in a}=={x["query"] for x in b}
            and len({x["query"] for x in a})==15,"query coverage")
    pairs = list(zip(sorted(a,key=lambda x:x["query"]),sorted(b,key=lambda x:x["query"]),strict=True))
    for metric in ("top1","top3","all5"):
        counts = Counter((x[metric],y[metric]) for x,y in pairs)
        yield dict(scope_from=a[0]["scope"],scope_to=b[0]["scope"],method_from=a[0]["method"],
                   method_to=b[0]["method"],metric=metric,both=counts[1,1],gain=counts[0,1],
                   loss=counts[1,0],neither=counts[0,0],net=counts[0,1]-counts[1,0])


def tabulate(rows):
    buf = StringIO()
    w = csv.DictWriter(buf,list(rows[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def scores(ranks):
    target = answers()
    grid = registration()
    expected = ((o["query"],o["scope"],o["eligible"],m)
                for o in grid["observations"] for m in grid["methods"])
    detail,summary,pairs = [],[],[]
    groups = defaultdict(list)
    for row,(q,scope,eligible,m) in zip(ranks,expected,strict=True):
        require((row["query"],row["scope"],sorted(row["eligible"]),row["method"])==
                (q,scope,eligible,m),"changed question, cutoff or method")
        x = measure(row,target[q])
        detail.append(x)
        groups[scope,m].append(x)
    for (scope,m),batch in groups.items():
        require(len(batch)==15 and {r["query"] for r in batch}==set(target),"incomplete questions")
        fields = ("eligible","candidates","abstain","direct_eligible","direct_candidate","all_eligible",
                  "all_candidates","top1","top3","all5")
        summary.append(dict(scope=scope,method=m,n=len(batch),
                            **{k:sum(r[k] for r in batch) for k in fields},
                            mrr=round(sum(x["rr"] for x in batch)/len(batch),6)))
    for scope in SCOPES:
        for a,b in contrasts():
            pairs.extend(paired(groups[scope,a],groups[scope,b]))
    for name,_,_ in methods():
        pairs.extend(paired(groups["head",name],groups["both",name]))
    require(len(summary)==170 and len(detail)==2550 and len(pairs)==1431,"unexpected design size")
    return {"scores.tsv":tabulate(summary),"detail.tsv.gz":tabulate(detail),"paired.tsv.gz":tabulate(pairs)}


def blob(name):
    raw = (OUT/name).read_bytes()
    return gzip.decompress(raw) if name.endswith(".gz") else raw


def publish(name,data,save):
    if save and not (OUT/name).exists():
        write_once(OUT/name,gzip.compress(data,mtime=0) if name.endswith(".gz") else data)
    require(blob(name)==data,"different output "+name)


def input_records(folder):
    m = load(folder/"manifest.json")
    require(sha(folder/"manifest.json")==REGISTERED and m["config"]["sources"]==study()[0] and
            load(folder/"summary.json")["first_open"] is None,"incomplete original run")
    return (folder/"predictions.jsonl").read_bytes()


def run(save=False,source=False):
    require(load(OUT/"registration.json")==registration(),"different protocol")
    if save:
        import recognition_chain
        recognition_chain.replay(RUN,pixels=True,offline=True)
        predictions = input_records(RUN)
    else:
        predictions = blob("predictions.jsonl.gz")
        if source:
            require(input_records(SNAP)==predictions,"different released predictions")
    ctx = contexts([json.loads(line) for line in predictions.splitlines()])
    windows,clock,qs,docs = ctx
    publish("predictions.jsonl.gz",predictions,save)
    publish("passages.json.gz",packed(docs),save)
    if save:
        if not (TMP/"receipt.json").is_file():
            TMP.mkdir(parents=True,exist_ok=False)
            encoding(TMP,qs,docs)
            write_once(TMP/"receipt.json",packed(dict(plan=sha(OUT/"registration.json"),
                       predictions=digest(predictions),docs=digest(packed(docs)),files={
                       name:sha(TMP/name) for name in ("queries.npy","documents.npy","encoding.json")})))
        receipt = load(TMP/"receipt.json")
        for name,h in receipt["files"].items():
            require(name in ("queries.npy","documents.npy","encoding.json") and sha(TMP/name)==h,"encoding changed")
            publish(name+".gz",(TMP/name).read_bytes(),save)
        publish("receipt.json",packed(receipt),save)
    receipt = load(OUT/"receipt.json")
    require(receipt["plan"]==sha(OUT/"registration.json") and receipt["predictions"]==digest(predictions)
            and receipt["docs"]==digest(packed(docs)) and
            set(receipt["files"])=={"queries.npy","documents.npy","encoding.json"} and
            all(digest(blob(name+".gz"))==h for name,h in receipt["files"].items()),"missing source or vectors")
    enc = json.loads(blob("encoding.json.gz"))
    require(enc["batch"]==1 and enc["device"]=="cpu" and enc["model"]==plan.E5 and
            len(enc["tokens"]["documents"])==len(docs) and len(enc["tokens"]["queries"])==len(qs),
            "encoder configuration")
    vv = {k:np.load(BytesIO(blob(k+".npy.gz")),allow_pickle=False) for k in ("queries","documents")}
    ranked = list(rank_windows(ctx,vv))
    publish("rankings.jsonl.gz",b"".join(map(packed,ranked)),save)
    files = scores(ranked)
    for name,data in files.items():
        publish(name,data,save)
    print("Matched",len(windows),"windows,",len(docs),"texts,",len(ranked),"rankings, 170 summaries, 1431 paired rows")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--plan",action="store_true")
    group.add_argument("--register",action="store_true",help="maintainer only, lock inputs before use")
    group.add_argument("--save",action="store_true",help="maintainer only, CPU inference with original images")
    group.add_argument("--source",action="store_true",help="also match the complete archive")
    opt = cli.parse_args()
    if opt.register:
        require(sha(RUN/"manifest.json")==REGISTERED and
                load(RUN/"manifest.json")["config"]["sources"]==study()[0],"sampling drift")
        write_once(OUT/"registration.json",packed(registration()))
    if opt.plan or opt.register:
        require(registration()==load(OUT/"registration.json"),"different registration")
        print("Matched 54 frames from 59, 15 Japanese questions, 2 camera scopes, 85 methods")
    else:
        run(opt.save,opt.source)
