"""Freeze the pair choices from image dimensions and detected boxes only."""
import argparse
from itertools import combinations
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent.parent
S = EXP/"still_storage"
sys.path.insert(0,str(HERE.parent))
from proposals import METHODS, candidates
import proposals
sys.path.insert(0,str(S))
from panel import packed, digest, sha, save_or_check, require, stream_rows, ROOT
from compare import as_tsv, unpack
import metric
from PIL import Image

SOURCE = S/"subject_order"
PATH = SOURCE/"reports"
VARIANTS = ("original","subject")


def choose(nodes, size):
    rects = [n["bbox"] for n in nodes]
    pools, directed, work, detail = candidates(rects, size)
    all_pairs = set(combinations(range(len(nodes)),2))
    require(work["all_pairs"]==len(all_pairs) and len({n["id"] for n in nodes})==len(nodes)
            and all(kept.issubset(all_pairs) for kept in pools.values()),"pair audit")
    pools["all"] = all_pairs
    require(set(pools)==set(METHODS) and pools["priority"]==pools["parent3"]|pools["lr"]|pools["near3"],
            "incomplete selection")
    return pools,directed,detail


def images():
    imgs = {r["id"]:r for r in stream_rows(S/"panel/inputs.jsonl")}
    sizes = {r["id"]:r["size"] for r in stream_rows(S/"panel/catalog.jsonl")}
    require(imgs.keys()==sizes.keys() and len(imgs)==24,"images")
    for i,x in imgs.items():
        f = ROOT/x["path"]
        require(sha(f)==x["sha256"], "photo changed "+i)
        with Image.open(f) as im:
            require(list(im.size)==sizes[i],"dimensions "+i)
    return imgs,sizes


def plan(save=False):
    photos,sizes = images()
    units = [r for r in stream_rows(S/"transfer/units.jsonl") if r["method"]=="P"]
    expected = {a+"/"+b for a in ("Q","G","Q+D","G+D") for b in ("plain","recover")}
    require({(x["arm"],x["id"]) for x in units}=={(a,i) for a in expected for i in photos} and
            len(units)==192 and all(r["image"]==photos[r["id"]]["sha256"] for r in units),"transfer arms")
    receipt = json.loads((PATH/"receipt.json").read_bytes())
    require(receipt["graphs"]==864 and receipt["responses"]==4829 and
            all(sha(PATH/k)==v for k,v in receipt["files"].items()), "unverified source")
    inputs = [x for x in unpack(PATH/"graphs.jsonl.gz") if x["graph"]["condition"] in expected
              and x["variant"] in VARIANTS]
    lookup = {(x["graph"]["condition"],x["graph"]["id"],x["variant"]):x for x in inputs}
    require(len(lookup)==len(inputs)==384, "different inputs")
    result,trace = [],{}
    for u in units:
        i,cond = u["id"],u["arm"]
        old, new = [lookup[cond,i,v] for v in VARIANTS]
        nodes = old["graph"]["nodes"]
        require(nodes==new["graph"]["nodes"] and old["dependencies"]==new["dependencies"],
                "candidate or call change")
        pools, _, details = choose(nodes,sizes[i])
        require(len(old["dependencies"])==len(pools["all"]), "missing pair")
        cid = digest([i,cond,nodes])
        trace[cid] = dict(image=i, size=sizes[i], condition=cond, nodes=[n["id"] for n in nodes],
                          boxes=[n["bbox"] for n in nodes], rank=details,
                          selected={k:sorted(v) for k,v in pools.items()})
        for variant in VARIANTS:
            for method in METHODS:
                result.append(dict(image=i,condition=cond,variant=variant,model=u["judge"],method=method,
                                   source=cid,sha256=u["image"],pairs=len(pools[method])))
    require(len(trace)==192 and len(result)==3072,"matrix")
    files = {"selection.json.gz":gzip.compress(packed(trace),mtime=0),
             "plan.tsv.gz":gzip.compress(as_tsv(result),mtime=0)}
    refs = [Path(__file__),HERE/"PROTOCOL.md",Path(proposals.__file__),Path(metric.__file__),
            S/"evaluation/lock.json", S/"transfer/units.jsonl", S/"panel/catalog.jsonl", S/"panel/inputs.jsonl",
            S/"reports/transfer/attempts.jsonl.gz", SOURCE/"effects/proof.json", PATH/"receipt.json"]
    pin = dict(inputs={p.relative_to(EXP).as_posix():sha(p) for p in refs},cases=len(result),
               hashes={k:digest(v) for k,v in files.items()})
    files["proof.json"] = packed(pin)+b"\n"
    for name,b in files.items():
        save_or_check(HERE/name,b,save)
    return result,trace,lookup


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    a = p.parse_args()
    rows,_,_ = plan(a.save)
    print(len(rows),sha(HERE/"proof.json"))
