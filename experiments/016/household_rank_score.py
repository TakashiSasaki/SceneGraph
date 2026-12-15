"""Regenerate frozen household rankings with saved vectors, then score visible positions."""
import household_rank as h
from household_rank import (HERE,ROOT,sha,digest,read,packed,stream_rows,require,preserve,Counter,defaultdict,
                            Path,np,hs,enc,argparse,gzip,json,LEVELS,METHODS,SPLITS)


def replay(split):
    d=HERE/"runs"/("household-rank-"+split+"-v1")
    seal=read(d/"frozen.json")
    m=read(d/"manifest.json")
    config=m["config"]
    fp=seal["config"]
    require(fp==m["config_sha256"]==digest(config) and m["run_id"]==d.name and
            config["conditions"]==SPLITS[split] and config["name"]==split,"wrong manifest")
    require(config["models"]==read(enc.META) and
            all(sha(ROOT/f["path"])==f["sha256"] for model in config["models"] for f in model["files"]),
            "wrong weights")
    for p in [Path(x.__file__) for x in (h,enc,h.associate)]:
        require(config["code"][p.name]==sha(p),"changed pipeline")
    frames,configs,rows,regions,batches=h.prepare(split)
    questions,inputs,docs,ptr=h.encoder_inputs(regions)
    require(config["questions"]==questions and config["sources"]==configs and digest(frames)==config["images"]
            and digest(rows)==config["evidence"] and digest(regions)==config["regions"]
            and digest(inputs)==config["inputs"] and read(d/"sources.json")==rows
            and read(d/"regions.json")==regions and read(d/"vectors.json")==inputs,"input drift")
    tasks={}
    for i,t in enumerate(stream_rows(d/"tasks.jsonl"),1):
        require(t["event_seq"]==i and t["config_sha256"]==fp and t["run_id"]==d.name,"task sequence")
        tasks[t["task_id"]]=t
    art={r["artifact_id"]:r for r in stream_rows(d/"artifacts.jsonl")}
    ends={a["attempt_id"]:a for a in stream_rows(d/"attempts.jsonl") if a["event"]=="end"}
    checked=set()
    def source(tid,req,filename):
        task=tasks[tid]
        checked.add(tid)
        aid=task["selected_attempt_id"]
        end=ends[aid]
        require(task["state"] in ("finished","reused") and task["outcome"]==end["outcome"]=="ok" and
                task["request_sha256"]==end["request_sha256"]==digest([fp,req]) and
                end["task_id"]==task.get("reused_from",tid) and
                end["output_artifact_ids"]==task["output_artifact_ids"],"task drift")
        path=d/"raw"/aid[:2]/aid
        for id_ in task["output_artifact_ids"]:
            f=art[id_]
            require(f["attempt_id"]==aid and (d/f["path"]).parent==path and
                    digest([aid,f["path"]])==id_ and sha(d/f["path"])==f["sha256"],"wrong artifact")
        out=read(path/"output.json")
        require(read(path/"input.json")==req and out["request_sha256"]==task["request_sha256"] and
                out["result"]["sha256"]==sha(path/filename),"result mismatch")
        return path/filename
    arrays={}
    for kind,items in inputs.items():
        parts=[]
        for i in range(0,len(items),enc.BATCH):
            repo="intfloat/multilingual-e5-small" if kind=="e5" else "google/siglip-base-patch16-224"
            req=dict(items=items[i:i+enc.BATCH],kind=kind,repo=repo)
            path=source(f"encode/{kind}/{i}",req,"embeddings.npy")
            x=np.load(path,allow_pickle=False)
            require(len(x)==len(req["items"]) and x.dtype==np.float32 and np.isfinite(x).all()
                    and np.allclose(np.linalg.norm(x,axis=1),1,atol=1e-4),"bad encoder output")
            parts.append(x)
        arrays[kind]=np.concatenate(parts)
    parents=[t["response_artifact_id"] for t in tasks.values() if t["stage"]=="vector"]
    results=[]
    for (condition,clip),ids in batches.items():
        tid="rank/"+condition+"/"+clip
        info=seal["files"][tid]
        path=source(tid,dict(ids=ids,vectors=parents),"scores.jsonl.gz")
        require(path==d/info["path"] and info["sha256"]==sha(path) and info["ids"]==ids
                and info["clip"]==clip and info["condition"]==condition and
                info["attempt"]==tasks[tid]["selected_attempt_id"],"rank receipt")
        expected=list(h.rank(regions,ids,arrays,questions,docs,ptr))
        require(gzip.decompress(path.read_bytes())==b"".join(packed(r)+b"\n" for r in expected),
                "changed rankings")
        for r in expected:
            results.append(dict(condition=condition,clip=clip,**r))
    require(checked==set(tasks) and len(seal["files"])==len(batches) and
            len(results)==84*len(batches),"missing or unknown batch")
    print("verified",len(tasks),len(regions),len(results),flush=True)
    return d,regions,results,sha(d/"frozen.json")


def assess(order,regions,scope):
    def matches(i):
        item=regions[i]
        return any(hs.overlap(item["bbox"],box)>=.50 for box in scope.get(item["fid"],[]))
    hits=[matches(i) for i in order]
    latest=max(scope,default=None)
    top=order[0] if order else None
    latest_hit=next((k for k,i in enumerate(order,1) if regions[i]["fid"]==latest and hits[k-1]),None)
    return dict(first=top,position=hits.index(True)+1 if any(hits) else None,
                latest_position=latest_hit,latest_frame=latest,returned=len(order),
                first_time=regions[top]["t"] if top is not None else None,
                adjacent_support=bool(top is not None and regions[top]["previous"] is not None),
                support_same=bool(top is not None and regions[top]["previous"] is not None
                                  and matches(regions[top]["previous"])))


def score(split):
    d,regions,ranks,seal=replay(split)
    # All the recorded ranks must match before opening any reference.
    path=hs.INPUT.with_name("truth.jsonl")
    truth={r["frame_id"]:r for r in stream_rows(path)}
    require(len(truth)==24 and all(truth[r["frame_id"]]["sha256"]==r["sha256"] and
            truth[r["frame_id"]]["t_ms"]==r["t_ms"] for r in stream_rows(hs.INPUT)),"truth drift")
    for clip in {v["clip_id"] for v in truth.values()}:
        clocks=[truth[k]["t_ms"] for k in sorted(truth) if truth[k]["clip_id"]==clip]
        require(sorted(set(clocks))==clocks and len(clocks)==8,"frame order")
    details=[]
    totals=defaultdict(Counter)
    paired=defaultdict(Counter)
    trace={}
    for entry in ranks:
        c,a,l,clip,q=(entry[k] for k in ("condition","alternate","level","clip","query"))
        targets=defaultdict(list)
        for fid,r in truth.items():
            if r["clip_id"]==clip:
                for o in r["objects"]:
                    if o["obj_id"]==q and o["pixels"]>0:
                        targets[fid].append(o["bbox"])
        for method in METHODS:
            order=entry["order"][method]
            require(all(regions[i]["clip"]==clip and regions[i]["condition"]==c for i in order),"mixed scope")
            score=assess(order,regions,targets)
            k=(c,a,l,method,clip,q)
            require(k not in trace,"duplicate")
            trace[k]=score
            details.append(dict(condition=c,alternate=a,level=l,clip=clip,q=q,method=method,**score))
            bucket=f"{c}/{l}/{method}/{a}"
            row=totals[bucket]
            if not targets:
                row["unannotated"]+=1
                row["offers_unannotated"]+=int(bool(order))
                continue
            row["annotated"]+=1
            row["empty"]+=int(not order)
            row["found_in_pool"]+=int(bool(score["position"]))
            row["top1"]+=int(score["position"]==1)
            row["top3"]+=int((score["position"] or 99999)<=3)
            row["last_top1"]+=int(score["latest_position"]==1)
            row["last_top3"]+=int((score["latest_position"] or 99999)<=3)
            row["earlier_hit"]+=int(score["position"]==1 and score["latest_position"]!=1)
            row["history_with_valid_top"]+=int(score["position"]==1 and score["adjacent_support"])
            row["history_same"]+=int(score["position"]==1 and score["support_same"])
    for (c,a,l,method,clip,q),r in trace.items():
        if not r["latest_frame"]:
            continue
        comparisons={"vs_lexical":(c,a,l,"lexical",clip,q),"vs_I2":(c,a,"I2",method,clip,q),
                     "vs_original":(c,0,l,method,clip,q)}
        for change,b in comparisons.items():
            prior=trace[b]
            stat=paired[f"{c}/{l}/{method}/{a}/{change}"]
            stat["cases"]+=1
            stat["changed_top"]+=int(prior["first"]!=r["first"])
            for k in ("position","latest_position"):
                stat[k+"_gained"]+=int(r[k]==1 and prior[k]!=1)
                stat[k+"_lost"]+=int(r[k]!=1 and prior[k]==1)
    require(all(t["annotated"]==15 and t["unannotated"]==48 for t in totals.values()),"cohort mismatch")
    evidence=d/"assessments.jsonl.gz"
    preserve(evidence,gzip.compress(b"".join(packed(r)+b"\n" for r in details),mtime=0))
    report=dict(scope="Selected YCB-V development stills. IoU >=0.50. Unannotated is not absence.",
                program=sha(Path(__file__)),name=d.name,truth=sha(path),seal=seal,
                details=sha(evidence),rows=len(details),totals=totals,paired=paired)
    preserve(HERE/"measurements"/(d.name+".json"),packed(report)+b"\n")
    for k,t in totals.items():
        if k.endswith("/0") and "/I4/" in k:
            print(k,t["top1"],t["top3"],t["last_top1"],t["offers_unannotated"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=SPLITS)
    score(p.parse_args().split)
