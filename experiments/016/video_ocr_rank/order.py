"""Blind supplementary retrieval over the one-hertz OCR/visual index. No reference data here."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from encode_docs import (INDEX,OCR,STORE,DOCS,HERE,np,p,load,lock,write,digest,require,images,settings,
                         source,read_part,chunks,verify_ocr)
from probe_segments import SOURCE,setup
from protocol import LANGS,packed

RANKS = STORE/"orders"
BASES = ("siglip","literal","e5")
FUSIONS = dict(fusion=("siglip","e5"),image_literal=("siglip","literal"),
               ocr_both=("literal","e5"),all_three=("siglip","literal","e5"))
METHODS = ["hash"]+[base+"_"+lang for lang in LANGS for base in (*BASES,*FUSIONS)]
WARNING = p.ROOT/".local/scenegraph-jobs/video-ocr-v1.err"


def query_vectors():
    prompts,keys = setup()
    manifest = load(SOURCE/"manifest.json")
    require(len(prompts)==72 and manifest["run"]==SOURCE.name and manifest["device"]=="cpu"
            and manifest["plan_sha256"]==digest(p.HERE/"plan.json") and
            manifest["query_order"]==[[q["query_id"],q["form"]] for q in prompts],"wrong query order")
    projected = {}
    for lang in LANGS:
        for model,size in (("siglip",768),("e5",384)):
            key = model+"_"+lang
            path = SOURCE/(key+".npy")
            require(digest(path)==load(SOURCE/"complete.json")["files"][path.name],"query digest mismatch")
            vectors = np.load(path,allow_pickle=False)
            require(vectors.shape==(len(prompts),size) and vectors.dtype==np.float32 and np.isfinite(vectors).all()
                    and np.allclose(np.linalg.norm(vectors,axis=1),1,atol=1e-4),"query embedding mismatch")
            projected[key] = vectors
    return prompts,keys,projected


def collect(frames):
    sealed = load(DOCS/"complete.json")
    manifest = DOCS/"manifest.json"
    require(sealed["manifest"]==digest(manifest) and sealed["ocr"]==digest(OCR/"complete.json"),
            "changed E5 source")
    cfg = load(manifest)["config"]
    versions = load(SOURCE/"manifest.json")["versions"]
    require(cfg==dict(**settings(frames),threads=2,interop=1,**{k:versions[k] for k in ("torch","transformers")}),
            "different E5 implementation or weights")
    files,parts = {},{}
    passages,documents,ledger = {},[],[]
    n = 0
    for name,batch in chunks(frames):
        records,sha = source(name,batch)
        part = name+".json"
        files[part],parts[part] = sha,digest(DOCS/part)
        vectors,meta = read_part(name,records,sha)
        j = 0
        for i,(row,f) in enumerate(zip(records,batch,strict=True)):
            text = row["passage"]
            passages[row["key"]] = text
            item = dict(index=len(ledger),key=row["key"],clip=f["clip_id"],t_ms=f["t_ms"],
                        source_frame=f["number"],rgb_sha256=f["rgb_sha256"],chunk=part,row=i,
                        ocr_sha256=sha,passage_sha256=sha256(text.encode()).hexdigest(),chars=len(text),
                        nonempty=bool(text),angles=[v["angle"] for v in row["views"]],
                        confidence=[v["mean_conf"] for v in row["views"]],document_row=None,tokens=None)
            if text:
                item.update(document_row=j,tokens=meta["counts"][j])
                j += 1
            ledger.append(item)
        require(j==len(vectors),"unmatched documents")
        documents.append(vectors)
        n += j
    verify_ocr(files,len(ledger),n)
    require(sealed["parts"]==parts and sealed["total"]==len(ledger)==len(passages)==3089
            and sealed["nonempty"]==n and 0<n<=len(ledger),"unsealed vector parts")
    return ledger,passages,np.concatenate(documents)


def warning():
    raw = WARNING.read_bytes()
    return dict(path=WARNING.relative_to(p.ROOT).as_posix(),sha256=sha256(raw).hexdigest(),
                messages=Counter(raw.decode("utf-8","replace").splitlines()),resolved=False,
                scope="Native OCR stderr lacks per-frame and per-angle identifiers. Effects unknown.")


def inputs():
    p.check_weights()
    frames,vectors = images(INDEX)
    prompts,keys,query = query_vectors()
    ledger,text,documents = collect(frames)
    return dict(frames=frames,ledger=ledger,passages=text,docs=documents,visual=vectors.astype(np.float64),
                prompts=prompts,registered_keys=keys,queries=query)


def spec():
    return dict(schema=1,exploratory=True,device="CPU",scope="Additional retrieval over all 3089 one-hertz frames",
         implementation={str(f.relative_to(p.EXP).as_posix()):digest(f) for f in
                  [Path(__file__),HERE/"encode_docs.py",p.EXP/"probe_video_rank.py",p.EXP/"probe_segments.py",
                   p.EXP/"probe_video_index.py",p.EXP/"video_ocr.py",p.HERE/"rank.py",p.HERE/"protocol.py"]},
         methods=METHODS,fusions={k:list(v) for k,v in FUSIONS.items()},rrf_offset=60,seed=p.SEED,
         ordering="descending score then ascending frame key",literal="positive 2-gram Dice only",
         e5="nonempty jpn+eng OCR, 0,90,270 degrees, unique normalized lines",
         input_seals={folder.name:digest(folder/"complete.json") for folder in (SOURCE,INDEX,OCR,DOCS)},
         warning=warning(),queries_sha256=digest(p.QUESTIONS),english_sha256=digest(p.HERE/"english.jsonl"))


def literal_score(a,b):
    return 2*len(a & b)/(len(a)+len(b)) if a and b else 0.


def prompt_orders(keys,keep,visual,docs,units,q,query):
    """Return one prompt at a time. Index keys are opaque and equivalent to the image-only tie break."""
    scores = {"hash":{k:int(sha256(f"{p.SEED}|{q['query_id']}|{k}".encode()).hexdigest()[:12],16)
                      for k in keys}}
    for lang in LANGS:
        words = p.lexical_units(q[lang])
        image = visual@query["siglip_"+lang].astype(np.float64)
        embedded = docs@query["e5_"+lang]
        raw = dict(siglip=dict(zip(keys,image.tolist(),strict=True)),
                   literal={k:s for k in keep if (s:=literal_score(words,units[k]))>0},
                   e5=dict(zip(keep,embedded.tolist(),strict=True)))
        orders = {k:p.ordered(v) for k,v in raw.items()}
        for name,parts in FUSIONS.items():
            raw[name] = p.fuse(*(orders[k] for k in parts))
        scores.update({k+"_"+lang:v for k,v in raw.items()})
    lookup = {k:i for i,k in enumerate(keys)}
    require(len(lookup)==len(keys) and set(scores)==set(METHODS),"incomplete scoring pool")
    for method in METHODS:
        table = scores[method]
        order = p.ordered(table)
        yield dict(query_id=q["query_id"],form=q["form"],method=method,order=[lookup[k] for k in order],
                   scores=[table[k] for k in order])


def batches(data):
    keys = [f["key"] for f in data["frames"]]
    require(keys==list(data["passages"]),"OCR/image join changed")
    keep = [k for k in keys if data["passages"][k]]
    units = {k:p.lexical_units(data["passages"][k]) for k in keep}
    for i,q in enumerate(data["prompts"]):
        groups = prompt_orders(keys,keep,data["visual"],data["docs"],units,q,
                               {k:v[i] for k,v in data["queries"].items()})
        yield f"{i:03}.jsonl",groups


def confirm_or_write(path,raw,verify):
    if not verify and not path.exists():
        write(path,raw)
    require(path.read_bytes()==raw,"ranking differs at "+path.name)
    return sha256(raw).hexdigest()


def seal(data,verify):
    start = spec()
    stamp = {}
    for key,body in (("spec.json",packed(start)),("ledger.jsonl",b"".join(map(packed,data["ledger"])))):
        stamp[key] = confirm_or_write(RANKS/key,body,verify)
    n = 0
    for label,items in batches(data):
        payload = b"".join(packed(r) for r in items)
        require(payload.count(b"\n")==len(METHODS),"missing methods")
        stamp[label] = confirm_or_write(RANKS/label,payload,verify)
        n += len(METHODS)
    require(n==72*len(METHODS) and spec()==start,"changed inputs or incomplete calculation")
    completed = dict(files=stamp,orders=n,frames=len(data["frames"]),nonempty=len(data["docs"]))
    confirm_or_write(RANKS/"complete.json",packed(completed),verify)
    return completed


def generate():
    require(RANKS.resolve()==RANKS,"unexpected ranking path")
    RANKS.mkdir(parents=True,exist_ok=True)
    with lock(RANKS/"writer.lock"):
        end = seal(inputs(),False)
        print("Sealed",end["orders"],"rankings for",end["frames"],"images,",end["nonempty"],"OCR texts")


if __name__=="__main__":
    generate()
