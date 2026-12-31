"""Distinguish a complete response, retained nodes, and surviving edges in sealed R1 outputs."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from capture import HERE, require
from direct import EGO, GAP, pack


def summarize(result):
    """Audit existing filtering without relabeling a single edge."""
    raw=result["data"]["edges"]
    kept=result["edges"]
    rejected=result["issues"]
    nodes={n["id"] for n in result["nodes"]}
    require(len(nodes)==len(result["nodes"]) and Counter(map(pack,raw))==Counter(map(pack,kept+rejected)),
            "node identity or edge partition")
    valid=set()
    for edge in kept:
        s,p,o=edge["subject_id"],edge["predicate"],edge["object_id"]
        require(s!=o and {s,o}<=nodes and (s,p,o) not in valid,"invalid retained edge")
        valid.add((s,p,o))
    self_count=sum(x["subject_id"]==x["object_id"] for x in raw)
    return dict(nodes=len(nodes),raw_edges=len(raw),rejected=len(rejected),self_edges=self_count,
                kept=len(kept),self_only=int(len(raw)>0 and len(raw)==self_count))


def records(source,model):
    seen=set()
    for path in sorted(source.dest.glob(model+"-*.jsonl.gz")):
        with gzip.open(path,"rb") as f:
            for row in map(json.loads,f):
                task=row["task"]
                unit=task["unit_id"]
                if task["task_id"]!=f"R1-{model}/{unit}":continue
                require(unit not in seen,"duplicate R1 frame")
                seen.add(unit)
                attempt=row["trials"][-1]
                end=attempt["end"]
                if end["outcome"]!="ok":continue
                obj,=[json.loads(r["text"]) for r in attempt["artifacts"] if r["metadata"]["kind"]=="response"]
                require(obj["outcome"]==end["outcome"],"outcome mismatch")
                yield dict(number=source.number,model=model,index=len(seen),unit=unit,**summarize(obj["result"]),
                           source=path.relative_to(HERE).as_posix(),attempt=end["attempt_id"])


def table(write=False):
    rows=[]
    totals=[]
    for source in (EGO,GAP):
        for model in "QG":
            final=list(records(source,model))
            rows.extend(final)
            frame=0
            for f in sorted(source.dest.glob(model+"-*.jsonl.gz")):
                frame=int(f.name.split(".")[0].split("-")[-1])
            if not frame:continue
            totals.append(dict(number=source.number,model=model,frames=frame,r1_ok=len(final),
                               with_nodes=sum(bool(r["nodes"]) for r in final),
                               with_edges=sum(bool(r["kept"]) for r in final),
                               only_self_references=sum(r["self_only"] for r in final),
                               no_edges_proposed=sum(r["raw_edges"]==0 for r in final),
                               **{k:sum(r[k] for r in final) for k in ("raw_edges","rejected","self_edges","kept")}))
    for key,data in [("direct-graphs",rows),("direct-graph-counts",totals)]:
        out=io.StringIO()
        w=csv.DictWriter(out,data[0].keys(),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(data)
        b=out.getvalue().encode()
        p=HERE/"paired"/(key+".tsv")
        if write:p.write_bytes(b)
        require(p.read_bytes()==b,"stale "+key)
    return totals


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    for row in table(p.parse_args().write):print(row)
