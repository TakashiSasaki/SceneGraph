"""Verify the complete retake experiment and recalculate tables from raw model outputs."""
import argparse
from collections import defaultdict, Counter
import gzip
import io
from pathlib import Path

if __name__=="__main__":
    from rv_cpu import prepare
    prepare()

from retake_evidence import (HERE, D, RUN, r, sha, digest, require, open_evidence, all_truth, forward,
                             graph, summary)
from retake_metrics import match, counts, changes, views

DEST = HERE/"tables"
STAGES = ("baseline","repeat","item","group","removed","new")


def table(store, columns):
    metrics = sorted({k for vals in store.values() for k in vals})
    body = ["\t".join(columns+metrics)]
    for key,v in sorted(store.items()):
        require(len(key)==len(columns),"row dimension")
        body.append("\t".join(map(str,(*key,*(v[k] for k in metrics)))))
    return ("\n".join(body)+"\n").encode("utf8")


def compressed(rows):
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer,mode="wb",mtime=0,compresslevel=6) as out:
        out.writelines(r.packed(v)+b"\n" for v in rows)
    return buffer.getvalue()


def aggregate(bins, meta, objects, record):
    c,scene,phase = record["condition"],str(meta["scene"]+1),meta["visit"]
    field = "wide" if meta["view"]==0 else "close"
    # Predictions and their denominator belong to the whole image only.
    for s,v,w in (("all","all","all"),(scene,"all","all"),("all",phase,"all"),("all","all",field),
                  (scene,phase,field)):
        bins["frames"][c,s,v,w,"all"].update(images=1,nodes=len(record["nodes"]),edges=len(record["edges"]))
    for g in objects.values():
        z = counts(g)
        for s,v,w in (("all","all","all"),(scene,"all","all"),("all",phase,"all"),("all","all",field),
                      (scene,phase,field)):
            for t in ("all",g["role"]):
                bins["frames"][c,s,v,w,t].update(z)
        for kind,group in (("size",g["size"]),("category",g["category"])):
            bins["breakdown"][c,g["role"],kind,group].update(z)


def contrast(bins, saved, meta, obj, record):
    c,clip,phase,v = record["condition"],meta["clip_id"],meta["visit"],meta["view"]
    scene = str(meta["scene"]+1)
    idx = c,clip,phase,v
    require(idx not in saved and phase in STAGES,"duplicate or wrong instant")
    saved[idx]=obj
    if v==1:
        for role,z in views(saved[c,clip,phase,0],obj):
            for s in ("all",scene):
                for t in ("all",role):
                    bins["views"][c,s,"all",t].update(z)
                    bins["views"][c,s,phase,t].update(z)
    if phase=="baseline":
        return None
    prior = "baseline" if phase=="repeat" else "repeat"
    diff = list(changes(saved[c,clip,prior,v],obj,meta,record["nodes"]))
    for d in diff:
        for s in ("all",scene):
            for t in ("all",d["role"]):
                bins["changes"][c,s,phase,d["action"],t].update(d["counts"])
    return dict(prior_visit=prior,changes=diff)


def check_tables(bins):
    for c in D:
        f=bins["frames"][c,"all","all","all","all"]
        require(f["images"]==160 and f["nodes"]>=f["located"]>=f["typed"]>=f["direct"]
                and f["edges"]>=f["direct"] and f["visible"]>=f["located"] and
                f["pair"]>=f["both"]>=f["direct"],"frame conservation")
        by_role=Counter()
        for t in ("item","furniture","container"):
            by_role.update(bins["frames"][c,"all","all","all",t])
        require(by_role==Counter({k:v for k,v in f.items() if k not in ("images","nodes","edges")}),
                "roles fail to partition physical objects")
        require(bins["changes"][c,"all","removed","taken","all"]["removed"]==16 and
                bins["changes"][c,"all","new","added","all"]["added"]==16, "missing replacement pairs")
    for name in ("changes","views"):
        for key, z in bins[name].items():
            require(z["shared"]==z["joint"]+z["appears"]+z["disappears"]+z["unseen"],"visibility mismatch")
            for field in ("pos","typed"):
                require(sum(z[field+"_"+status] for status in ("both","gain","loss","neither"))==z["joint"],
                        "transition mismatch")
            if name=="views":
                require(z["wide_typed"]+z["typed_gain"]+z["new_visible_typed"]==z["either_typed"]
                        and z["wide_visible"]+z["appears"]==z["any_visible"], "union mismatch")
            else:
                require(z["old_visible"]==z["self"]+z["other"]+z["no_visible_same_type"],
                        "old region mismatch")


def analyze():
    arc,processor = open_evidence()
    bins = {name:defaultdict(Counter) for name in ("frames","breakdown","changes","views")}
    saved, details, evidence = {}, [], []
    max_prob = max_px = 0.
    for i,(meta,truth) in enumerate(all_truth(),1):
        key = meta["id"]
        data,tr = forward(arc,processor,key)
        max_prob = max(max_prob,data["max_abs_score"])
        max_px = max(max_px,data["max_abs_pixel"])
        row = dict(frame=key,source=arc.sources[key],queries=tr,graphs=[])
        baseline = None
        for c in D:
            record,info = graph(arc,key,c,data["products"])
            if c=="R2-D":
                baseline = record["nodes"]
            if c=="R2-geo":
                require(baseline==record["nodes"],"geometric control nodes differ")
            if c=="R2-cap12":
                require(record["nodes"]==baseline[:12],"top-12 control")
            obj = match(truth,record)
            aggregate(bins,meta,obj,record)
            change = contrast(bins,saved,meta,obj,record)
            details.append(dict(task=record["task_id"],meta=meta,objects=obj,transition=change))
            row["graphs"].append(info)
        evidence.append(row)
        if i%20==0:
            print(i,"frames verified",key,flush=True)
    check_tables(bins)
    proof = summary(arc)
    requests = [r for e in evidence for r in e["queries"]]
    calls = [r for r in requests if r["state"]=="finished"]
    require(len(requests)==800 and len(details)==len(saved)==640,"incomplete coverage")
    proof.update(photos=len(evidence),unique_images=len(set(s["sha256"] for s in arc.sources.values())),
                 detection_requests=len(requests),forwards=len(calls),forward_s=sum(q["forward_s"] for q in calls),
                 rows=sum(q["rows"] for q in requests),max_abs_pixel=max_px,max_abs_score=max_prob)
    files = {"frames.tsv":table(bins["frames"],["condition","scene","visit","view","role"]),
             "changes.tsv":table(bins["changes"],["condition","scene","visit","action","role"]),
             "views.tsv":table(bins["views"],["condition","scene","visit","role"]),
             "breakdown.tsv":table(bins["breakdown"],["condition","role","group","value"]),
             "evidence.jsonl.gz":compressed(evidence),"objects.jsonl.gz":compressed(details)}
    paths = [HERE/p for p in ("PLAN.md","MEASURES.md","registration.json","rv_cpu.py","detect.py",
                              "changes.py","render.py","retake_evidence.py","retake_metrics.py","retake_score.py")]
    paths += [HERE.parent/p for p in ("replay_dino.py","local_compare/records.py",
                                     "render3d_eval/scoring.py","render3d_eval/reference.py")]
    proof["scripts"] = {p.relative_to(HERE.parent).as_posix():sha(p) for p in paths}
    proof["tables"] = {k:digest(v) for k,v in files.items()}
    files["proof.json"]=r.packed(proof)+b"\n"
    return files


def persist(files,save):
    if save:
        DEST.mkdir(exist_ok=True)
    for name,data in files.items():
        path = DEST/name
        if save and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        require(path.read_bytes()==data,"changed result "+name)
    print("verified",digest(files["proof.json"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    persist(analyze(),args.save)
