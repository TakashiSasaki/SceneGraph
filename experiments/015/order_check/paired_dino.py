"""Post-hoc paired DINO effects with subject-first vs object-first JSON field order."""
from collections import Counter,defaultdict
import argparse
import csv
import json
import sys
import numpy as np
from value_order import HERE,EXP,HOME,digest,packed,read,sha,verify
sys.path.insert(0,str(EXP))
import evaluate_core as core


def load(phase):
    directory = EXP/"field_order/reports"/phase
    info = read(directory/"summary.json")
    path = directory/"changes.tsv"
    verify(sha(path)==info["changes_sha256"],"primary result changed")
    with path.open(encoding="utf-8",newline="") as f:
        rows = list(csv.DictReader(f,delimiter="\t"))
    return rows,info["scores"],directory/"summary.json"


def contrast(weight,changes):
    scores=np.asarray(changes,dtype=int)
    return dict(total=int(scores.sum()),rate=float(scores.mean()),
                interval=np.percentile(weight@scores/len(scores),[2.5,97.5]).tolist(),
                counts=Counter(map(str,changes)))


def run(save):
    m,ms,p1=load("main")
    d,ds,p2=load("dino")
    cells=defaultdict(list)
    scores={**ms,**ds}
    for r in m+d:
        if r["arm"]=="fields":
            cells[r["condition"]].append(r)
    first=cells["A-OQ-PQ"]
    verify(len({r["id"] for r in first})==len(first)==40,"different images")
    weights=core.bootstrap_weights(first)
    def values(code):
        rows=cells[code]
        verify([(r["id"],r["group"]) for r in first]==[(r["id"],r["group"]) for r in rows],
               "row order changed "+code)
        state=scores[code+"/fields"]
        for stage in ("base","first"):
            verify(sum(int(r[stage]) for r in rows)==state[stage]["hit"] and
                   not state[stage]["missing"],"incorrect member "+code)
        delta=[int(r["first"])-int(r["base"]) for r in rows]
        verify(np.allclose(contrast(weights,delta)["interval"],state["contrast"]["delta_ci95"]),"sampling drift")
        return rows
    output=[]
    for model in "QG":
        ref=f"A-O{model}-P{model}"
        for v,alt in (("replace","A-D-P"+model),("add",f"A-O{model}D-P{model}")):
            differences=[]
            for a,b in zip(values(ref),values(alt),strict=True):
                old=int(b["base"])-int(a["base"])
                new=int(b["first"])-int(a["first"])
                differences.append(dict(image=a["id"],group=a["group"],old=old,new=new,interaction=new-old,
                                        extra_edges=int(b["first_edges"])-int(a["first_edges"])))
            table={k:contrast(weights,[r[k] for r in differences]) for k in ("old","new","interaction","extra_edges")}
            output.append(dict(model=model,variant=v,reference=ref,candidate=alt,comparisons=table,
                               paired=differences))
    result=dict(inputs={p.relative_to(HOME).as_posix():sha(p) for p in
                        (p1,p2,HERE/"paired_dino.py",HERE/"value_order.py",EXP/"evaluate_core.py")},
                seed=core.SEED,draws=core.REPS,version=np.__version__,comparisons=output)
    b=packed(result)+b"\n"
    path=HERE/"reports"/"paired-dino.json"
    if save and not path.exists():
        with path.open("xb") as f:
            f.write(b)
    verify(path.read_bytes()==b,"changed paired DINO results")
    print(sha(path))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    run(cli.parse_args().save)
