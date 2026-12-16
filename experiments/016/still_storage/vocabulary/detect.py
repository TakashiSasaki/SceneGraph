"""Records new detector calls only. No import of reference objects or questions."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from panel import EXP,ROOT,require,save_or_check,sha,digest,packed,stream_rows
sys.path.insert(0,str(EXP/"objects_transfer/batches"))
import group as engine
from group import b,r,d,read
from group import re as audit

RUN=HERE.parent/".local/runs/missing-v1"
SOURCE=HERE.parent/"panel/inputs.jsonl"
BASE=HERE.parent/"baseline/detector/receipt.json"
TERMS=(("vase","whiteboard","tablet","coffee maker","counter","pallet","room"),
       ("fruit","candy","hook","bolt","bead","terminal","compartment"))
WORDS=tuple(k for group in TERMS for k in group)
QUERIES={"group":[". ".join(group)+"." for group in TERMS],"one":[n+"." for n in WORDS]}
MODES=("base","group","one","fixed")
CUTS=(.30,.20)
RULES=("geo","relations")
RECIPE=[Path(__file__),HERE/"PROTOCOL.md",HERE/"relations.py",Path(engine.__file__),
        Path(audit.__file__),HERE.parent/"panel.py",*(p for p in b.VER if p.name!="PLAN.md")]


def key(style,image,index):
    return f"{style}/{image}/{index}"


def arm(style,cut,rule):
    return f"{style}-{round(cut*100)}-{rule}"


def matrix(images):
    jobs,units=[],[]
    for row in images:
        ident=row["id"]
        for name,queries in QUERIES.items():
            for i,text in enumerate(queries):
                jobs.append(dict(task_id=key(name,ident,i),stage="D",condition=name,unit=ident,
                                 image=row["sha256"],query=text))
        for name in MODES:
            group="one" if name=="fixed" else name
            ids=[key(group,ident,i) for i in range(len(QUERIES.get(group,[])))]
            for t in CUTS:
                for rule in RULES:
                    units.append(dict(id=ident,condition=arm(name,t,rule),mode=name,threshold=t,rule=rule,
                                      base="R2-D" if t==.30 else "R2-low",additional=ids))
    return jobs,units


def setup(save=False):
    rows=list(stream_rows(SOURCE))
    require(len(rows)==len({x["id"] for x in rows})==len({x["sha256"] for x in rows})==24 and
            digest(rows)==read(SOURCE.with_name("selection.json"))["inputs"], "panel drift")
    known={w.strip() for line in r.VOCAB for w in line.split(".") if w.strip()}
    require(len(WORDS)==len(set(WORDS))==14 and not known.intersection(WORDS),"repeated word")
    require(audit.r is b and b.r is r and b.d is d and len({p.name for p in RECIPE})==len(RECIPE),
            "incorrect implementation")
    with patch.object(b,"MEDIA",ROOT):
        for row in rows:
            require(set(row)=={"id","path","sha256"},"unexpected input fields")
            b.frame_bytes(row)
    jobs,units=matrix(rows)
    require(len(jobs)==len(units)==384 and len(set(q["task_id"] for q in jobs))==384 and
            len({(q["id"],q["condition"]) for q in units})==384, "duplicate cases")
    cfg=dict(run=RUN.name,sources=rows,source=sha(SOURCE),baseline=sha(BASE),weights=sha(d.ASSETS),
             code={p.name:sha(p) for p in RECIPE},queries=QUERIES,original=r.VOCAB,
             calls=len(jobs),jobs=digest(jobs),outputs=len(units),units=digest(units))
    for name,records in (("recipe.json",[cfg]),("requests.jsonl",jobs),("units.jsonl",units)):
        save_or_check(HERE/"plan"/name,b"".join(packed(x)+b"\n" for x in records),save)
    return cfg,jobs,units


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("freeze","check","D"))
    args=parser.parse_args()
    cfg,jobs,units=setup(args.mode=="freeze")
    print(len(jobs),len(units),digest(cfg))
    if args.mode=="D":
        with patch.object(engine,"RUN",RUN),patch.object(engine,"RECIPE",RECIPE),patch.object(b,"MEDIA",ROOT):
            engine.run(cfg,jobs)
