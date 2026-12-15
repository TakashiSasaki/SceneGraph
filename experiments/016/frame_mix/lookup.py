"""K0 through K4 retrospective search, always using a separately executed shuffle pass for K4."""
import argparse
from collections import Counter
from pathlib import Path
from run_mix import (split, HERE, EXP, sha, name, packed, digest, require, MODES, parents,
                     Archive,local,read,stream_rows)
from schedule import naming
from parents import assess


def stamp(arc,row):
    ref = row["source_ref"]
    return dict(row,source_ref=(arc.folder.relative_to(EXP)/ref).as_posix() if ref else None)


def k2(full,paired,inputs,model):
    src = local.Source(full)
    child = Archive(EXP/"runs"/paired)
    recipe = local.config(child.folder)
    require(recipe["source_run"]==full and recipe["source_pin"]==src.pin and model in recipe["models"] and
            "R4" in recipe["families"] and recipe["batch"]==4 and recipe["max_depth"]==2 and
            child.sources==src.sources, "wrong K2 control")
    data = {}
    tag = "R4-"+model
    for original in inputs:
        ident = original["id"]
        require(src.sources[ident]==original,"wrong K2 frame")
        pool = src.pool(tag,ident,src.raw(ident))
        group = {"global":stamp(src,src.row(tag+"/"+ident))}
        for mode in local.MODES:
            key = tag+"-"+mode+"/"+ident
            out = child.row(key)
            body = child.evidence(key)[1]
            require(body["source"]==tag+"/"+ident and
                    (out["outcome"]=="upstream_failed")==bool(pool["missing"]),"wrong local source")
            if not pool["missing"]:
                require(body["pool_sha256"]==digest(pool["nodes"]),"candidate mismatch")
                for leaf in body["leaves"]:
                    request = child.evidence(leaf["tasks"][mode])[0]
                    require(request["pool_sha256"]==pool["pool_sha256"] and
                            request["primary_ids"]==leaf["primary_ids"] and request["scope_ids"]==leaf["scope_ids"],
                            "different global-group/local inputs")
            group[mode] = stamp(child,out)
        data[original["frame_id"]] = group
        child.verified.clear()
        src.verified.clear()
    src.check_pin()
    child.check_pin()
    return data,{full:src.pin,paired:child.pin}


def portion(dataset,clip,part,model):
    rows = split.choose(dataset,clip,part)
    if part=="k2":
        return k2(*naming(dataset,clip),list(map(split.metadata,rows)),model)
    key = name(dataset,clip,part,model)
    arc = Archive(HERE/"runs"/key)
    require(arc.cfg["order"]==digest(rows) and arc.cfg["model"]==model and not arc.cfg["mock"] and
            arc.cfg["sources"]==list(map(split.metadata,rows)), "wrong combination")
    require(all(t["state"]=="finished" and not t.get("cacheable") for t in arc.tasks.values()),
            "missing or reused task")
    for path,pin in arc.cfg["pin"]["parent_hashes"].items():
        require(all(sha(EXP/path/k)==v for k,v in pin.items()),"modified R1/R2 parent")
    data = {}
    for item in arc.cfg["sources"]:
        data[item["frame_id"]] = {m:stamp(arc,arc.row("R4-"+model+"-"+m+"/"+item["id"])) for m in MODES}
        arc.verified.clear()
    require(len(data)*len(MODES)==len(arc.pred),"unexpected prediction count")
    arc.check_pin()
    return data,{key:arc.pin}


def load(dataset,clip,kind,parts):
    data = {True:{},False:{}}
    pins = {}
    for block in parts:
        if kind=="D":
            d = parents.detector()
            folder = d.location(dataset,clip,block)
            pin = {folder.name:{f:sha(folder/f) for f in ("manifest.json","predictions.jsonl","tasks.jsonl",
                                                          "attempts.jsonl","artifacts.jsonl")}}
            batch = d.verified(dataset,clip,block)
            for group in batch.values():
                for row in group.values():
                    if row["source_ref"]:
                        row["source_ref"] = (folder.relative_to(EXP)/row["source_ref"]).as_posix()
        else:
            batch,pin = portion(dataset,clip,block,kind)
        target = data[block=="shuffle"]
        require(target.keys().isdisjoint(batch) and all(k not in pins or pins[k]==v for k,v in pin.items()),
                "duplicate frame or changed run")
        target.update(batch)
        pins.update(pin)
    return data,pins


def study(dataset,clip,kind,save=False,control=False):
    require(not control or (kind=="D" and clip==split.BOX and dataset=="ego"),"fixed control only")
    methods = [k for k in split.METHODS if not control or k!="K4"]
    parts = split.PARTS[:3] if control else split.PARTS
    pred,pins = load(dataset,clip,kind,parts)
    frames = [f for f in stream_rows(EXP/(dataset+"_frames.jsonl")) if f["clip_id"]==clip]
    questions = [q for q in stream_rows(EXP/"queries"/(dataset+".jsonl")) if q["segment"]==clip]
    require(len(questions)==len({q["query_id"] for q in questions})==10 and
            len(pred[False])==len(frames)>0, "incomplete scope")
    metrics,results,repeated = [],[],[]
    variants = ("R2-D","R2-geo") if kind=="D" else MODES
    for v in variants:
        for method in methods:
            source = {fid:row[v] for fid,row in pred[method=="K4"].items()}
            chosen = [f["frame_id"] for f in frames if method in f["selected"]]
            require(len(chosen)==len(set(chosen)) and set(chosen)<=source.keys(),"incomplete method")
            profile = dict(Counter(source[f]["outcome"] for f in chosen))
            modes = ["independent"] if method=="K4" else ["features","independent"]
            for mode in modes:
                stat,answers = assess.analyze(frames,source,method,mode,questions)
                metrics.append(dict(arm=v,**stat,other_failures=len(chosen)-stat["ok"]-stat["invalid"]-stat["truncated"]))
                results.append(dict(arm=v,method=method,mode=mode,outcomes=profile,answers=answers))
        if not control:
            for fid in sorted(pred[True]):
                a,b = (pred[fresh][fid][v] for fresh in (False,True))
                require((a["run_id"]!=b["run_id"]) and a["sha256"]==b["sha256"],"shared K4 run or different image")
                repeated.append(dict(arm=v,frame=fid,k2=a["outcome"],k4=b["outcome"],
                              both_ok=a["outcome"]==b["outcome"]=="ok",
                              same_nodes=a["nodes"]==b["nodes"],same_edges=a["edges"]==b["edges"]))
    if control:
        prior = read(EXP/"measurements/box-temporal-full-v1.json")
        for summary in metrics:
            if summary["arm"]=="R2-D" and summary["association"]=="features":
                old = prior["conditions"]["R2-D-"+summary["method"]]["variants"]["forward1"]
                require(all(old[k]==summary[k] for k in ("frames","events","tracks","singleton","returned")),
                        "baseline mismatch")
    refs = {str(fresh):{fid:{k:[v["run_id"],v["task_id"],v["source_ref"],v["outcome"]]
            for k,v in group.items()} for fid,group in pred[fresh].items()} for fresh in pred}
    dest = HERE/"reports"/("control" if control else clip)/kind
    output = {"metrics.tsv":assess.encode(metrics),"answers.json.gz":assess.compressed(results),
              "origins.json.gz":assess.compressed(refs)}
    if repeated:
        output["repeat.tsv"] = assess.encode(repeated)
    code = [Path(__file__),Path(assess.__file__),Path(split.__file__),EXP/"bridge.py",EXP/"history.py",
            EXP/"queries"/(dataset+".jsonl"),EXP/(dataset+"_frames.jsonl"),HERE/"plan/summary.json"]
    proof = dict(dataset=dataset,clip=clip,kind=kind,source=pins,queries=questions,
                 inputs={p.relative_to(EXP).as_posix():sha(p) for p in code},
                 files={k:digest(v) for k,v in output.items()})
    output["proof.json"] = packed(proof)+b"\n"
    for k,body in output.items():
        split.save_or_compare(dest/k,body,save)
    print(kind,clip,len(metrics),len(repeated),digest(proof))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset",choices=["tum","ego"])
    cli.add_argument("clip")
    cli.add_argument("kind",choices=["D","Q","G"])
    cli.add_argument("--save",action="store_true")
    cli.add_argument("--control",action="store_true")
    study(**vars(cli.parse_args()))
