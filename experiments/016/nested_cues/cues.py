"""Post-hoc noun and temporal context tests. No trusted physical labels or capture-level hints."""
import sys
from pathlib import Path
import argparse
import json
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"nested_video"))
import video_index as v
import search as original
from video_index import np, require, digest, sha, blob, fixed, read, packed, validate
from score_video import annotated,measure,aggregate,tsv

PARENT = ("入っていそうな包み","どの包み")
WRAP = ("a small bag with things inside", "an inner box inside a package",
        "an object still in its protective wrapping", "someone holding an unopened packet")
HORIZONS = (3,30,180)
MODES = ["ja_name","en_name","en_photo","alias_mean","alias_max","english","photo_and_question","container"]
MODES += [s+str(i) for s in ("before","after") for i in HORIZONS]
FOLDER = HERE/"reports"/"v1"


def requests():
    data=[]
    for line in (v.MEDIA/"queries.jsonl").read_bytes().splitlines():
        q=json.loads(line)
        data.append(dict(key=digest(q["english"].encode()),ja=q["name_ja"],en=q["name_en"],
                         photo="a close-up photo of "+q["name_en"],cues=q["cues_en"],
                         wrapping=any(s in q["text"] for s in PARENT)))
    require(len(set(r["key"] for r in data))==12,"question count")
    return sorted(data,key=lambda r:r["key"])


def design():
    q=requests()
    inputs=set(WRAP)
    for r in q:
        inputs.update([r["ja"],r["en"],r["photo"],*r["cues"]])
    return dict(queries=q,inputs=sorted(inputs,key=lambda s:digest(s.encode())),
                methods=MODES,program=sha(Path(__file__)),index=sha(v.OUT/"complete.json"),
                primary=sha(original.RANK/"complete.json"),scorer=sha(Path(annotated.__code__.co_filename)),
                wrapping=list(WRAP),window=list(HORIZONS),batch=v.BATCH,
                scope="development diagnostic after observing the original English retrieval results")


def encode(plan):
    require(v.setup()==read(v.OUT/"settings.json")["settings"],"wrong settings")
    models=v.rerank.init_models(v.MODEL)
    require(all(p.device.type=="cpu" for p in models[1].parameters()),"CPU only")
    logs=[]
    vs=[]
    for start in range(0,len(plan["inputs"]),v.BATCH):
        texts=plan["inputs"][start:start+v.BATCH]
        lengths=[len(i) for i in models[0](texts,padding=False,truncation=False)["input_ids"]]
        require(max(lengths)<=64,"truncation")
        begin=perf_counter()
        vec=v.rerank.vectors(models,"captions",texts)
        elapsed=perf_counter()-begin
        validate(vec,len(texts))
        logs.append(dict(texts=texts,lengths=lengths,sha=digest(blob(text=vec)),seconds=elapsed,start=start))
        vs.append(vec)
    fixed(FOLDER/"tokens.json",logs)
    fixed(FOLDER/"vectors.npz",blob(text=np.concatenate(vs)))


def neighbor(keys, clips, times, score, direction, horizon):
    # Use only same-video time differences. A missing second observation offers no confirmation.
    result=np.full(len(score),-1,dtype=np.int32)
    for j in range(len(score)):
        dt=direction*(times-times[j])
        idx=np.flatnonzero((dt>0)&(dt<=1000*horizon)&(clips==clips[j]))
        if len(idx):
            result[j]=idx[np.lexsort((keys[idx],-score[idx]))[0]]
    return result


def ranks(plan):
    frames,images=v.load()
    _,base=original.replay()
    with np.load(FOLDER/"vectors.npz",allow_pickle=False) as f:
        vec=f["text"]
    validate(vec,len(plan["inputs"]))
    length=0
    for b in read(FOLDER/"tokens.json"):
        a=b["start"]
        end=a+len(b["texts"])
        require(a==length and plan["inputs"][a:end]==b["texts"] and
                digest(blob(text=vec[a:end]))==b["sha"] and max(b["lengths"])<=64,"bad text batch")
        length=end
    require(length==len(vec),"partial input")
    english={r["key"]:r for r in base}
    keys=np.asarray([f["key"] for f in frames])
    clips=np.asarray([f["clip_id"] for f in frames])
    times=np.asarray([f["t_ms"] for f in frames])
    sims=images.astype("float64")@vec.astype("float64").T
    lookup=dict(zip(plan["inputs"],sims.T,strict=True))
    wrap=np.stack([lookup[t] for t in WRAP]).mean(axis=0)
    output=[]
    for q in plan["queries"]:
        prior=english[q["key"]]
        old=dict(zip(prior["order"],prior["scores"],strict=True))
        en=np.array([old[k] for k in keys])
        phrases=np.stack([lookup[t] for t in [q["en"],*q["cues"]]])
        direct=lookup[q["photo"]]
        combined=(direct+en)/2
        values=dict(ja_name=lookup[q["ja"]],en_name=lookup[q["en"]],en_photo=direct,
                    alias_mean=phrases.mean(axis=0),alias_max=phrases.max(axis=0),english=en,
                    photo_and_question=combined,container=wrap if q["wrapping"] else combined)
        links={}
        for name,direction in (("before",-1),("after",1)):
            for h in HORIZONS:
                mode=name+str(h)
                alt=combined
                if q["wrapping"]:
                    ix=neighbor(keys,clips,times,direct,direction,h)
                    links[mode]=ix
                    alt=(wrap+np.where(ix>=0,direct[ix],-1.))/2
                values[mode]=alt
        require(list(values)==MODES,"wrong comparison")
        for method,score in values.items():
            idx=np.lexsort((keys,-score))
            if method=="english":
                require(keys[idx].tolist()==prior["order"],"baseline changed")
            output.append(dict(key=q["key"],method=method,order=idx,scores=score[idx],
                               other=links[method][idx] if method in links else np.full(len(idx),-1)))
    return dict(keys=np.array([r["key"] for r in output]),methods=np.array([r["method"] for r in output]),
                order=np.stack([r["order"] for r in output]).astype("int32"),scores=np.stack([r["scores"] for r in output]),
                other=np.stack([r["other"] for r in output]).astype("int32"))


def build():
    with v.lock(HERE/".local/lock"):
        require(not (FOLDER/"complete.json").exists(),"use verify")
        plan=design()
        fixed(FOLDER/"plan.json",plan)
        if not (FOLDER/"vectors.npz").exists():
            encode(plan)
        arrays=ranks(plan)
        fixed(FOLDER/"rank.npz",blob(**arrays))
        fixed(FOLDER/"complete.json",dict(files={p:sha(FOLDER/p) for p in
            ("plan.json","tokens.json","vectors.npz","rank.npz")},rows=len(arrays["order"])))


def verify(save):
    seal=read(FOLDER/"complete.json")
    require(all(sha(FOLDER/p)==k for p,k in seal["files"].items()),"hash mismatch")
    plan=design()
    require(plan==read(FOLDER/"plan.json"),"plan drift")
    pred=ranks(plan)
    with np.load(FOLDER/"rank.npz",allow_pickle=False) as result:
        require(all(np.array_equal(result[k],x) for k,x in pred.items()),"rank mismatch")
    frames,_=v.load()
    qref={digest(q["english"].encode()):q for q in annotated()[0]}
    cases=[]
    comparisons=[]
    for k,m,idx,other in zip(pred["keys"],pred["methods"],pred["order"],pred["other"],strict=True):
        q=qref[k]
        order=[frames[j] for j in idx]
        cases.append(measure(q,str(m),"all",order))
        if other[0]>=0:
            image=frames[other[0]]
            require(order[0]["clip_id"]==image["clip_id"],"clock scope")
            comparisons.append(dict(query=q["id"],method=m,clip=image["clip_id"],
                            primary_time=order[0]["t_ms"],second_time=image["t_ms"],
                            primary_frame=order[0]["number"],second_frame=image["number"]))
    require(len(cases)==seal["rows"]==len(MODES)*12 and len(comparisons)==18,"coverage")
    for name,data in (("cases.tsv",cases),("scores.tsv",aggregate(cases)),("time.tsv",comparisons)):
        content=tsv(data)
        if save:
            fixed(FOLDER/name,content)
        require((FOLDER/name).read_bytes()==content,"changed metric "+name)
    print("verified",seal["rows"],len(frames),len(comparisons))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("action",choices=["build","score","verify"])
    arg=cli.parse_args().action
    if arg=="build":
        build()
    else:
        verify(arg=="score")
