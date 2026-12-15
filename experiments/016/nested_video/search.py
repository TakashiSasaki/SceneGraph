"""Seal all 36 global searches before any reference frames or annotations are joined."""
import argparse
import json
import gzip
from pathlib import Path
from time import perf_counter
from video_index import (HERE, LOCAL, MEDIA, OUT, MODEL, BATCH, setup, validate,
                         fixed, lock, digest, sha, packed, load, blob, read, require, rerank, np, utc)

RANK=HERE/"rank"
FORMS=("text","alternate","english")
FIELDS={"id","clip_id","visible_frames","parent_frames","context_frames","status","cutoff_ms",
        "name_en","name_ja","cues_en","note",*FORMS}


def strip(questions):
    # Every slot is a fully independent UTF-8 string. Hash order removes capture and task order.
    data=[]
    for q in questions:
        require(set(q)==FIELDS,"unexpected fields")
        for field in FORMS:
            text=q[field]
            require(type(text) is str and text.strip()==text and text,"empty query")
            data.append(dict(key=digest(text.encode("utf-8")),text=text))
    require(len(data)==36==len({r["key"] for r in data}),"unexpected number of distinct questions")
    return sorted(data,key=lambda r:r["key"])


def questions():
    return strip([json.loads(line) for line in (MEDIA/"queries.jsonl").read_bytes().splitlines()])


def query_vectors(prompts):
    fixed(RANK/"prompts.json",prompts)
    settings=setup()
    require(settings==read(OUT/"settings.json")["settings"],"different encoders")
    models=rerank.init_models(MODEL)
    require(all(p.device.type=="cpu" for p in models[1].parameters()),"non CPU")
    arrays=[]
    batches=[]
    for start in range(0,len(prompts),BATCH):
        batch=prompts[start:start+BATCH]
        inputs=[r["text"] for r in batch]
        begin=perf_counter()
        vec=rerank.vectors(models,"captions",inputs)
        validate(vec,len(batch))
        raw=models[0](inputs,padding=False,truncation=False)["input_ids"]
        batches.append(dict(start=start,keys=[r["key"] for r in batch],sha256=digest(blob(text=vec)),
                            token_counts=[len(row) for row in raw],pad=models[0].pad_token_id,
                            eos=models[0].eos_token_id,seconds=perf_counter()-begin))
        arrays.append(vec)
    return np.concatenate(arrays),batches


def retrieve(keys,matrix,ids,text):
    # Deliberately no frame number, timestamp, video identifier or question semantics here.
    require(len(set(keys))==len(keys)>0 and len(set(ids))==len(ids)>0,"duplicate row")
    validate(matrix,len(keys))
    validate(text,len(ids))
    features=matrix.astype("float64")
    tie=np.asarray(keys)
    output=[]
    for key,row in zip(ids,text,strict=True):
        scores=features@row.astype("float64")
        order=np.lexsort((tie,-scores))
        output.append(dict(key=key,order=[keys[i] for i in order],scores=scores[order].tolist(),
                           top_ties=int((scores==scores[order[0]]).sum())))
    return output


def ordered(frames,vectors,prompts,queries):
    # Shuffle by opaque digest so that even the order of target columns carries no time hint.
    ix=sorted(range(len(frames)),key=lambda i:frames[i]["key"])
    return retrieve([frames[i]["key"] for i in ix],vectors[ix],[p["key"] for p in prompts],queries)


def settings():
    return dict(program=sha(Path(__file__)),index=sha(OUT/"complete.json"),scope="all recordings, full durations",
                controls=["earliest","latest","middle","hash"],forms=list(FORMS),
                primary="same clip within 1000 ms of any designated frame",margins_ms=[1000,3000],
                top=[1,3,10],suppression_ms=[0,3000],retrieval="cosine float64 on normalized float32 vectors")


def rank():
    with lock(LOCAL/"writer.lock"):
        require(not (RANK/"complete.json").exists(),"rankings sealed, use verify")
        frames,vectors=load()
        fixed(RANK/"settings.json",settings())
        prompts=questions()
        if not (RANK/"batches.json").exists():
            queries,batches=query_vectors(prompts)
            fixed(RANK/"vectors.npz",blob(text=queries))
            fixed(RANK/"batches.json",batches)
        require(read(RANK/"prompts.json")==prompts,"changed text")
        with np.load(RANK/"vectors.npz",allow_pickle=False) as obj:
            queries=obj["text"]
        results=ordered(frames,vectors,prompts,queries)
        keys=("settings.json","prompts.json","vectors.npz","batches.json","order.json.gz")
        fixed(RANK/"order.json.gz",gzip.compress(packed(results),mtime=0))
        fixed(RANK/"complete.json",dict(files={k:sha(RANK/k) for k in keys},utc=utc(),queries=len(results)))
        print("ranked",len(results),len(frames),flush=True)


def replay():
    frames,vec=load()
    seal=read(RANK/"complete.json")
    require(all(sha(RANK/k)==v for k,v in seal["files"].items()) and
            read(RANK/"settings.json")==settings(),"changed ranking setup")
    prompts=questions()
    require(prompts==read(RANK/"prompts.json"),"input text differs")
    with np.load(RANK/"vectors.npz",allow_pickle=False) as obj:
        text=obj["text"]
    n=0
    for b in read(RANK/"batches.json"):
        end=n+len(b["keys"])
        require(n==b["start"] and b["keys"]==[r["key"] for r in prompts[n:end]]
                and digest(blob(text=text[n:end]))==b["sha256"],"text batch mismatch")
        n=end
    require(n==len(text),"missing queries")
    rows=json.loads(gzip.decompress((RANK/"order.json.gz").read_bytes()))
    require(len(rows)==seal["queries"] and digest(rows)==digest(ordered(frames,vec,prompts,text)),"rank differs")
    return frames,rows


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("rank","verify"))
    if parser.parse_args().action=="rank":
        rank()
    else:
        frames,rows=replay()
        print("replayed",len(rows),len(frames))
