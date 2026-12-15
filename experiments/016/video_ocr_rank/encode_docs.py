"""Build CPU-only E5 document vectors alongside completed atomic OCR chunks. No references."""
import os
LIMITS = dict(CUDA_VISIBLE_DEVICES="",OMP_THREAD_LIMIT="2",OMP_NUM_THREADS="2",MKL_NUM_THREADS="2",
              OPENBLAS_NUM_THREADS="1",TOKENIZERS_PARALLELISM="false",HF_HUB_OFFLINE="1",
              HF_HUB_DISABLE_TELEMETRY="1",TRANSFORMERS_OFFLINE="1")
os.environ.update(LIMITS)

import argparse
from collections import Counter
from io import BytesIO
from pathlib import Path
import sys
from time import perf_counter,sleep

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from probe_video_rank import images
from probe_video_index import p,lock,write,BATCH
from protocol import digest,require,load,now
os.environ.update(LIMITS)  # probe_video_index has its own settings, so reapply before importing torch.
import numpy as np

INDEX = p.run_folder("video-index-v1")
OCR = p.run_folder("video-ocr-v1")
STORE = HERE/".local"/"v1"
DOCS = STORE/"vectors"


def chunks(frames):
    cursor = 0
    for clip in load(INDEX/"complete.json")["clips"]:
        for offset in range(0,clip["count"],BATCH):
            size = min(BATCH,clip["count"]-offset)
            batch = frames[cursor:cursor+size]
            require(len(batch)==size and all(f["clip_id"]==clip["clip_id"] for f in batch),"wrong clip")
            yield clip["clip_id"]+"-"+str(offset//BATCH),batch
            cursor += size
    require(cursor==len(frames)==3089,"wrong frame count")


def settings(frames):
    plan = load(OCR/"plan.json")
    cfg = plan["config"]
    expected = dict(source=INDEX.name,index=digest(INDEX/"complete.json"),code=digest(p.EXP/"video_ocr.py"),
          support=digest(Path(p.__file__)),ocr=digest(p.OCR),languages="jpn+eng",psm="SPARSE_TEXT",
          angles=list(p.ANGLES),seed=p.SEED)
    require(all(cfg[k]==v for k,v in expected.items()) and
            plan["tasks"]==[[i,f["key"],a] for i,f in enumerate(frames) for a in p.ANGLES],"wrong OCR plan")
    return dict(code=digest(Path(__file__)),ocr_plan=digest(OCR/"plan.json"),index=cfg["index"],
                weights=digest(p.ASSETS),encoder=p.E5,device="cpu",max_threads=2,batch=p.BATCH,
                max_length=512,seed=p.SEED,prefix="passage: ",pooling="masked mean, L2",
                schedule="per OCR chunk in image order, skip empty passages",numpy=np.__version__,python=sys.version)


def source(name,batch):
    path = OCR/(name+".json")
    before = digest(path)
    records = load(path)
    for r,f in zip(records,batch,strict=True):
        require(r["key"]==f["key"] and [v["angle"] for v in r["views"]]==list(p.ANGLES)
                and all(v["seconds"]>=0 and isinstance(v["text"],str) for v in r["views"])
                and r["passage"]==p.doc(v["text"] for v in r["views"]),"invalid OCR chunk")
    require(digest(path)==before,"OCR changed")
    return records,before


def validate(documents,counts,n):
    require(documents.shape==(n,384) and documents.dtype==np.float32 and len(counts)==n
            and np.isfinite(documents).all() and np.allclose(np.linalg.norm(documents,axis=1),1,atol=1e-4)
            and all(c["truncated"]==(c["length"]>512) and 0<=c["unknown"]<=c["length"] for c in counts),
            "E5 shape, norm or token count mismatch")


def read_part(name,records,checksum):
    meta = load(DOCS/(name+".json"))
    vec = DOCS/(name+".npy")
    expected = [r["key"] for r in records if r["passage"]]
    require(meta["keys"]==expected and meta["source"]==checksum and meta["vectors"]==digest(vec),
            "changed OCR or E5 chunk")
    vectors = np.load(vec,allow_pickle=False)
    validate(vectors,meta["counts"],len(expected))
    return vectors,meta


class Encoder:
    def __init__(self):
        import torch
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        torch.manual_seed(p.SEED)
        import transformers
        from transformers import AutoTokenizer,AutoModel
        path = str(p.ROOT/".local/weights/016"/p.E5)
        self.tok = AutoTokenizer.from_pretrained(path,local_files_only=True)
        self.model = AutoModel.from_pretrained(path,local_files_only=True,use_safetensors=True).to("cpu").eval()
        require(all(x.device.type=="cpu" for x in self.model.parameters()) and
                torch.get_num_threads()<=2 and torch.get_num_interop_threads()==1,"CPU configuration")
        self.config = dict(torch=str(torch.__version__),transformers=transformers.__version__,
                           threads=torch.get_num_threads(),interop=torch.get_num_interop_threads())
        self.torch = torch

    def encode(self,records):
        # Same tokenizer, masking, pooling and normalization as probe_eval/rank.py::encode, streamed.
        torch,tok = self.torch,self.tok
        texts = ["passage: "+r["passage"] for r in records if r["passage"]]
        parts,counts = [],[]
        for i in range(0,len(texts),p.BATCH):
            group = texts[i:i+p.BATCH]
            raw = tok(group,padding=False,truncation=False,verbose=False)["input_ids"]
            counts.extend(dict(length=len(t),truncated=len(t)>512,unknown=t.count(tok.unk_token_id)) for t in raw)
            with torch.inference_mode():
                data = tok(group,return_tensors="pt",padding=True,truncation=True,max_length=512)
                mask = data["attention_mask"][...,None]
                result = (self.model(**data).last_hidden_state*mask).sum(1)/mask.sum(1).clamp(min=1)
                parts.append(torch.nn.functional.normalize(result.float(),dim=-1).cpu().numpy())
        vec = np.concatenate(parts) if parts else np.empty((0,384),dtype=np.float32)
        validate(vec,counts,len(texts))
        return vec,counts


def await_ready(path,seconds):
    until = perf_counter()+seconds
    while not path.exists():
        require(perf_counter()<until,"not exported yet, rerun after OCR reaches "+path.name)
        sleep(3)


def verify_ocr(files,n,nonempty):
    require(load(OCR/"complete.json")==dict(plan=digest(OCR/"plan.json"),files=files,total=n,
            nonempty=nonempty),"not the sealed OCR set")


def encode(wait):
    p.check_weights()
    frames,_ = images(INDEX)
    spec = settings(frames)
    encoder = Encoder()
    spec.update(encoder.config)
    manifest = DOCS/"manifest.json"
    if not manifest.exists():
        write(manifest,dict(config=spec,start=now()))
    require(load(manifest)["config"]==spec,"different encoder or source")
    files,parts,total,positive = {},{},0,0
    for index,(name,batch) in enumerate(chunks(frames)):
        dest = DOCS/(name+".json")
        await_ready(OCR/dest.name,wait)
        records,sha = source(name,batch)
        files[dest.name] = sha
        if not dest.exists():
            start = perf_counter()
            vec,counts = encoder.encode(records)
            stream = BytesIO()
            np.save(stream,vec,allow_pickle=False)
            write(dest.with_suffix(".npy"),stream.getvalue())
            write(dest,dict(source=sha,keys=[r["key"] for r in records if r["passage"]],counts=counts,
                        vectors=digest(dest.with_suffix(".npy")),seconds=perf_counter()-start))
        vec,_ = read_part(name,records,sha)
        parts[dest.name] = digest(dest)
        total += len(records)
        positive += len(vec)
        if index%8==0:
            print(name,total,positive,now(),flush=True)
    await_ready(OCR/"complete.json",wait)
    verify_ocr(files,total,positive)
    require(settings(frames)=={k:v for k,v in spec.items() if k not in encoder.config},"source changed")
    result = dict(manifest=digest(manifest),ocr=digest(OCR/"complete.json"),parts=parts,total=total,
                  nonempty=positive)
    if not (DOCS/"complete.json").exists():
        write(DOCS/"complete.json",result)
    require(load(DOCS/"complete.json")==result,"different embedding checksums")
    print("Sealed",total,positive,now())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait",type=int,default=0,help="maximum seconds to wait per uncommitted OCR file")
    args = parser.parse_args()
    require(DOCS.resolve()==DOCS,"unexpected vector path")
    DOCS.mkdir(parents=True,exist_ok=True)
    with lock(DOCS/"writer.lock"):
        encode(args.wait)
