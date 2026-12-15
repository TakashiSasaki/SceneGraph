"""Load and validate the old inference only. Do not read the answer key or start any model."""
import os
for key in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"]:
    os.environ[key] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import csv
import gzip
import io
import json
from collections import Counter,defaultdict
from pathlib import Path
import sys
import numpy as np
from scipy.special import expit
from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
import rack_tile_score as t
import rack_window_pairs as w
from rack_tile_score import packed,sha,digest,read,require,restore,category,rack
from match import LABELS,normalize,answer
from recognition import ROOT

DOC = EXP/"measurements"
PLAN = read(HERE/"prompt_plan.json")
BASE = {"R2-low":.20,"R2-D":.30}
CUTS = (0.,.05,.10,.15,.20,.25,.30)
MODES = ("geometry","standard","expanded")


def lines(rows):
    return b"".join(packed(r)+b"\n" for r in rows)


def ziprows(rows):
    return gzip.compress(lines(rows),compresslevel=6,mtime=0)


def sheet(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def save(name,files,proof,create):
    folder = HERE/"reports"/name
    require(folder.resolve()==folder and folder.parent==HERE/"reports","unsafe report directory")
    manifest = dict(inputs=proof,code={p.name:sha(p) for p in HERE.glob("*.py") if not p.name.startswith("test_")},
                    outputs={k:digest(v) for k,v in files.items()})
    files["manifest.json"] = (json.dumps(manifest,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
    if create and not folder.exists():
        folder.mkdir(parents=True)
        for f,data in files.items():
            with (folder/f).open("xb") as dest:
                dest.write(data)
    require(folder.is_dir() and {x.name for x in folder.iterdir()}==set(files)
            and all((folder/f).resolve()==folder/f and (folder/f).read_bytes()==data for f,data in files.items()),
            "different or missing report "+str(folder))
    print("verified",name,digest(files["manifest.json"]),flush=True)


def raw_arrays(path,out):
    require(sha(path)==out["raw_sha256"] and out["min_box_threshold"]==.20,"raw archive differs")
    with np.load(path,allow_pickle=False) as z:
        require(str(z["query"])==out["query"] and str(z["image_sha256"])==out["image_sha256"] and
                z["input_ids"].tolist()==out["input_ids"] and z["offset_mapping"].tolist()==out["offset_mapping"]
                and z["image_size_wh"].tolist()==[out["width"],out["height"]],"raw metadata mismatch")
        logits = z["logits"]
        rect = z["pred_boxes"]
    require(logits.shape==(900,256) and rect.shape==(900,4) and not np.isnan(logits).any() and
            np.isfinite(rect).all(),"raw dimensions or values")
    score = expit(logits.max(axis=1)).astype(np.float64)
    rows = out["rows"]
    idx = [r["index"] for r in rows]
    require(idx==np.flatnonzero(score>.20).tolist() and
            [r["index"] for r in rows if r["score"]>.30]==np.flatnonzero(score>.30).tolist(),
            "archive boundary")
    boxes = np.column_stack((rect[:,:2]-rect[:,2:]/2,rect[:,:2]+rect[:,2:]/2)).astype(np.float64)
    # Preserve exported floats for all cases in the original results. Others use raw normalized output.
    if idx:
        points = np.array([r["xyxy"] for r in rows])
        size = np.array([out["width"],out["height"]]*2)
        prob = np.array([r["score"] for r in rows])
        require(np.max(np.abs(score[idx]-prob))<=1e-6 and np.max(np.abs(boxes[idx]*size-points))<=.0002,
                "raw float reproduction")
        boxes[idx],score[idx] = points/size,prob
    return boxes.clip(0,1),score


def project(points,src):
    if "factor" not in src:
        return points.copy()
    l,y,r,b = src["rect"]
    return (points*np.array([r-l,b-y]*2)+[l,y,l,y])/list(src["extent"]*2)


def references(arc,src,queries,proof):
    ids = [f"D/{src['id']}/{k}" for k in range(len(queries))]
    local,scores,shape = [],[],None
    decoded,names = {},{}
    for i,tid in enumerate(ids):
        req,out,ref,_ = arc.evidence(tid)
        require(out["query"]==req["query"]==queries[i] and req["image_sha256"]==src["sha256"],"query drift")
        path = (arc.folder/ref).with_name("raw.npz")
        fields = out["input_shapes"]["pixel_values"]
        require(fields[:2]==[1,3] and (shape is None or shape==fields[2:]),"changing model input resolution")
        shape = fields[2:]
        w0,h0 = out["width"],out["height"]
        if "factor" in src:
            l,y,r,b = src["rect"]
            require([w0,h0]==[r-l,b-y],"wrong tile dimensions")
        points,score = raw_arrays(path,out)
        local.append(points)
        scores.append(score)
        words = {x.strip() for x in out["query"].split(".") if x.strip()}
        for row in out["rows"]:
            index = 900*i+row["index"]
            word = row["decoded"]["0.25"].lower().strip().strip(".")
            decoded[index] = word
            if word in words:
                names[index] = word
        proof.append([arc.name,tid,out["raw_sha256"],ref])
    points = np.vstack(local)
    return dict(src=src,group=arc.cfg["queries"],local=points,boxes=project(points,src),score=np.concatenate(scores),
                valid=(points[:,0]<points[:,2])&(points[:,1]<points[:,3]),decoded=decoded,names=names,
                dims=[w0,h0],model_wh=shape[::-1],post={})


def candidates(window,threshold,forced=False):
    keep = np.flatnonzero((window["score"]>threshold)&window["valid"])
    nodes = []
    for j in keep.tolist():
        q,i = divmod(j,900)
        if forced:
            label = window["group"][q].removesuffix(".").strip()
            require("." not in label and label in rack.WORDS,"not one logistics word")
        else:
            label = window["names"].get(j)
        if label:
            nodes.append(dict(raw_index=[q,i],bbox=window["local"][j].tolist(),
                              score=float(window["score"][j]),label=label))
    nodes.sort(key=lambda n:(-n["score"],n["label"],n["bbox"],n["raw_index"]))
    return nodes


def postprocess(window,threshold,forced=False):
    nodes = candidates(window,threshold,forced)
    kept,trace = rack.r.merge([("D",nodes)],threshold=.5)
    by_id = {}
    for n,d in zip(nodes,trace,strict=True):
        q,i = n["raw_index"]
        by_id[900*q+i] = d
    return [restore(n,window["src"]) for n in kept],by_id,trace


def check_picture(arc,src,photos):
    raw = arc.raw(src["id"])
    base = photos[src["clip_id"]]
    with Image.open(io.BytesIO(raw)) as image:
        rgb = image.convert("RGB")
        if "factor" in src:
            rect = list(t.tiles.rects(base.size,src["factor"]))[src["index"]]
            require(src["rect"]==rect and list(base.size)==src["extent"] and
                    rgb.tobytes()==base.crop(rect).tobytes(),"source crop changed")
        else:
            require(src["id"]==src["clip_id"] and rgb.tobytes()==base.tobytes(),"wrong original")
        return list(rgb.size)


def archive(groups):
    settings = read(DOC/"rack-windows-plan-v1.json")
    lock = read(t.DEST/"lock.json")
    for name,key in lock["code"].items():
        require(sha((EXP if name.startswith("rack_") else EXP/"rack_eval")/name)==key,"parent code drift "+name)
    prov = t.DEST/"provenance.json.gz"
    require(sha(prov)==lock["hashes"][prov.name],"parent provenance mismatch")
    frozen = json.loads(gzip.decompress(prov.read_bytes()))
    originals = rack.inputs()
    photos = {s["id"]:Image.open(ROOT/s["path"]).convert("RGB") for s in originals}
    rows,raw_hashes,source_windows = {},[],{}
    stats = Counter()
    for group in groups:
        cfg = settings[group]
        spec = cfg["spec"]
        require(cfg==t.tiles.config(spec["ids"],group) and len(spec["ids"])==120,
                "different scheduled window campaign")
        base,initial = t.pin_settings("gpu",group)
        tile = t.Archive(EXP/"runs"/cfg["run"])
        require(tile.cfg["sources"]==spec["ids"] and tile.cfg["queries"]==base.cfg["queries"]==spec["queries"]
                and tile.cfg["selection"]==cfg["selection"] and tile.cfg["conditions"]==list(t.tiles.CONDITIONS),
                "different tile campaign")
        proof,states = {},{}
        for arc,sources in [(base,initial["photos"]),(tile,spec["ids"])]:
            for s in sources:
                extent = check_picture(arc,s,photos)
                data = references(arc,s,spec["queries"],raw_hashes)
                require(data["dims"]==extent,"unverified coordinates")
                for c,cutoff in BASE.items():
                    row,parents = t.verify_detector(arc,s,c,spec["queries"],"gpu")
                    require(row["outcome"]=="ok","missing or failed detector output")
                    for tid in parents+[row["task_id"]]:
                        proof[arc.name+"/"+tid] = t.selected(arc,tid)
                    states[s["id"]+"/"+c] = row["source_ref"]
                    kept,index,trace = postprocess(data,cutoff)
                    old_trace = arc.evidence(row["task_id"])[1]["trace"]
                    original = [restore(n,s) for n in row["nodes"]]
                    require(len(kept)==len(original) and all(all(n[k]==o[k] for k in n) for n,o in
                            zip(kept,original,strict=True)) and trace==old_trace,"local suppression changed")
                    for n in original:
                        q,j = n["raw_index"]
                        require(n["bbox"]==data["boxes"][900*q+j].tolist(),"projection drift")
                    data["post"][c] = (original,index)
                rows[group,s["id"]] = data
                if s["id"] in source_windows:
                    require(source_windows[s["id"]]==s,"window metadata mismatch")
                source_windows[s["id"]] = s
                stats.update(windows=1,boxes=len(data["score"]),invalid=int((~data["valid"]).sum()),
                             exported=len(data["decoded"]))
            arc.check_pin()
        require(frozen[group]==dict(baseline=base.fp,tiles=tile.fp,requests=proof,outputs=states),
                "source differs from sealed primary result")
        print("verified",group,len(proof),dict(stats),flush=True)
    require(len(rows)==126*len(groups) and len(source_windows)==126 and
            len(raw_hashes)==126*sum(len(rack.GROUPS[g]) for g in groups),"raw coverage")
    proof = dict(scope=list(groups),raw_files=len(raw_hashes),raw_digest=digest(raw_hashes),counts=dict(stats),
                 source_windows=digest(source_windows),pin=sha(t.DEST/"lock.json"),
                 plan=sha(DOC/"rack-windows-plan-v1.json"),exploration=sha(HERE/"prompt_plan.json"),
                 code={k:sha(EXP/k) for k in ("recognition.py","local_compare/records.py","rack_window_pairs.py")})
    return rows,proof


def windows(bank,group,photo,source):
    out = [v for (g,_),v in bank.items() if g==group and v["src"]["clip_id"]==photo and
           v["src"].get("factor",1) in t.SOURCES[source]]
    require(len(out)==sum(f*f for f in t.SOURCES[source]),"missing window")
    return out


def baseline(bank,groups):
    lock = read(t.DEST/"lock.json")
    original = {}
    for row in w.load_gz(t.DEST/"proposals.jsonl.gz",lock["hashes"]["proposals.jsonl.gz"]):
        if row["group"] not in groups:
            continue
        src,rule,cond = row["condition"].split("-",2)
        inputs = [n for a in windows(bank,row["group"],row["id"],src) for n in a["post"][cond][0]]
        nodes,trace = t.combine(inputs,rule)
        require(nodes==row["nodes"] and trace==row["trace"],"different original merge")
        original[row["group"]+"/"+row["condition"],row["id"]] = row
    require(len(original)==252*len(groups),"missing original merge")
    return original
