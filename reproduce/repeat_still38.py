"""Regenerate public still predictions on an idle GPU under separate names, or rescore only."""
import argparse
from itertools import combinations
import re

import still38 as s
from tum_lookup import check,write_or_verify,tsv

NAMES=("base","single","tile")
STEPS=("D","single","tile","direct")
DIR=s.EX/"runs"
METHODS=[m for block in s.CONDITIONS.values() for m in block]+list(s.DIRECT)
ALL_PAIRS=list(combinations([m for m in METHODS if not m.startswith("R0-")],2))


def labels(label):
    check(re.fullmatch("[a-z][a-z0-9-]{0,23}",label),"use 1–24 lowercase ASCII letters, digits or hyphens")
    ans={k:"repeat-public-"+label+"-"+k for k in NAMES}
    for name in ans.values():
        p=DIR/name
        check(p==p.resolve() and p.is_relative_to(s.ROOT),"redirected run folder")
    return ans


def inputs():
    import recognition as model
    import extended
    sources=model.sources("public","all")
    registered=list(s.rows(s.EX/"inputs/public.jsonl"))
    check(len(sources)==38 and registered==sources and len(s.photos())==38,"changed images")
    check(set(model.BASE)==set(s.DIRECT)|set(s.CONDITIONS["public-v1"]) and
          all(set(extended.variants(k))==set(s.CONDITIONS["public-"+k+"-v1"]) for k in ("single","tile")),
          "expected 15 methods")
    print("38 original JPEGs, 15 conditions, 380 queries; images and registered methods checked")
    return registered


def regenerate(label,step):
    import infer
    import recognition as model
    import extended
    import torch
    names=labels(label)
    check(torch.cuda.is_available(),"the inference phase requires CUDA")
    infer.portable()
    inputs()
    args=argparse.Namespace(dataset="public",selection="all")
    if step in ("D","direct"):
        args.run=names["base"]
        args.stages=["D"] if step=="D" else ["Q","G"]
        model.run(args)
    else:
        check(step in ("single","tile"),"unknown stage")
        args.run=names[step]
        args.mode=step
        extended.run(args)


def recorded(label=None):
    if label is None:
        folders=(s.SNAPSHOTS/"public-v1",DIR/"public-single-v1",DIR/"public-tile-v1")
    else:
        folders=tuple(DIR/name for name in labels(label).values())
    out=[]
    pins=[]
    registered=list(s.rows(s.EX/"inputs/public.jsonl"))
    for block,folder,methods in zip(NAMES,folders,s.CONDITIONS.values(),strict=True):
        meta=s.read(folder/"manifest.json")
        cfg=meta["config"]
        from recognition import digest
        check(meta["run_id"]==folder.name and digest(cfg)==meta["config_sha256"] and
              cfg["dataset"]=="public" and cfg["selection"]=="all" and cfg["sources"]==registered and
              (block=="base" or cfg["mode"]==block),"different configuration or input coverage")
        subset=set(methods)
        if block=="base":
            subset.update(s.DIRECT)
        check(subset.issubset(cfg["conditions"]),"missing method")
        events=[r["event"] for r in s.rows(folder/"checks.jsonl")]
        check(events and events[-1]=="end","no closed stage "+folder.name)
        tasks={r["task_id"]:r for r in s.rows(folder/"tasks.jsonl")}
        p=folder/"predictions.jsonl"
        start=s.sha(p.read_bytes())
        chosen=[]
        for v in s.rows(p):
            if v["condition"] not in subset:
                continue
            t=tasks[v["task_id"]]
            check(t["config_sha256"]==meta["config_sha256"] and t["state"]=="finished" and
                  t["outcome"]==v["outcome"] and v["run_id"]==folder.name,"different outcome")
            chosen.append(v)
        check(len(chosen)==38*len(subset) and start==s.sha(p.read_bytes()),"incomplete or changed run "+folder.name)
        out.extend(chosen)
        pins.append(dict(run=folder.name,config=meta["config_sha256"],predictions=start,used=len(chosen)))
    s.validate(out,METHODS)
    return out,pins


def score(label=None):
    records,pins=recorded(label)
    result=s.compute(records,METHODS,s.read(s.GOLD),ALL_PAIRS,compare_release=label is None)
    check(len(result["pairs.tsv"].splitlines())==469,"expected 78 paired comparisons")
    if label is None:
        from still_view import table
        expected=table(s.DATA/"detectors","methods.tsv")+table(s.DATA/"direct","methods.tsv")
        check(result["methods.tsv"]==tsv(expected),"release parity")
        print("Matched 570 exported records across 15 released methods and recomputed 78 pairs.")
        return
    path=s.ROOT/".local/public-repeats"/label
    check(path==path.resolve() and not path.is_symlink(),"redirected report directory")
    result["sources.tsv"]=tsv(pins)
    result["predictions.jsonl.gz"]=b"".join(s.packed(r)for r in records)
    for name in result:
        check((path/name).resolve()==path/name,"redirected output")
    write_or_verify(path,result,True)
    print("New scores",path/"methods.tsv")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("inputs","released","score",*STEPS))
    p.add_argument("label",nargs="?",help="new experiment label, required for generation or new scoring")
    a=p.parse_args()
    if a.action in ("inputs","released"):
        check(a.label is None,"label not used for this check")
        if a.action=="inputs":
            inputs()
        else:
            score()
    else:
        if not a.label:
            p.error("supply a new label")
        if a.action=="score":
            score(a.label)
        else:
            regenerate(a.label,a.action)


if __name__=="__main__":
    main()
