"""Development I2 vs a restricted I4. Rank identical YCB-V candidates within each recording."""
import rerank as enc  # sets CPU-only environment before importing models
from rerank import (HERE,ROOT,Journal,lock,write,packed,read,digest,utc,stream_rows,Path,
                    Counter,defaultdict,np,file_hash as sha)
import argparse
import gzip
import json
import household_search as hs
from household_search import require,preserve
from household_tracks import associate

SPLITS={
 "solo":{"common":["R1-Q","R1-G","R2-D","R2-geo","R2-low"],"oneproduct":["R2-D","R2-low"]},
 "mix":{"common":["R3-Q","R3-G","R4-Q","R4-G","R6-noD-Q","R6-noD-G","R6-withD-Q","R6-withD-G"]}}
LEVELS=("I2","I4")
METHODS=("lexical","e5","siglip","fusion")


def literals(nodes,question):
    """A catalog phrase or same category, independent of timestamp and image matching."""
    p,k=hs.NAMES[question[len(hs.START):-len(hs.END)]]
    words=hs.normalize(nodes["name"]+" "+nodes["printed"])
    exact=hs.contains(words,p) and not (p=="large clamp" and hs.contains(words,"extra large clamp"))
    label=hs.normalize(nodes["name"])
    broad=hs.contains(label,k) or any(hs.contains(label,item) and kind==k
        for item,(_,_,kind) in zip(hs.PRODUCTS,hs.CATALOG,strict=True))
    return 2 if exact else int(broad)


def temporal(before,after,nodes):
    # The latest call can use only evidence from its immediately preceding source frame.
    pairs=[]
    for i in before:
        for j in after:
            a,b=nodes[i],nodes[j]
            require(a["clip"]==b["clip"] and a["condition"]==b["condition"],"foreign clock")
            if 0<b["t"]-a["t"]<=34:
                pairs.append(dict(a=i,b=j,iou=hs.overlap(a["bbox"],b["bbox"])))
    result={}
    for link in associate.match(pairs,"position","any"):
        result[link["b"]]=link["a"]
    return result


def prepare(split):
    rows={}
    regions=[]
    batches=defaultdict(list)
    configs={}
    src={}
    for group,conditions in SPLITS[split].items():
        frames,cfg=hs.plan(group)
        f={r["id"]:r for r in frames}
        require(not src or src==f,"source cohort changed")
        src=f
        configs[group]=read(HERE/"runs"/hs.name(group)/"manifest.json")["config_sha256"]
        for c in conditions:
            label=group+"/"+c
            previous={}
            for frame in sorted(hs.read_frames(group,c),key=lambda r:(r["clip_id"],r["t_ms"])):
                clip=frame["clip_id"]
                rows[label+"/"+frame["frame_id"]]=dict(outcome=frame["outcome"],source=frame["source_ref"])
                ids=batches[label,clip]
                present=[]
                named={r["id"]:r["label"] for r in frame["nodes"]}
                for n in sorted(frame["nodes"],key=lambda r:r["id"]):
                    parents=sorted({e["object_id"] for e in frame["edges"] if e["subject_id"]==n["id"]
                                    and e["object_id"] in named and e["predicate"] in ("on","inside","part_of","located_in")})
                    text=" ".join(w for w in [n["label"],n.get("color"),n.get("text")] if w)
                    parent=(". Parent: "+named[parents[0]] if len(parents)==1 else
                            ". Conflicting parents." if parents else "")
                    present.append(len(regions))
                    regions.append(dict(condition=label,id=frame["id"],fid=frame["frame_id"],clip=clip,
                        t=frame["t_ms"],key=n["id"],bbox=n["bbox"],name=n["label"],printed=n.get("text",""),
                        image_sha256=frame["sha256"],score=n.get("score") or 0.,ref=frame["source_ref"],
                        I2=text,I4=text+parent,parents=parents,previous=None))
                links=temporal(previous.get(clip,[]),present,regions)
                for j,i in links.items():
                    regions[j]["previous"]=i
                    regions[j]["I4"]+=". Previous frame: "+regions[i]["I2"]
                previous[clip]=present
                ids.extend(present)
    require(len(rows)==24*sum(map(len,SPLITS[split].values())),"missing frames")
    return src,configs,rows,regions,batches


def encoder_inputs(regions):
    q=hs.spec()
    require(q==read(HERE/"measurements/household-questions.json"),"changed question set")
    words=[w for a,b,_ in hs.CATALOG for w in (a,b)]
    docs=sorted(set(r[level] for r in regions for level in LEVELS))
    english=["a photo of a "+k+"." for k in hs.PRODUCTS]
    unique={}
    ptr=[]
    for r in regions:
        item={k:r[k] for k in ("id","image_sha256","bbox")}
        k=digest(item)
        if k not in unique:
            unique[k]=(len(unique),item)
        ptr.append(unique[k][0])
    io=dict(e5=["query: "+w for w in words]+["passage: "+d for d in docs],
            captions=english,images=[x[1] for x in unique.values()])
    return q,io,{v:i+len(words) for i,v in enumerate(docs)},ptr


def order(ids,lexical,text,photo,nodes):
    # Preserve the saved detector order after exact/loose lexical preference.
    term=sorted((i for i in ids if lexical[i]),key=lambda i:(-lexical[i],-nodes[i]["score"],i))
    methods=dict(lexical=term,e5=enc.ranks(ids,text),siglip=enc.ranks(ids,photo))
    methods["fusion"],scores=enc.rrf(ids,methods.values())
    return methods,scores


def rank(regions,ids,vectors,queries,docs,ptr):
    # Score on the exact same observation IDs. Include empty pools.
    n=len(regions)
    previous=[i if r["previous"] is None else r["previous"] for i,r in enumerate(regions)]
    qn=len(queries["questions"])
    photos=vectors["images"][ptr]@vectors["captions"].T
    require(photos.shape==(n,qn),"wrong images")
    for level in LEVELS:
        ti=[docs[r[level]] for r in regions]
        text=vectors["e5"][ti]@vectors["e5"][:2*qn].T
        image=photos if level=="I2" else (photos+photos[previous])/2.
        for qi,q in enumerate(queries["questions"]):
            literal={i:literals(regions[i],q["text"]) for i in ids}
            if level=="I4":
                literal={i:max(v,literal[previous[i]]) for i,v in literal.items()}
            for a in (0,1):
                ts,vs=text[:,qi*2+a],image[:,qi]
                methods,scores=order(ids,literal,ts,vs,regions)
                yield dict(level=level,query=q["id"],alternate=a,order=methods,
                    scores=[[i,literal[i],float(ts[i]),float(vs[i]),float(scores[i])] for i in ids])


def run(split):
    folder=HERE/"runs"/("household-rank-"+split+"-v1")
    frames,configs,rows,regions,batches=prepare(split)
    protocol,items,docs,ptr=encoder_inputs(regions)
    weights=read(enc.META)
    require(all(sha(ROOT/f["path"])==f["sha256"] for m in weights for f in m["files"]),"weight change")
    config=dict(phase="development",name=split,sources=configs,conditions=SPLITS[split],
        images=digest(frames),evidence=digest(rows),regions=digest(regions),questions=protocol,
        inputs=digest(items),models=weights,batch=enc.BATCH,levels=LEVELS,methods=METHODS,
        code={p.name:sha(p) for p in (Path(__file__),Path(associate.__file__),Path(enc.__file__))},
        clocks="retrospective. same clip, one adjacent previous frame, maximum gap 34ms, position IoU >=0.5")
    fp=digest(config)
    print(split,fp,len(regions),len(batches),{k:len(v) for k,v in items.items()},flush=True)
    with lock(folder/"writer.lock"):
        path=folder/"manifest.json"
        if not path.exists():
            write(path,dict(config=config,config_sha256=fp,run_id=folder.name,split="development",schema_version=1,created=utc()))
        require(read(path)["config_sha256"]==digest(read(path)["config"])==fp,"configuration drift")
        for key,obj in (("regions",regions),("sources",rows),("vectors",items)):
            preserve(folder/(key+".json"),packed(obj)+b"\n")
        j=Journal(folder,fp)
        for (condition,clip),ids in batches.items():
            j.plan("rank/"+condition+"/"+clip,condition,"ranking",clip,
                   inputs=[config["regions"],digest(ids),digest(protocol),config["inputs"]])
        vectors=enc.dispatch(j,frames,items)
        files={}
        for (condition,clip),ids in batches.items():
            tid="rank/"+condition+"/"+clip
            def encode(out):
                results=list(rank(regions,ids,vectors,protocol,docs,ptr))
                blob=gzip.compress(b"".join(packed(x)+b"\n" for x in results),mtime=0)
                write(out/"scores.jsonl.gz",blob)
                return dict(rows=len(results),sha256=digest(blob))
            parents=[v["response_artifact_id"] for v in j.tasks.values() if v["stage"]=="vector"]
            result=j.execute(tid,dict(ids=ids,vectors=parents),encode)
            require(result and result["rows"]==84,"missing rank result")
            artifact,=[j.artifacts[i] for i in j.tasks[tid]["output_artifact_ids"]
                       if j.artifacts[i]["path"].endswith("scores.jsonl.gz")]
            require(sha(folder/artifact["path"])==artifact["sha256"]==result["sha256"],"broken output")
            files[tid]=dict(path=artifact["path"],sha256=result["sha256"],ids=ids,
                            condition=condition,clip=clip,attempt=j.tasks[tid]["selected_attempt_id"])
        preserve(folder/"frozen.json",packed(dict(config=fp,files=files))+b"\n")
        print(j.snapshot(),flush=True)
        j.append("checks",stage="ranking",event="end")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=SPLITS)
    run(p.parse_args().split)
