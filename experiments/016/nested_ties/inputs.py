"""Validate the archived DINO rows and encode only their leading tied crops and 30 full photos."""
from pathlib import Path
from collections import Counter
from time import perf_counter
from math import floor,ceil,isfinite
import gzip
import json
import os
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
LOCAL=HERE/".local"
REPORT=HERE/"reports"
sys.path.insert(0,str(EXP/"nested_video"))
import video_index as v
from video_index import np,read,sha,require,digest,packed,fixed,blob,validate,Image
os.environ["HF_HOME"]=str(LOCAL/"offline")
sys.path.insert(0,str(EXP/"nested_lookup"))
import rank as old

D=EXP/"nested_lookup/reports/d-v1"
CUES=EXP/"nested_cues/reports/v1"
ENGLISH=EXP/"nested_video/rank"
CONDITIONS=("R2-D","R2-geo","R2-low","R2-cap12")
METRICS=("id","detector","large","small","crop_name","full_name","crop_english","full_english",
         "crop_ja","full_ja","crop_wrap","full_wrap","mean_english")
POLICIES=("word","score")
LIMIT=4*12*len(POLICIES)*len(METRICS)


def gzrows(path):
    with gzip.open(path,"rb") as f:
        return [json.loads(b) for b in f]


def approved_text():
    # Only the language artifacts are read. Never load a one-hertz image vector or a temporal score.
    for folder,prompt_file in ((CUES,"plan.json"),(ENGLISH,"prompts.json")):
        seal=read(folder/"complete.json")
        stamps=seal["files"]
        names=(prompt_file,"vectors.npz","tokens.json" if folder==CUES else "batches.json")
        require(all(sha(folder/p)==stamps[p] for p in names),"modified text cache")
    cfg=read(CUES/"plan.json")
    with np.load(CUES/"vectors.npz",allow_pickle=False) as data:
        names=data["text"]
    validate(names,len(cfg["inputs"]))
    start=0
    for batch in read(CUES/"tokens.json"):
        end=start+len(batch["texts"])
        require(batch["start"]==start and cfg["inputs"][start:end]==batch["texts"]
                and digest(blob(text=names[start:end]))==batch["sha"] and max(batch["lengths"])<=64,
                "name vector mismatch")
        start=end
    require(start==len(names),"incomplete names")
    by_text=dict(zip(cfg["inputs"],names,strict=True))
    prompt=read(ENGLISH/"prompts.json")
    with np.load(ENGLISH/"vectors.npz",allow_pickle=False) as data:
        en=data["text"]
    validate(en,len(prompt))
    start=0
    lengths={}
    for batch in read(ENGLISH/"batches.json"):
        end=start+len(batch["keys"])
        require(start==batch["start"] and digest(blob(text=en[start:end]))==batch["sha256"]
                and [x["key"] for x in prompt[start:end]]==batch["keys"],"sentence vector mismatch")
        lengths.update(zip(batch["keys"],batch["token_counts"],strict=True))
        start=end
    require(start==len(en),"incomplete sentences")
    by_sentence={q["key"]:x for q,x in zip(prompt,en,strict=True)}
    require(all(p["key"]==digest(p["text"].encode()) for p in prompt),"sentence id mismatch")
    inventory={q["key"]:q for q in cfg["queries"]}
    question_path=old.MEDIA/"queries.jsonl"
    require(sha(question_path)==old.QUESTION_HASH,"question drift")
    wrap=np.mean([by_text[s].astype("float64") for s in cfg["wrapping"]],axis=0)
    require(len(cfg["wrapping"])==4,"wrong packaging controls")
    vectors={}
    for q in old.stream_rows(question_path):
        key=digest(q["english"].encode())
        row=inventory[key]
        require(row["ja"]==q["name_ja"] and row["en"]==q["name_en"] and lengths[key]<=64,"text mapping")
        vectors[q["id"]]=dict(name=by_text[row["en"]],ja=by_text[row["ja"]],english=by_sentence[key],wrap=wrap)
    require(len(vectors)==len(inventory)==12,"question count")
    return vectors


def rectangles(frame,box):
    w,h=frame["size"]
    if box is None:
        return [0,0,w,h]
    x,y,r,b=box
    require(0<=x<r<=1 and 0<=y<b<=1,"bad rectangle")
    return [floor(x*w),floor(y*h),ceil(r*w),ceil(b*h)]


def signature(hit):
    return [old.terms(hit["label"]),*[hit[k] for k in ("full","cues","broad","wrap")]]


def leading(hits):
    if not hits:
        return []
    return [h for h in hits if h["score"]==hits[0]["score"]]


def prepare(raw=False):
    if raw:
        old.run("d","rank",False)
    frames=old.nested_run.checked()
    photos={}
    for f in frames:
        path=old.base.ROOT/f["path"]
        require(sha(path)==f["sha256"],"wrong photo")
        with Image.open(path) as im:
            photos[f["frame_id"]]=dict(path=f["path"],sha256=f["sha256"],size=list(im.size))
    require(len(photos)==len({p["sha256"] for p in photos.values()})==30,"incomplete or repeated frames")
    regions={}
    def region(fid,box):
        f=photos[fid]
        rect=rectangles(f,box)
        key=digest([f["sha256"],rect])
        regions[key]=dict(frame_id=fid,rect=rect)
        return key
    wides={fid:region(fid,None) for fid in photos}
    raw_obs=gzrows(D/"observations.jsonl.gz")
    obs={r["task_id"]:r for r in raw_obs}
    require(len(raw_obs)==len(obs)==120 and {(r["condition"],r["frame_id"]) for r in raw_obs}==
            {(condition,fid) for condition in CONDITIONS for fid in photos},"source coverage")
    require(all(r["sha256"]==photos[r["frame_id"]]["sha256"] for r in raw_obs),"wrong prediction")
    base_rows=gzrows(D/"rankings.jsonl.gz")
    require(len(base_rows)==1248,"unexpected rank set")
    selected=[r for r in base_rows if (r["scope"],r["form"],r["rule"])==("library","text","container")]
    req={q["id"]:q for q in old.read_queries() if q["form"]=="text"}
    spec=[]
    for row in selected:
        cid=row["condition"]
        q=req[row["id"]]
        require(all(row[k]==v for k,v in q.items()),"mixed query variant")
        evidence=[h for r in raw_obs if r["condition"]==cid for h in old.evidence(r,q,row["rule"])]
        require(old.order(evidence,"library")==row["hits"],"incorrect source ordering")
        items=[]
        for h in leading(row["hits"]):
            n,=[x for x in obs[h["task"]]["nodes"] if x["id"]==h["object_id"]]
            require(n["label"]==h["label"] and n["bbox"]==h["bbox"] and isfinite(n["score"]),"wrong proposal")
            x,y,r,b=h["bbox"]
            items.append(dict(d=n["score"],area=(r-x)*(b-y),word=signature(h),
                              crop=region(h["frame_id"],h["bbox"]),full=wides[h["frame_id"]]))
        require(leading(row["hits"])==row["hits"][:len(items)],"leading group not contiguous")
        spec.append(dict(condition=cid,id=row["id"],packaging=q["intent"]=="container",items=items,
                         parent=digest(row),hits=len(row["hits"])))
    require(len(spec)==48 and {(s["condition"],s["id"]) for s in spec}==
            {(c,k) for c in CONDITIONS for k in req},"missing arm")
    paths=[HERE/"PLAN.md",Path(__file__),EXP/"nested_lookup/rank.py",EXP/"nested_lookup/plans/d.json",
           EXP/"nested_media/inputs/nested.jsonl",EXP/"nested_media/queries.jsonl",EXP/"rerank.py",
           EXP/"nested_video/video_index.py",D/"observations.jsonl.gz",D/"rankings.jsonl.gz",D/"tasks.json",
           CUES/"complete.json",ENGLISH/"complete.json"]
    approved_text()
    cfg=dict(hashes={path.relative_to(EXP).as_posix():sha(path) for path in paths},
             captures=photos,requests=spec,regions=regions,metrics=list(METRICS),policies=list(POLICIES),
             expected=LIMIT,source_conditions=dict(Counter(r["outcome"] for r in raw_obs)))
    return cfg,selected


def encode():
    cfg,_=prepare(True)
    with v.lock(LOCAL/"writer.lock"):
        require(not (REPORT/"index.json").exists(),"index sealed")
        fixed(REPORT/"inputs.json",cfg)
        keys=sorted(cfg["regions"])
        print("planned",len(keys),"regions",sum(len(q["items"]) for q in cfg["requests"]),"top hits",flush=True)
        setup=v.setup()
        require(setup==read(v.OUT/"settings.json")["settings"] and
                read(ENGLISH/"settings.json")["index"]==sha(v.OUT/"complete.json") and
                read(CUES/"plan.json")["index"]==sha(v.OUT/"complete.json") and
                sha(v.OUT/"settings.json")==read(v.OUT/"complete.json")["files"]["settings.json"],
                "different language/vision encoder settings")
        models=v.rerank.init_models(v.MODEL)
        require(all(p.device.type=="cpu" for p in models[1].parameters()),"device")
        arrays=[]
        records=[]
        for start in range(0,len(keys),v.BATCH):
            batch=keys[start:start+v.BATCH]
            path=LOCAL/(str(start)+".npz")
            report=path.with_suffix(".json")
            if not report.exists():
                images=[]
                for key in batch:
                    area=cfg["regions"][key]
                    photo=cfg["captures"][area["frame_id"]]
                    src=old.base.ROOT/photo["path"]
                    require(sha(src)==photo["sha256"],"photo changed")
                    with Image.open(src) as im:
                        images.append(im.crop(area["rect"]).convert("RGB"))
                begin=perf_counter()
                vec=v.rerank.vectors(models,"images",images)
                validate(vec,len(batch))
                fixed(path,blob(images=vec))
                fixed(report,dict(keys=batch,sha=sha(path),elapsed=perf_counter()-begin,utc=v.utc()))
            info=read(report)
            require(info["keys"]==batch and sha(path)==info["sha"],"bad cache")
            with np.load(path,allow_pickle=False) as data:
                arrays.append(data["images"])
            records.append(info)
        vec=np.concatenate(arrays)
        validate(vec,len(keys))
        fixed(REPORT/"vectors.npz",blob(images=vec))
        fixed(REPORT/"index.json",dict(inputs=sha(REPORT/"inputs.json"),vectors=sha(REPORT/"vectors.npz"),
             batches=records,settings=setup,utc=v.utc()))
        print("encoded",len(keys),len(records),flush=True)


def replay(raw=False):
    cfg,rows=prepare(raw)
    seal=read(REPORT/"index.json")
    require(sha(REPORT/"inputs.json")==seal["inputs"] and cfg==read(REPORT/"inputs.json") and
            sha(REPORT/"vectors.npz")==seal["vectors"],"changed inputs or embeddings")
    with np.load(REPORT/"vectors.npz",allow_pickle=False) as data:
        vec=data["images"]
    keys=sorted(cfg["regions"])
    validate(vec,len(keys))
    start=0
    for batch in seal["batches"]:
        end=start+len(batch["keys"])
        require(batch["keys"]==keys[start:end] and digest(blob(images=vec[start:end]))==batch["sha"],"wrong batch")
        start=end
    require(start==len(keys),"incomplete batches")
    return cfg,rows,dict(zip(keys,vec.astype("float64"),strict=True)),approved_text()


if __name__=="__main__":
    encode()
