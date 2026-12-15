"""Verify the inclusive half-IoU scorer against the first pass with no changes to ranks."""
from pathlib import Path
from collections import Counter
from book_crops import HERE,OUT,MEDIA,rows,score,stored,sha,digest,read,packed,require


def run():
    first=OUT.parent/"book-crops-v1"
    a,b=[read(p/"tasks.json") for p in (first,OUT)]
    require(a["tasks"]==b["tasks"] and len(a["tasks"])==192,"changed transform")
    for p in (first,OUT):
        x=read(p/"complete.json")
        require(x["tasks"]==sha(p/"tasks.json") and x["rankings"]==sha(p/"ranks.jsonl") and
                len(x["raw"])==192 and all(sha(p/"tsv"/f)==s for f,s in x["raw"].items()),"changed input")
    aa=read(first/"complete.json")
    bb=read(OUT/"complete.json")
    require(all(aa[k]==bb[k] for k in ("raw","words","rankings")),"different OCR output")
    ranks=rows(OUT/"ranks.jsonl")
    labels={r["id"]:r for r in rows(MEDIA/"truth.jsonl")}
    measured=read(HERE/"measurements/book-crops-v2.json")
    require(sha(OUT/"complete.json")==measured["seal"] and len(ranks)==len(measured["results"])==264,
            "different collection")
    times=rows(OUT/"attempts.jsonl")
    require(sha(OUT/"attempts.jsonl")==measured["timings"] and
            Counter((r["request"],r["event"]) for r in times)==Counter((m["name"],event)
                for m in b["tasks"] for event in ("start","end")),"incomplete timing")
    for r,d in zip(ranks,measured["results"],strict=True):
        ref=labels[r["id"]]
        require(d==dict(id=r["id"],method=r["method"],kind=ref["kind"],**score.grade(r["ranked"],ref)),
                "different rescoring")
    report=dict(tasks=len(a["tasks"]),tsvs=len(bb["raw"]),rankings=len(ranks),words=bb["words"],
                rank_file=bb["rankings"],code=sha(Path(__file__)),scorer=sha(MEDIA/"score.py"),
                original=sha(first/"complete.json"),final=sha(OUT/"complete.json"),
                seconds=sum(r["seconds"] for r in times if r["event"]=="end"))
    stored(HERE/"measurements/book-replay-v2.json",packed(report)+b"\n")
    print(report)


if __name__=="__main__":
    run()
