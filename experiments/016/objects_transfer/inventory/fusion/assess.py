"""Audit detector controls and paired changes, including the influence of a single image."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
from pathlib import Path
from unittest.mock import patch

import combine as c
from combine import need, read, sha, digest, packed, m
import replay

OUT = c.HERE/"reports"
REFERENCE = ("d30",c.DEFAULT)


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf8")),delimiter="\t"))


def pairs(arms):
    for k in REFERENCE:
        for target in arms:
            if k!=target:
                yield "reference",k,target
    for slot in c.grid():
        if slot["policy"] in ("all","names"):
            target, detector, anchor = slot["condition"],slot["detector"],slot["anchor"]
            if detector not in REFERENCE:
                yield "same_detector",detector,target
            yield "same_anchor",anchor,target
            if slot["policy"]=="names":
                source = anchor+".all."+detector
                if source not in REFERENCE:
                    yield "same_inputs",source,target


def controls(files):
    summaries = {(r["condition"],r["iou"]):r for r in rows(files["summary.tsv"]) if r["scope"]=="all"}
    check = rows((c.ROOT/"competition/reports/scores/summary.tsv").read_bytes())
    for d in c.CUTS:
        expected, = [v for v in check if v["condition"]=="bare-"+d[1:]+"-keep"]
        for t,tag in (("0.30","matched30"),("0.50","matched"),("0.70","matched70")):
            need(summaries[d,t]["matched"]==expected[tag],"detector IoU "+d)
        need(all(summaries[d,"0.50"][k]==expected[k] for k in summaries[d,"0.50"]
                 if k not in ("condition","scope","iou")), "detector drift "+d)

    def indexes(data, names):
        return {(names[r["condition"]],r["id"],r["iou"]):
                {k:v for k,v in r.items() if k!="condition"} for r in rows(data) if r["condition"] in names}
    current = indexes(files["images.tsv"],{k:k for k,_ in summaries})
    parent = {k:k for k in c.SINGLE}
    parent.update({k+".fallback":k+".all.d30" for k in c.SINGLE})
    parent["bare-clip1px-24"] = "d30"
    for folder,mapping in ((c.BATCH,{k:k for k in c.BATCHES}),(c.PRIOR,parent)):
        before = indexes((folder/"images.tsv").read_bytes(),mapping)
        need(len(before)==len(mapping)*56*3 and all(current[k]==v for k,v in before.items()),
             "different control "+str(folder))


def omit(values):
    need(len(values)>1,"missing data")
    total = sum(values)
    return total-max(values),total-min(values)


def influence(files):
    image = defaultdict(list)
    for r in rows(gzip.decompress(files["paired_images.tsv.gz"])):
        if r["comparison"]=="reference" and r["iou"]=="0.50":
            image[r["base"],r["test"]].append(r)
    for (a,b),values in image.items():
        need(len(values)==len({v["id"] for v in values})==56, "missing image")
        delta = [int(v["delta"]) for v in values]
        false = [int(v["test_emitted"])-int(v["base_emitted"]) for v in values]
        lo,hi = omit(delta)
        flo,fhi = omit(false)
        yield dict(base=a,test=b,delta=sum(delta),omit_min=lo,omit_max=hi,
                   more=sum(x>0 for x in delta),less=sum(x<0 for x in delta),
                   absent_delta=sum(false),absent_omit_min=flo,absent_omit_max=fhi,
                   new_absent=sum(int(v["new_absent"]) for v in values),
                   cleared=sum(int(v["cleared_absent"]) for v in values),
                   robust=int(lo>=0 and fhi<0),peak_image=values[delta.index(max(delta))]["id"])


def frontier(data):
    """Retain all ties. This diagnostic does not choose a deployment threshold."""
    for x in data:
        a,b = int(x["matched"]),int(x["absent_emitted"])
        def preferable(y):
            p,q = int(y["matched"]),int(y["absent_emitted"])
            return p>=a and q<=b and (p>a or q<b)
        if not any(map(preferable,data)):
            yield x


def evaluate():
    items = c.freeze(False)
    gold = {v["id"]:v for v in replay.stream_rows(replay.TRUTH)}
    need(sha(replay.TRUTH)==read(c.BATCH/"receipt.json")["truth"]==
         read(c.ROOT/"reports/all/receipt.json")["truth"], "different references")
    with patch.object(m,"comparisons",pairs):
        files = m.tables(items,gold)
    controls(files)
    influence_rows = list(influence(files))
    need(len(influence_rows)==2*165, "comparison count")
    files["influence.tsv"] = m.encode(influence_rows)
    all_rows = [x for x in rows(files["summary.tsv"]) if x["scope"]=="all" and x["iou"]=="0.50"]
    files["frontier.tsv"] = m.encode(sorted(frontier(all_rows),key=lambda x:int(x["absent_emitted"])))
    receipt = dict(protocol=sha(c.LEDGER/"manifest.json"),truth=sha(replay.TRUTH),code=sha(Path(__file__)),
                   matching=sha(Path(m.__file__)),detector=sha(c.ROOT/"competition/reports/scores/summary.tsv"),
                   cells=len(all_rows),images=len(gold),files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    return files


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    results = evaluate()
    replay.store(results,OUT,parser.parse_args().save)
    print("fusion",digest(results["receipt.json"]))
