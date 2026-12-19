"""Evaluate the crossed graph archive and verify both sets of existing controls."""
from collections import Counter,defaultdict
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import measure
from expand import HERE,PRIOR,PANEL,RESULT,PLAN,a,c,design,sha,digest,packed,freeze,zipped,require,read,d
require(Path(measure.__file__).resolve()==a.HERE/"measure.py","incorrect photo scorer")


def rows(path):
    return {(x["id"],x["condition"]):x for x in c.unpack(path)}


def count_inside(result):
    refs={r["id"]:r for r in result["objects"]}
    z=Counter(inside=0,child=0,parent=0,inside_both=0,inside_hit=0,inside_reverse=0)
    evidence=[]
    for x in refs.values():
        if x["predicate"]!="inside" or "both" not in x:
            continue
        y=refs[x["target"]]
        require(x["both"]==bool(x["typed"] and y["typed"]),"wrong pair")
        z.update(inside=1,child=int(bool(x["typed"])),parent=int(bool(y["typed"])),
                 inside_both=int(x["both"]),inside_hit=int(x["hit"]),inside_reverse=int(x["reverse"]))
        evidence.append(dict(child=x["id"],parent=y["id"],ids=[x["typed"],y["typed"]],hit=x["hit"]))
    return z,evidence


def check(row,ref):
    require(all(v==ref[k] for k,v in row.items() if k not in {"source","condition"}),"prior score changed")


def evaluate(save=False):
    tasks=design()
    seal=read(HERE/"source.json")
    require(seal["plan"]==sha(PLAN) and all(sha(HERE/k)==h for k,h in seal["files"].items()),"source drift")
    prior=read(measure.MEASURES)
    paths=[a.HERE/"matches.jsonl.gz",PRIOR/"details.jsonl.gz"]
    require(sha(paths[0])==prior["files"][paths[0].name] and
            sha(paths[1])==read(PRIOR/"receipt.json")["sha256"][paths[1].name],"missing controls")
    labels,vocab=map(rows,paths)
    refs,queries=c.refs()
    grouped=defaultdict(list)
    for q in queries:
        grouped[q["image"]].append(q)
    totals=defaultdict(Counter)
    controls=Counter()
    output=[]
    for job,g,t in zip(tasks,c.unpack(RESULT),c.unpack(HERE/"trace.jsonl.gz"),strict=True):
        cond,i=g["condition"],g["id"]
        require(job==cond+"/"+i==t["task"] and digest(g)==t["source"],"changed graph")
        family,cut,method,budget,rule=cond.split("-")
        row=c.score(g,refs[i],grouped[i])
        start=labels[i,cond.split("-",1)[1]]
        if family=="base":
            check(row,start)
            controls["labels"]+=1
        if method=="native" and budget=="full":
            check(row,vocab[i,f"{family}-{cut}-{rule}"])
            controls["vocabulary"]+=1
        counts,pairs=count_inside(row)
        counts.update(row["counts"])
        counts.update(added=t["added"],conflicting=measure.conflict(g["nodes"])["conflict_nodes"])
        delta,changes=measure.compare(start,row,refs[i])
        counts.update(delta)
        for tag in (row["scene"],"*"):
            totals[row["medium"],tag,cond].update(counts)
        output.append(dict(task=job,score=row,pairs=pairs,delta=changes))
    require(controls=={"labels":864,"vocabulary":384} and len(output)==3456,"coverage")
    summary=[]
    for (medium,scene,cond),z in sorted(totals.items()):
        if scene=="*":
            require((z["n"],z["refs_typed"],z["inside"])==((16,47,20) if medium=="real" else (8,183,68)),
                    "wrong denominator")
        summary.append(dict(medium=medium,scene=scene,condition=cond,**z))
    require(len(summary)==2*9*144,"scene totals")
    fields=sorted({k for z in totals.values() for k in z})
    result={"summary.tsv":c.as_tsv([{k:r.get(k,0) for k in ["medium","scene","condition"]+fields}
                                    for r in summary]),"matches.jsonl.gz":zipped(output)}
    files=[HERE/"source.json",PANEL/"evaluation/lock.json",*paths,measure.MEASURES,
           PRIOR/"receipt.json",a.HERE/"measure.py",a.HERE.parent/"assess.py"]
    receipt=dict(inputs={p.relative_to(d.ROOT).as_posix():sha(p) for p in files},
                 controls=controls,rows=len(output),hashes={k:digest(v) for k,v in result.items()})
    for k,v in result.items():
        freeze(HERE/k,v,save)
    freeze(HERE/"receipt.json",packed(receipt)+b"\n",save)
    print(controls,len(output),digest(receipt))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    evaluate(p.parse_args().save)
