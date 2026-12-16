"""Combine sealed candidates on CPU without opening annotation or scoring files."""
import argparse
from collections import Counter,defaultdict
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from competition import blind
from competition.blind import need, sha, digest, packed, read
import matching as m
import record as base

SINGLE = ("Q-list","G-order","G-list")
PAIR = "G-order+Q-list"
ANCHORS = (*SINGLE,PAIR)
CUTS = tuple(f"d{n:02d}" for n in blind.CUTS)
BATCHES = ("bare-two","bare-five","bare-ten")
DETECTORS = (*CUTS,*BATCHES)
PRIOR = HERE.parent/"reports"
BATCH = ROOT/"batches/reports"
POOLS = ROOT/"competition/reports/predictions"
LEDGER = HERE/"registration"
ORIGINAL = "d30"
DEFAULT = "G-order.all.d30"


def grid():
    for detector in DETECTORS:
        yield dict(condition=detector,detector=detector,anchor="-",policy="D")
    for anchor in ANCHORS:
        yield dict(condition=anchor,detector="-",anchor=anchor,policy="V")
        for detector in DETECTORS:
            for policy in ("all","names"):
                yield dict(condition=".".join((anchor,policy,detector)),detector=detector,
                           anchor=anchor,policy=policy)


def verify(root,file):
    lock = read(root/"receipt.json")
    need(sha(root/file)==lock["files"][file], "changed input "+file)
    with gzip.open(root/file,"rb") as f:
        return [json.loads(x) for x in f]


def candidates():
    rows = verify(PRIOR,"responses.jsonl.gz")
    batches = verify(BATCH,"records.jsonl.gz")
    seal = read(POOLS/"lock.json")
    blob = gzip.decompress((POOLS/"pools.jsonl.gz").read_bytes())
    need(digest(blob)==seal["serialized_sha256"] and sha(Path(blind.__file__))==seal["code"] and
         tuple(seal["cuts"])==tuple(range(20,91,5)) and seal["cap"]==24, "DINO selection")
    records = defaultdict(dict)
    for line in blob.splitlines():
        pool = json.loads(line)
        if pool["form"]=="bare":
            k = f'd{pool["cut"]:02d}'
            need(k not in records[pool["id"]], "duplicate detector configuration")
            records[pool["id"]][k] = blind.materialize(pool,"keep")
    for b in batches:
        k = b["method"]
        if k in BATCHES:
            need(b["status"]=="ok" and k not in records[b["id"]],"unexpected batch status")
            records[b["id"]][k] = dict(status="ok",nodes=b["nodes"])
    for r in rows:
        k = r["condition"]
        if k in SINGLE:
            need(k not in records[r["id"]] and (r["outcome"]=="ok" or not r["nodes"]), "VLM response")
            nodes = [dict(x,label=base.canonical(x["label"])) for x in r["nodes"]
                     if base.canonical(x["label"])]
            records[r["id"]][k] = dict(status=r["outcome"],nodes=nodes,attempt=r["attempt"])
    need(len(records)==56 and all(set(group)==set(DETECTORS+SINGLE) for group in records.values()),
         "missing inputs")
    return records


def pair(g,q):
    active = [v for v in (g,q) if v["status"]=="ok"]
    if not active:
        return dict(status="upstream_failed",nodes=[])
    added = []
    for prefix,v in (("G",g),("Q",q)):
        if v["status"]!="ok":
            continue
        for x in v["nodes"]:
            if prefix=="Q" and any(x["label"]==y["label"] and
                                   base.d.iou(x["bbox"],y["bbox"])>=.80 for y in added):
                continue
            added.append(dict(x,id=prefix+"."+x["id"]))
    return dict(status="ok",nodes=added)


def combine(visual, detector, policy):
    need(policy in ("all","names") and detector["status"]=="ok", "invalid fusion")
    if visual["status"]!="ok":
        return detector if policy=="all" else dict(status="upstream_failed",nodes=[])
    allowed = {x["label"] for x in visual["nodes"]}
    selected = [x for x in detector["nodes"] if policy=="all" or x["label"] in allowed]
    return base.add(visual,dict(status="ok",nodes=selected))


def build():
    cells = list(grid())
    need(len({r["condition"] for r in cells})==len(cells)==166,"duplicate cell")
    source = candidates()
    items = {}
    receipts = []
    for image,parts in sorted(source.items()):
        parts[PAIR] = pair(parts["G-order"],parts["Q-list"])
        out = {}
        for cell in cells:
            k = cell["condition"]
            if k in parts:
                value = parts[k]
            else:
                value = combine(parts[cell["anchor"]],parts[cell["detector"]],cell["policy"])
            out[k] = value
            receipts.append(dict(id=image,condition=k,status=value["status"],candidates=len(value["nodes"]),
                                 sha256=digest(value)))
        items[image] = out
    sources = {k:sha(p) for k,p in dict(pool=POOLS/"lock.json",batch=BATCH/"receipt.json",
                 inventory=PRIOR/"receipt.json",code=Path(__file__),protocol=HERE/"PROTOCOL.md",
                 merge=Path(base.__file__)).items()}
    manifest = dict(sources=sources,images=len(items),cells=len(cells),rows=len(receipts),
                    states=Counter(x["status"] for x in receipts),grid=digest(cells),results=digest(receipts))
    return items,{"manifest.json":packed(manifest)+b"\n","cells.tsv":m.encode(cells),
                  "outputs.tsv.gz":m.encode(receipts)}


def freeze(save):
    items,files = build()
    blind.publish(LEDGER, files, save)
    print("combined",len(items),"photos",digest(files["manifest.json"]), flush=True)
    return items


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    freeze(parser.parse_args().save)
