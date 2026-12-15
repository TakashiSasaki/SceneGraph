"""Supplementary comparison of two already-evaluated DINO cuts on the same physical roster."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import gzip
import json
from pathlib import Path
import predict as p


def load(name):
    root = p.folder(name)
    cfg = p.read(root / "summary.json")
    data = p.read(root / "blind.json")
    details = (root / "details.jsonl.gz").read_bytes()
    p.require(cfg["details_sha256"] == p.digest(details) and cfg["predictions"] == p.digest(data),
              "changed inputs " + name)
    rows = [json.loads(l) for l in gzip.decompress(details).splitlines()]
    return cfg, data, rows


def cell(a,b):
    return "both" if a and b else "base_only" if a else "low_only" if b else "neither"


def all_pairs(clip, sol):
    """Secondary all-pair association diagnostic. Never substitutes for consecutive visibility."""
    out = defaultdict(Counter)
    assignment = {k:v["tracks"] for k,v in sol.items()}
    for instance, obj in clip["target"].items():
        visible = [r for r in obj["observations"] if r["pixels"]]
        for a,b in combinations(visible,2):
            for role in obj["groups"]:
                out[role]["visible"] += 1
                if a["event"] and b["event"]:
                    out[role]["matched"] += 1
                    for mode,ids in assignment.items():
                        if ids[a["event"]] == ids[b["event"]]:
                            out[role][mode] += 1
    return out


def retained(clip, mode):
    return {(r["instance"],r["left"],r["right"]) for r in clip["modes"][mode]["decisions"]
            if r["state"] == "retained"}


def compare(a, b):
    sa, da, ca = a
    sb, db, cb = b
    p.require(sa["condition"]=="R2-D" and sb["condition"]=="R2-low" and sa["scope"]==sb["scope"]
              and sa["reference"]==sb["reference"] and da["scripts"]==db["scripts"]
              and sa["scripts"]==sb["scripts"] and da["runs"]==db["runs"], "unpaired evidence")
    for k,v in da["evidence"].items():
        p.require(db["evidence"][k]["parent_sha256"]==v["row_sha256"], "different DINO response")
    counts = defaultdict(Counter)
    for x,y in zip(ca,cb,strict=True):
        clip = x["clip"]
        p.require(clip==y["clip"] and x["target"].keys()==y["target"].keys(),"physical inventory changed")
        for condition, orig, detail in (("base",da,x),("low",db,y)):
            for role,stats in all_pairs(detail,orig["clips"][clip]["solutions"]).items():
                counts[condition+"/all_visible_combinations/"+role].update(stats)
        wins = {mode:(retained(x,mode),retained(y,mode)) for mode in p.MODES}
        for key,obj in x["target"].items():
            other = y["target"][key]
            for u,v in zip(obj["observations"],other["observations"],strict=True):
                p.require(u["frame"]==v["frame"] and u["pixels"]==v["pixels"], "view changed")
                if u["pixels"]:
                    for role in obj["groups"]:
                        counts[role+"/visible"][cell(u["event"],v["event"])] += 1
            for u,v in zip(obj["transitions"],other["transitions"],strict=True):
                p.require(all(u[k]==v[k] for k in ("before","after","tags")), "pair changed")
                shared = (u["status"]=="matched",v["status"]=="matched")
                for role in obj["groups"]:
                    counts[role+"/consecutive"][cell(*shared)] += 1
                    for m,(left,right) in wins.items():
                        label = cell((key,u["left"],u["right"]) in left,(key,v["left"],v["right"]) in right)
                        counts[role+"/retained/"+m][label] += 1
                        if all(shared):
                            counts[role+"/common_retained/"+m][label] += 1
    return dict(source=[sa["details_sha256"],sb["details_sha256"]], scope=sa["scope"], paired=counts,
                script=p.sha(Path(__file__)), note="Retained uses consecutive visibility and excludes known mixed "
                "tracks. All_visible_combinations considers every pair of visible observations per identity, "
                "including nonconsecutive ones, counting equal track IDs even if contaminated.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("low")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--save", action="store_true")
    action.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = compare(load(args.base),load(args.low))
    data = (json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
    path = p.folder(args.low)/"paired.json"
    if args.save:
        p.save(path,data)
    else:
        p.require(path.read_bytes()==data, "pair results changed")
    print(result["scope"], result["paired"]["storage/consecutive"], p.digest(data))


if __name__ == "__main__":
    main()
