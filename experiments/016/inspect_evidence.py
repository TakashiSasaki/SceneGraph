"""Build a local, read-only inspection page from archived recognition responses."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from PIL import Image,ImageOps

import bridge
from evaluate import iou
from frames import digest,lines,load,replay
from history import PARENTS,index_frames,norm
from model_inputs import DATASETS,HERE,ROOT
from process_predictions import check_archive

sys.path.insert(0,str(HERE.parent/"015"))
from sg_log import stream_rows


def conflicts(nodes,edges,raw=None):
    """Separate structural contradictions from unadjudicated identity warnings."""
    raw=raw or {}
    flags=[]
    def add(code,ids,reason):
        flags.append(dict(code=code,ids=ids,reason=reason))
    original=raw.get("data") or {}
    raw_ids=Counter(n["id"] for n in original.get("nodes",nodes))
    for k,count in raw_ids.items():
        if count>1:
            add("conflict",[k],f"同じ画面に同じIDが{count}件")
    empty=[n["id"] for n in original.get("nodes",nodes) if not (n["label"] or "").strip()]
    if empty:
        add("unknown",empty,f"名称が空欄の物品が{len(empty)}件")
    if raw.get("issues"):
        add("unknown",[],f"不正または重複した関係が{len(raw['issues'])}件あり、索引から除外")
    ids={n["id"] for n in nodes}
    parents=defaultdict(set)
    for e in edges:
        a,b,p=e["subject_id"],e["object_id"],e["predicate"]
        if a==b or a not in ids or b not in ids:
            add("conflict",[a,b],"自分自身または存在しないIDへのリンク")
        elif p in PARENTS:
            parents[a].add((p,b))
    for a,rels in parents.items():
        if len(rels)>1:
            targets=sorted({b for p,b in rels},key=lambda s:(len(s),s))
            add("conflict",[a,*targets],
                f"{a} に直近の親が{len(targets)}個、関係が{len(rels)}件。検索の経路から除外")
    # A node belongs to a cycle iff one of its parents can reach it.
    for a,rels in parents.items():
        seen=set()
        todo=[b for _,b in rels]
        while todo:
            b=todo.pop()
            if b==a:
                add("conflict",[a],"親をたどると元の物品に戻る循環")
                break
            if b not in seen:
                seen.add(b)
                todo.extend(c for _,c in parents.get(b,()))
    for i,x in enumerate(nodes):
        for y in nodes[i+1:]:
            overlap=iou(x["bbox"],y["bbox"])
            if overlap<.85:
                continue
            same=norm(bridge.canonical(x["label"]))==norm(bridge.canonical(y["label"]))
            note="同じ名称で枠が重なる。二重登録の可能性" if same else "別の名称で枠が重なる。別名・重なり・包含を要確認"
            add("overlap",[x["id"],y["id"]],f"{note}（IoU {overlap:.2f}）")
    return flags


def evidence_rows(run,archive,conditions):
    folder=HERE/"runs"/run
    path=(archive or folder)/"predictions.jsonl"
    frozen=path.read_bytes()
    registered={r["path"]:r for r in stream_rows(folder/"artifacts.jsonl") if r["kind"]=="response"}
    for line in frozen.splitlines():
        if not line:
            continue
        r=json.loads(line)
        if r["condition"] not in conditions:
            continue
        if r["run_id"]!=run:
            raise ValueError("Mixed output versions")
        ref=r.get("source_ref")
        if not ref:
            if bridge.usable(r):
                raise ValueError("No source for a completed result")
            yield r,{},None
            continue
        file=(folder/ref).resolve()
        info=registered[ref]
        if (not file.is_relative_to(folder.resolve()) or digest(file)!=info["sha256"] or
                info["task_id"]!=r["task_id"]):
            raise ValueError("Raw response hash, path or task mismatch")
        payload=load(file)
        raw=payload["result"] or {}
        # The inference exporter intentionally suppresses incomplete and malformed generations.
        usable=raw if bridge.usable(r) else {}
        if (r["outcome"]!=payload["outcome"] or r["nodes"]!=usable.get("nodes",[]) or
                r["edges"]!=usable.get("edges",[]) or
                r["condition"].startswith("R0") and r["text"]!=usable.get("text","")):
            raise ValueError("Export/raw response mismatch")
        yield r,raw,file
    if digest(path)!=sha256(frozen).hexdigest():
        raise ValueError("Changing export, choose a completed snapshot")


def inspect(r,raw,file,f,questions,archive,dataset):
    cond=r["condition"]
    lvl=0 if cond.startswith("R0") else 4
    events,links,problems=bridge.convert([f],{f["frame_id"]:r},"features")
    idx=index_frames([f],events,"K2" if dataset=="tum" else "K3")
    flags=conflicts(r["nodes"],r["edges"],raw)
    answers=[bridge.answer(idx,q,lvl) for q in questions]
    if archive:
        path=archive/"search"/dataset/cond/f["clip_id"]/f"I{lvl}.jsonl"
        if answers!=list(lines(path)):
            raise ValueError(f"Search no longer reproduces for {path}")
    by_id={e["entity_id"]:e for e in events}
    for e in events:
        if e.get("status")=="unknown" and e.get("parent_id"):
            raise ValueError("A contradictory parent entered the index")
    hits=[]
    for a in answers:
        entries=[]
        for entry in a["ranked"]:
            evidence=entry["links"]
            if any(z["frame_id"]!=r["frame_id"] or z["t_ms"]!=r["t_ms"] or
                   z.get("bbox")!=by_id[z["entity_id"]].get("bbox") for z in evidence):
                raise ValueError("Wrong search evidence")
            keys=[z["event_id"].removeprefix(r["frame_id"]+".") for z in evidence]
            entries.append(dict(ids=keys,issues=entry.get("issues",[])))
        hits.append(dict(state=a["state"],entries=entries))
    boxes=r["nodes"] if bridge.usable(r) else []
    if raw.get("words"):
        boxes=[dict(id=f"w{i}",label=x["raw"],bbox=x["bbox"],ocr=x["conf"])
               for i,x in enumerate(raw["words"],1)]
    return dict(condition=cond,results=hits,nodes=boxes,edges=r["edges"],flags=flags,
                problems=problems,status=r["outcome"],run=r["run_id"],task=r["task_id"],
                source=file.as_uri() if file else None,source_hash=digest(file) if file else None,
                text=r["text"] if bridge.usable(r) else "",
                error=raw.get("error") or "",level=lvl,checked=bool(archive))


def check_image(photo,f):
    p=ROOT/photo["path"]
    if digest(p)!=photo["sha256"]:
        raise ValueError("Image changed")
    with Image.open(p) as original:
        img=ImageOps.exif_transpose(original).convert("RGB")
        if img.size!=tuple(f["size"]) or sha256(img.tobytes()).hexdigest()!=f["rgb_sha256"]:
            raise ValueError("Evidence pixels differ from the original")


def dataset_frames(dataset,reports,ocr_runs):
    manifest,record=DATASETS[dataset]
    original=load(manifest)
    clips={x["clip_id"]:x for x in original["clips"]}
    frames=bridge.segments(dataset)
    lookup={r["id"]:r for r in lines(HERE/f"inputs/{dataset}.jsonl")}
    qs=defaultdict(list)
    for q in lines(HERE/f"queries/{dataset}.jsonl"):
        qs[q["segment"]].append(q)
    photos={"still_"+x["id"]:x for x in lines(HERE/"public_media/assets.jsonl")}
    located={}
    for path in reports:
        report=load(path)
        if report["source"]!=dataset:
            continue
        archive=HERE/report["archive"]
        check_archive(archive)
        if (report!=load(archive/"report.json") or
                digest(archive/"predictions.jsonl")!=report["specification"]["snapshot_sha256"] or
                digest(HERE/f"queries/{dataset}.jsonl")!=report["specification"]["questions_sha256"]):
            raise ValueError(f"Changed report, prediction or question {path}")
        selected=[k for k in report["summary"] if k.startswith(("R0","R1","R2"))]
        located[report["run"]]=(archive,selected)
    for name in ocr_runs:
        data=load(HERE/"runs"/name/"manifest.json")["config"]
        if data["dataset"]==dataset and name not in located:
            located[name]=(None,list(data["conditions"]))
    products={}
    for run,(archive,conds) in located.items():
        counts=Counter()
        for r,raw,file in evidence_rows(run,archive,conds):
            cid=r["clip_id"]
            input_row=lookup[r["id"]]
            if any(input_row[k]!=r[k] for k in ("frame_id","t_ms","clip_id","sha256","time_s")):
                raise ValueError("Mismatched frame reference")
            positions=[x for x in frames[cid] if x["frame_id"]==r["frame_id"]]
            f,=positions
            if f["t_ms"]!=r["t_ms"]:
                raise ValueError("Mismatched observation time")
            clip=clips[cid]
            if cid not in products:
                check_image(input_row,f)
                if dataset=="tum":
                    original_file=(manifest.parent/clip["path"]).resolve()
                    nearby=[dict(ms=x["t_ms"],src=(ROOT/x["path"]).as_uri())
                            for x in lookup.values() if x["clip_id"]==cid]
                    credit=dict(title="TUM RGB-D",author=original["credit"],page=original["attribution_source"],
                                license=original["license"],license_url=original["license_url"])
                else:
                    original_file=ROOT/input_row["path"]
                    nearby=[]
                    credit={k:photos[cid][k] for k in ("title","author","page","license","license_url")}
                products[cid]=dict(dataset=dataset,cid=cid,fid=r["frame_id"],ms=f["t_ms"],
                    size=f["size"],number=f["number"],nearby=nearby,
                    src=(ROOT/input_row["path"]).as_uri(),original=original_file.as_uri(),
                    input_hash=r["sha256"],credit=credit,questions=qs[cid],methods={})
            product=products[cid]
            if product["fid"]!=r["frame_id"] or r["condition"] in product["methods"]:
                raise ValueError("One stable input frame and unique conditions per clip required")
            product["methods"][r["condition"]]=inspect(r,raw,file,f,qs[cid],archive,dataset)
            counts[r["condition"]]+=1
        if any(counts[c]!=len(clips) for c in conds):
            raise ValueError(f"Missing conditions for {run}: {counts}")
    if products:
        if len(products)!=len(clips):
            raise ValueError("Incomplete set of scenes")
        replay(manifest,lines(record),{p["fid"] for p in products.values()})
    return list(products.values())


def build(reports,ocr_runs,destination):
    if destination.exists() or not destination.resolve().is_relative_to((HERE/".local").resolve()):
        raise ValueError("Choose a new local HTML filename in experiments/016/.local")
    scenes=[]
    for dataset in ("tum","public"):
        scenes.extend(dataset_frames(dataset,reports,ocr_runs))
    if not scenes:
        raise ValueError("No inspection inputs")
    checks=Counter()
    tests=[]
    for s in scenes:
        checks["frames"]+=1
        for key,m in s["methods"].items():
            checks["raw_verified"]+=int(bool(m["source"]))
            checks["queries"]+=len(m["results"])
            checks["queries_reproduced"]+=len(m["results"])*int(m["checked"])
            checks["not_usable"]+=int(m["status"]!="ok")
            for flag in m["flags"]:
                checks[flag["code"]]+=1
                if flag["code"]=="conflict":
                    tests.append((s["cid"],key,flag))
    data=dict(scenes=scenes,checks=checks)
    text=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    template=(HERE/"inspect_template.html").read_text(encoding="utf8")
    safe=text.replace("<",r"\u003c").replace(">",r"\u003e").replace("&",r"\u0026")
    if template.count("{{DATA}}")!=1 or json.loads(safe)!=data:
        raise ValueError("HTML serialization error")
    html=template.replace("{{DATA}}",safe)
    destination.parent.mkdir(exist_ok=True,parents=True)
    with destination.open("x",encoding="utf8",newline="\n") as f:
        f.write(html)
    print(destination,checks)
    for t in tests:
        print(t)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("out",type=Path)
    cli.add_argument("--reports",type=Path,nargs="+",default=[
        HERE/"measurements"/n for n in ("tum-pilot-v1-base.json","public-v1-D.json","public-text-v1.json")])
    cli.add_argument("--ocr",nargs="*",default=["tum-ocr-v1"])
    args=cli.parse_args()
    build(args.reports,args.ocr,args.out)
