"""Rerun the previous tie and IoU audit on all frozen crossed combinations."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse

from evaluate import HERE,RESULT,c,require,d,sha,packed,digest,zipped,read,freeze,count_inside
import sensitivity as se


def run(save):
    score=read(HERE/"receipt.json")
    for path,h in score["inputs"].items():
        require(sha(d.ROOT/path)==h,"input drift")
    require(sha(RESULT)==read(HERE/"source.json")["files"][RESULT.name] and
            all(sha(HERE/k)==v for k,v in score["hashes"].items()),"results drift")
    refs,queries=c.refs()
    grouped=defaultdict(list)
    for q in queries:
        grouped[q["image"]].append(q)
    rows=[]
    totals=defaultdict(Counter)
    for g,r in zip(c.unpack(RESULT),c.unpack(HERE/"matches.jsonl.gz"),strict=True):
        i=g["id"]
        q,=[q for q in grouped[i] if q["kind"]=="where"]
        ranks=se.rank_intervals(q,g["nodes"])
        for cut in se.CUTOFFS:
            result=c.score(g,refs[i],grouped[i],threshold=cut)
            if cut==.50:
                require(result==r["score"],"baseline changed")
            z,case=se.audit(g,refs[i],q,result,cut,ranks)
            require(case["task"]==r["task"],"task order")
            z.update(count_inside(result)[0])
            totals[result["medium"],g["condition"],cut].update(z)
            rows.append(case)
    require(len(rows)==10368 and len(totals)==864,"audit coverage")
    table=[]
    for (medium,cond,cut),z in sorted(totals.items()):
        require((z["n"],z["inside"])==((16,20) if medium=="real" else (8,68)),"questions")
        table.append(dict(medium=medium,condition=cond,threshold=cut,**z))
    out={"ties.tsv":c.as_tsv(table),"ties.jsonl.gz":zipped(rows)}
    proof=dict(source=sha(HERE/"receipt.json"),helper=sha(Path(se.__file__)),code=sha(Path(__file__)),
               cutoffs=list(se.CUTOFFS),queries=len(rows),files={k:digest(v) for k,v in out.items()})
    for k,v in out.items():
        freeze(HERE/k,v,save)
    freeze(HERE/"ties.json",packed(proof)+b"\n",save)
    print(len(rows),digest(proof))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--save",action="store_true")
    run(cli.parse_args().save)
