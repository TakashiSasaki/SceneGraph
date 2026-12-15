"""Offline CPU retrieval. The scoring program is never imported by this module."""
import os
for name, value in {"CUDA_VISIBLE_DEVICES":"", "OMP_THREAD_LIMIT":"1", "OMP_NUM_THREADS":"2",
                    "MKL_NUM_THREADS":"2", "OPENBLAS_NUM_THREADS":"1", "HF_HUB_OFFLINE":"1",
                    "HF_HUB_DISABLE_TELEMETRY":"1", "TOKENIZERS_PARALLELISM":"false",
                    "TRANSFORMERS_OFFLINE":"1"}.items():
    os.environ[name] = value

import argparse
from collections import Counter
import gc
from hashlib import sha256
import sys
from time import perf_counter
import unicodedata

import numpy as np
from PIL import Image

from protocol import (HERE, EXP, ROOT, ASSETS, OCR, SAMPLES, QUESTIONS, LANGS, METHODS,
                      BATCH, SEED, ANGLES, SIGLIP, E5, require, digest, packed, load, rows,
                      create, run_folder, now, prompts, inventory, pixels, verified_plan)


def lexical_units(text):
    txt = "".join(c for c in unicodedata.normalize("NFKC",text).casefold() if c.isalnum())
    return {txt[i:i+2] for i in range(len(txt)-1)}


def literal(query, passage):
    x,y = lexical_units(query), lexical_units(passage)
    return 2*len(x & y)/(len(x)+len(y)) if x and y else 0.


def ordered(scores):
    require(all(np.isfinite(x) for x in scores.values()), "non-finite score")
    return sorted(scores, key=lambda key:(-scores[key],key))


def fuse(*orders):
    scores = Counter()
    for order in orders:
        for rank, key in enumerate(order,1):
            scores[key] += 1/(60+rank)
    return dict(scores)


def doc(views):
    """Join OCR strings once per identical line in angle and reading order."""
    tokens = {}
    for text in views:
        for line in text.splitlines():
            clean = " ".join(unicodedata.normalize("NFKC",line).split())
            if any(c.isalnum() for c in clean):
                tokens.setdefault(clean.casefold(),clean)
    return "\n".join(tokens.values())


def all_scores(inputs, prompts_, passages, image_vectors, text_vectors, docs, e5_queries):
    """Return full rankings. Empty OCR documents cannot acquire a text rank."""
    keys = sorted(inputs)
    require(keys == list(inputs) and set(keys) == set(passages), "unordered or unpaired images")
    keep = [k for k in keys if passages[k]]
    require(len(keep) == len(docs), "wrong OCR vector count")
    for qi, q in enumerate(prompts_):
        # Matched control: the same blind order for both versions of this question.
        blind = {k:int(sha256(f"{SEED}|{q['query_id']}|{k}".encode()).hexdigest()[:12],16) for k in keys}
        scores = {"hash":blind}
        for lang in LANGS:
            image = dict(zip(keys, (image_vectors @ text_vectors[lang][qi]).tolist(), strict=True))
            embedded = (dict(zip(keep,(docs @ e5_queries[lang][qi]).tolist(),strict=True)) if keep else {})
            lex = {key:score for key in keep if (score:=literal(q[lang],passages[key]))>0}
            scores.update({f"siglip_{lang}":image, f"e5_{lang}":embedded,
                           f"literal_{lang}":lex, f"fusion_{lang}":fuse(ordered(image),ordered(embedded))})
        for method in METHODS:
            values = scores[method]
            order = ordered(values)
            yield dict(query_id=q["query_id"],form=q["form"],method=method,
                       order=order,scores=[values[k] for k in order])


def check_weights():
    meta = load(ASSETS)
    require({a["repo"] for a in meta} == {SIGLIP,E5},"wrong encoder inventory")
    for entry in meta:
        for f in entry["files"]:
            path = ROOT/f["path"]
            require(path.stat().st_size == f["size"] and digest(path) == f["sha256"], "wrong encoder weights")
    for f in load(OCR)["files"]:
        path = EXP/".local/tessdata"/f["name"]
        require(path.stat().st_size == f["size"] and digest(path) == f["sha256"], "wrong OCR weights")


def read_text(points, tess):
    records = []
    for key,path in points.items():
        image = pixels(path,key)
        evidence = []
        for angle in ANGLES:
            im = image if not angle else image.transpose(
                Image.Transpose.ROTATE_90 if angle == 90 else Image.Transpose.ROTATE_270)
            with tess.PyTessBaseAPI(path=str(EXP/".local/tessdata"),lang="jpn+eng",
                                    psm=tess.PSM.SPARSE_TEXT) as api:
                api.SetImage(im)
                api.Recognize()
                evidence.append(dict(angle=angle, text=api.GetUTF8Text() or ""))
        records.append(dict(key=key, views=evidence, passage=doc(x["text"] for x in evidence)))
        if len(records)%6 == 0:
            print("OCR",len(records),flush=True)
    return records


def encode(folder, repo, sets, points, timing):
    """Match rerank.py pooling and padding without importing its development inputs."""
    import torch
    from transformers import AutoImageProcessor,AutoModel,AutoTokenizer
    start = perf_counter()
    path = str(ROOT/".local/weights/016"/repo)
    tok = AutoTokenizer.from_pretrained(path,local_files_only=True)
    model = AutoModel.from_pretrained(path,local_files_only=True, use_safetensors=True).to("cpu").eval()
    require(all(p.device.type == "cpu" for p in model.parameters()),"CPU only")
    if repo == SIGLIP:
        proc = AutoImageProcessor.from_pretrained(path,local_files_only=True)
        require(tok.eos_token_id == tok.pad_token_id and tok.pad_token_id < model.config.text_config.vocab_size,
                "SigLIP padding differs from rerank.py")
    timing[repo+"_load"] = perf_counter()-start
    vectors, token_counts = {}, {}
    for name,items in sets.items():
        start = perf_counter()
        if not items:
            vectors[name] = np.empty((0,model.config.hidden_size),dtype=np.float32)
            token_counts[name] = []
        else:
            parts, counts = [], []
            for offset in range(0,len(items),BATCH):
                batch = items[offset:offset+BATCH]
                with torch.inference_mode():
                    if name == "images":
                        data = proc(images=[pixels(points[k],k) for k in batch],return_tensors="pt")
                        result = model.get_image_features(**data)
                    else:
                        limit = 64 if repo==SIGLIP else 512
                        raw = tok(batch,padding=False,truncation=False,verbose=False)["input_ids"]
                        counts.extend(dict(length=len(t),truncated=len(t)>limit,unknown=t.count(tok.unk_token_id))
                                      for t in raw)
                        data = tok(batch,return_tensors="pt",padding="max_length" if repo==SIGLIP else True,
                                   truncation=True,max_length=limit)
                        if repo == SIGLIP:
                            require(int(data["input_ids"].max()) < model.config.text_config.vocab_size,
                                    "unexpected tokenizer IDs")
                            result = model.get_text_features(**{k:v for k,v in data.items()
                                                               if k in ("input_ids","attention_mask")})
                        else:
                            mask = data["attention_mask"][...,None]
                            result = (model(**data).last_hidden_state*mask).sum(1)/mask.sum(1).clamp(min=1)
                    if hasattr(result,"pooler_output"):
                        result = result.pooler_output
                    v = torch.nn.functional.normalize(result.float(),dim=-1).cpu().numpy()
                    require(len(v)==len(batch) and np.isfinite(v).all()
                            and np.allclose(np.linalg.norm(v,axis=1),1,atol=1e-4),"bad embeddings")
                    parts.append(v)
            vectors[name] = np.concatenate(parts,axis=0)
            if name!="images":
                token_counts[name] = counts
        with (folder/(name+".npy")).open("xb") as f:
            np.save(f,vectors[name],allow_pickle=False)
        timing[name] = perf_counter()-start
        print(name,vectors[name].shape,flush=True)
    return vectors, token_counts


def run(name):
    begin = perf_counter()
    start = now()
    plan = verified_plan()
    points = inventory(SAMPLES)
    qs = prompts(rows(QUESTIONS),rows(HERE/"english.jsonl"))
    require(list(points)==plan["configuration"]["image_sha256"], "media changed")
    check_weights()
    folder = run_folder(name)
    folder.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(EXP/".local/ocr"),str(EXP/".local/encoder")]
    import tesserocr as tess
    import torch
    import transformers
    torch.set_num_threads(2)
    torch.manual_seed(SEED)
    create(folder/"manifest.json",dict(run=name,start_jst=start,device="cpu",plan_sha256=digest(HERE/"plan.json"),
           image_order=list(points), query_order=[[q["query_id"],q["form"]] for q in qs],
           versions=dict(python=sys.version,torch=torch.__version__,transformers=transformers.__version__,
                         tesserocr=tess.__version__,tesseract=tess.tesseract_version(),numpy=np.__version__)))
    timing = {}
    t = perf_counter()
    ocr = read_text(points,tess)
    timing["ocr"] = perf_counter()-t
    create(folder/"ocr.jsonl",b"".join(packed(r) for r in ocr))
    passages = {r["key"]:r["passage"] for r in ocr}
    docs = [k for k in points if passages[k]]
    create(folder/"document_order.json",docs)
    visual, sv = encode(folder,SIGLIP,{"images":list(points),
                         **{"siglip_"+k:[q[k] for q in qs] for k in LANGS}},points,timing)
    gc.collect()
    text, tv = encode(folder,E5,{"documents":["passage: "+passages[k] for k in docs],
                         **{"e5_"+k:["query: "+q[k] for q in qs] for k in LANGS}},points,timing)
    create(folder/"tokens.json",{**sv,**tv})
    t = perf_counter()
    output = list(all_scores(points,qs,passages,visual["images"],
                        {k:visual["siglip_"+k] for k in LANGS},text["documents"],
                        {k:text["e5_"+k] for k in LANGS}))
    require(len(output) == len(METHODS)*len(qs), "missing ranking")
    create(folder/"rankings.jsonl",b"".join(packed(r) for r in output))
    timing["rank"] = perf_counter()-t
    require(plan == verified_plan(), "protocol changed mid-run")
    checks = {p.name:digest(p) for p in folder.iterdir() if p.is_file()}
    create(folder/"complete.json",dict(files=checks, finished_jst=now(),durations_s=timing,
           total_s=perf_counter()-begin, nonempty_ocr=len(docs), rankings=len(output)))
    print("Frozen rankings",digest(folder/"complete.json"),flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    run(parser.parse_args().run_id)
