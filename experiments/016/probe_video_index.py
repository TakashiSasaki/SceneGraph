"""Blind one-hertz retrieval index over all eleven original videos; standalone CPU worker."""
import os
os.environ.update(CUDA_VISIBLE_DEVICES="",OMP_NUM_THREADS="4",OMP_THREAD_LIMIT="4",MKL_NUM_THREADS="4",
                  OPENBLAS_NUM_THREADS="1",TOKENIZERS_PARALLELISM="false",HF_HUB_OFFLINE="1")
from pathlib import Path
from hashlib import sha256
import argparse
from time import perf_counter
import sys
import io
from probe_segments import p
sys.path[:0]=[str(p.EXP/".local/video"),str(p.EXP/".local/encoder"),str(p.EXP.parent/"015")]
import av
import numpy as np
from PIL import Image
from sg_log import lock,write,read,packed
from protocol import require,digest,load

SOURCE=p.EXP/"independent_media"
BATCH=12
PERIOD=1000


def chunks(clip,ref):
    path=SOURCE/clip["path"]
    require(digest(path)==clip["sha256"] and path.stat().st_size==clip["bytes"],"changed source")
    clock=sha256()
    last=-1
    target=0
    group=[]
    with av.open(str(path)) as container:
        stream=container.streams.video[0]
        stream.cctx.thread_count=2
        for i,f in enumerate(container.decode(video=0)):
            require(f.pts is not None and f.time_base and not f.rotation,"timing problem")
            if not i:
                first=f.pts*f.time_base
            ms=round(1000*(f.pts*f.time_base-first))
            require(ms>=last,"out of order")
            clock.update(f"{i} {f.pts} {f.time_base} {ms}\n".encode())
            if ms>=target:
                # Gaps can cover more than one target time. Never duplicate a frame.
                require(last<target,"missed time")
                key=sha256(f"{clip['sha256']}|{i}".encode()).hexdigest()
                rgb=f.to_ndarray(format="rgb24").tobytes()
                row=dict(clip_id=clip["clip_id"],number=i,pts=f.pts,time_base=str(f.time_base),
                         t_ms=ms,target_ms=target,prev_ms=last,key=key,width=f.width,height=f.height,
                         rgb_sha256=sha256(rgb).hexdigest())
                group.append((row,Image.frombytes("RGB",(f.width,f.height),rgb)))
                target=(ms//PERIOD+1)*PERIOD
                if len(group)==BATCH:
                    yield group
                    group=[]
            last=ms
    require(clock.hexdigest()==ref["pts_sha256"] and i+1==ref["frame_count"]
            and str(first)==ref["first"] and last==ref["last_relative_ms"],"inconsistent video")
    if group:
        yield group


def metadata():
    return dict(program=digest(Path(__file__)),source=digest(SOURCE/"sources.json"),
        verification=digest(SOURCE/"verification.json"),weights=digest(p.ASSETS),
        period=PERIOD,batch=BATCH,model=p.SIGLIP,device="cpu",seed=p.SEED,decoder=av.__version__,
        policy="First source frame on or after each integer second. No reference samples or queries in selection.")


def encode(path):
    import torch,transformers
    from transformers import AutoModel,AutoImageProcessor
    torch.set_num_threads(4)
    torch.manual_seed(p.SEED)
    p.check_weights()
    settings=dict(**metadata(),torch=str(torch.__version__),transformers=transformers.__version__)
    if (path/"manifest.json").exists():
        require(read(path/"manifest.json")==settings,"new run required")
    else:
        write(path/"manifest.json",settings)
    source=load(SOURCE/"sources.json")["clips"]
    ref={r["clip_id"]:r for r in load(SOURCE/"verification.json")["videos"]}
    weights=str(p.ROOT/".local/weights/016"/p.SIGLIP)
    proc=AutoImageProcessor.from_pretrained(weights,local_files_only=True)
    model=AutoModel.from_pretrained(weights,local_files_only=True,use_safetensors=True).to("cpu").eval()
    require(all(w.device.type=="cpu" for w in model.parameters()),"not CPU")
    seals=[]
    for clip in source:
        cid=clip["clip_id"]
        store=path/cid
        store.mkdir(exist_ok=True)
        done=store/"complete.json"
        if not done.exists():
            parts=[]
            for idx,group in enumerate(chunks(clip,ref[cid])):
                now=perf_counter()
                records,images=zip(*group)
                base=store/str(idx)
                target=base.with_suffix(".npy")
                receipt=base.with_suffix(".json")
                if receipt.exists():
                    row=read(receipt)
                    require(row["records"]==list(records) and row["sha256"]==digest(target),"stale part")
                else:
                    with torch.inference_mode():
                        data=proc(images=list(images),return_tensors="pt")
                        result=model.get_image_features(**data)
                        vec=torch.nn.functional.normalize(getattr(result,"pooler_output",result).float(),dim=-1).numpy()
                    require(vec.shape==(len(group),768) and np.isfinite(vec).all()
                        and np.allclose(np.linalg.norm(vec,axis=-1),1,atol=1e-4),"invalid vectors")
                    buf=io.BytesIO()
                    np.save(buf,vec,allow_pickle=False)
                    write(target,buf.getvalue())
                    write(receipt,dict(records=records,sha256=digest(target),utc=p.now(),seconds=perf_counter()-now))
                parts.append(dict(file=receipt.name,sha256=digest(receipt),count=len(group)))
                if idx%5==0:
                    print(cid,sum(k["count"] for k in parts),p.now(),flush=True)
            write(done,dict(clip_id=cid,parts=parts,count=sum(r["count"] for r in parts),clock=ref[cid]["pts_sha256"]))
        for part in read(done)["parts"]:
            f=store/part["file"]
            require(digest(f)==part["sha256"] and digest(f.with_suffix(".npy"))==read(f)["sha256"],"part mismatch")
        seals.append(dict(clip_id=cid,sha256=digest(done),count=read(done)["count"]))
        print("done",cid,read(done)["count"],flush=True)
    result=dict(clips=seals,manifest=digest(path/"manifest.json"),total=sum(q["count"] for q in seals))
    if (path/"complete.json").exists():
        require(read(path/"complete.json")==result,"index changed")
    else:
        write(path/"complete.json",result)
    print("Index total",result["total"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    dest=p.run_folder(parser.parse_args().run)
    dest.mkdir(parents=True,exist_ok=True)
    with lock(dest/"writer.lock"):
        encode(dest)
