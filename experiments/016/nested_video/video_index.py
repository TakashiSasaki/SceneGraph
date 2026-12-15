"""Offline 1 Hz full-frame SigLIP index. No query, cutoff or annotated frame is read here."""
import os
from pathlib import Path
import sys
import io
import gzip
import json
from time import perf_counter
from hashlib import sha256

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
MEDIA=EXP/"nested_media"
LOCAL=HERE/".local"
OUT=HERE/"index"
os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="2",OMP_THREAD_LIMIT="2",
                  MKL_NUM_THREADS="2",OPENBLAS_NUM_THREADS="1",TOKENIZERS_PARALLELISM="false",
                  HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HOME=str(LOCAL/"offline"))
sys.path[:0]=[str(EXP),str(EXP/".local/video")]
import rerank
import av
import numpy as np
from PIL import Image
from sg_log import digest,sha,write,read,packed,lock,utc

MODEL="google/siglip-base-patch16-224"
PERIOD=1000
BATCH=12


def require(value,message):
    if not value:
        raise ValueError(message)


def fixed(path,contents):
    data=contents if isinstance(contents,bytes) else packed(contents)+b"\n"
    if not path.exists():
        write(path,data)
    require(sha(path)==digest(data),"changed frozen file "+path.name)


def blob(**arrays):
    buff=io.BytesIO()
    np.savez_compressed(buff,**arrays)
    return buff.getvalue()


def validate(vec,n):
    require(vec.dtype==np.float32 and vec.shape==(n,768) and np.isfinite(vec).all()
            and np.allclose(np.linalg.norm(vec,axis=1),1,atol=1e-4),"bad vectors")


def setup():
    import torch
    import transformers
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    require(torch.get_num_threads()==2 and os.environ["CUDA_VISIBLE_DEVICES"]=="","device restriction")
    asset,=[m for m in read(rerank.META) if m["repo"]==MODEL]
    for f in asset["files"]:
        require(sha(rerank.ROOT/f["path"])==f["sha256"],"model file changed")
    return dict(model=asset,device="cpu",torch=str(torch.__version__),transformers=transformers.__version__,
                numpy=np.__version__,batch=BATCH,threads=2,seed=20261215,
                encoder=sha(EXP/"rerank.py"))


def sources():
    # Reduce attribution metadata to decoding fields. Never pass a title or sample schedule.
    clips=[]
    for line in (MEDIA/"attribution.jsonl").read_bytes().splitlines():
        r=json.loads(line)
        clips.append({k:r[k] for k in ("clip_id","file","bytes","sha256")})
    clocks={r["clip_id"]:r for r in read(MEDIA/"verification.json")["videos"]}
    require(len(clips)==len(clocks)==3 and {c["clip_id"] for c in clips}==clocks.keys(),"capture count")
    return [(c,clocks[c["clip_id"]]) for c in clips]


def chunks(clip,clock):
    # Same first-on-or-after policy and key as probe_video_index. Two verified 4 ms PTS
    # reversals in n03 are preserved. Check the running maximum, never select twice.
    path=(MEDIA/".local"/clip["file"]).resolve()
    require(path.parent==MEDIA/".local" and sha(path)==clip["sha256"] and path.stat().st_size==clip["bytes"],
            "original changed")
    target=0
    previous=high=-1
    regressions=[]
    trace=sha256()
    batch=[]
    with av.open(str(path)) as container:
        container.streams.video[0].codec_context.thread_count=2
        for i,f in enumerate(container.decode(video=0)):
            require(f.pts is not None and f.time_base and not f.rotation,"bad PTS")
            if i==0:
                first=f.pts*f.time_base
            ms=round(1000*(f.pts*f.time_base-first))
            trace.update(f"{i} {f.pts} {f.time_base} {ms}\n".encode())
            if ms<previous:
                regressions.append(dict(frame=i,previous_ms=previous,current_ms=ms))
            if ms>=target:
                require(high<target,"not first decoded frame for second")
                rgb=f.to_ndarray(format="rgb24").tobytes()
                record=dict(clip_id=clip["clip_id"],number=i,t_ms=ms,pts=f.pts,time_base=str(f.time_base),
                            target_ms=target,prev_max_ms=high,width=f.width,height=f.height,
                            key=digest(f"{clip['sha256']}|{i}".encode()),rgb_sha256=digest(rgb))
                batch.append((record,Image.frombytes("RGB",(f.width,f.height),rgb)))
                target=(ms//PERIOD+1)*PERIOD
                if len(batch)==BATCH:
                    yield batch
                    batch=[]
            previous=ms
            high=max(high,ms)
    require(i+1==clock["frames"] and trace.hexdigest()==clock["clock_sha256"] and
            str(first)==clock["first"] and previous==clock["last_ms"] and
            regressions==clock["regressions_after_samples"],"different timeline")
    if batch:
        yield batch


def encode():
    with lock(LOCAL/"writer.lock"):
        require(not (OUT/"complete.json").exists(),"already indexed, use verify")
        settings=setup()
        inventory=sources()
        cfg=dict(settings=settings,program=sha(Path(__file__)),decoder=av.__version__,
                 media=inventory,period=PERIOD,policy="first PTS at or after each integer second, no repeats")
        fixed(OUT/"settings.json",cfg)
        records=[]
        vecs=[]
        receipts=[]
        models=None
        for clip,clock in inventory:
            for idx,group in enumerate(chunks(clip,clock)):
                rows,images=zip(*group)
                base=LOCAL/"batches"/clip["clip_id"]/str(idx)
                part=base.with_suffix(".json")
                ar=base.with_suffix(".npz")
                if not part.exists():
                    if models is None:
                        models=rerank.init_models(MODEL)
                        require(all(p.device.type=="cpu" for p in models[1].parameters()),"non CPU")
                    begin=perf_counter()
                    vec=rerank.vectors(models,"images",list(images))
                    validate(vec,len(rows))
                    fixed(ar,blob(images=vec))
                    fixed(part,dict(index=len(records),count=len(rows),utc=utc(),rows=digest(rows),sha256=sha(ar),
                                    seconds=perf_counter()-begin))
                rec=read(part)
                require(rec["index"]==len(records) and rec["count"]==len(rows) and
                        rec["rows"]==digest(rows) and rec["sha256"]==sha(ar),"changed prior batch")
                with np.load(ar,allow_pickle=False) as obj:
                    vec=obj["images"]
                validate(vec,len(rows))
                receipts.append(rec)
                vecs.append(vec)
                records.extend(rows)
                if not idx%10:
                    print(clip["clip_id"],len(records),utc(),flush=True)
        fixed(OUT/"frames.json.gz",gzip.compress(packed(records),mtime=0))
        fixed(OUT/"vectors.npz",blob(images=np.concatenate(vecs)))
        fixed(OUT/"batches.json",receipts)
        keys=("settings.json","frames.json.gz","vectors.npz","batches.json")
        fixed(OUT/"complete.json",dict(count=len(records),utc=utc(),files={k:sha(OUT/k) for k in keys}))
        print("indexed",len(records),len(receipts),flush=True)


def load(original=False):
    seal=read(OUT/"complete.json")
    require(all(sha(OUT/k)==v for k,v in seal["files"].items()),"changed index")
    cfg=read(OUT/"settings.json")
    require(cfg["program"]==sha(Path(__file__)) and cfg["settings"]["encoder"]==sha(EXP/"rerank.py")
            and digest(cfg["media"])==digest(sources()),"source metadata changed")
    records=json.loads(gzip.decompress((OUT/"frames.json.gz").read_bytes()))
    with np.load(OUT/"vectors.npz",allow_pickle=False) as obj:
        vec=obj["images"]
    validate(vec,len(records))
    require(len(records)==seal["count"]==len({r["key"] for r in records}),"index count")
    n=0
    for clip,clock in sources():
        target=0
        items=[r for r in records if r["clip_id"]==clip["clip_id"]]
        for r in items:
            require(r["target_ms"]==target and r["prev_max_ms"]<target<=r["t_ms"] and
                    r["key"]==digest(f"{clip['sha256']}|{r['number']}".encode()),"timing mismatch")
            target=(r["t_ms"]//PERIOD+1)*PERIOD
        require(target>clock["last_ms"],"missing end of video")
        n+=len(items)
        if original:
            require(items==[rec for group in chunks(clip,clock) for rec,_ in group],"RGB, clock or frame mismatch")
    require(n==len(records),"unknown frame")
    n=0
    for rec in read(OUT/"batches.json"):
        end=n+rec["count"]
        require(n==rec["index"] and digest(records[n:end])==rec["rows"] and
                digest(blob(images=vec[n:end]))==rec["sha256"],"batch mismatch")
        n=end
    require(n==len(records),"incomplete batches")
    return records,vec


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["encode","verify","decode"])
    action=cli.parse_args().action
    if action=="encode":
        encode()
    else:
        print("verified",len(load(action=="decode")[0]))
