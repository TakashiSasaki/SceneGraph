"""Read graph views sealed by independent scoring and export a CPU-only evidence cache."""
import argparse
import gzip
from pathlib import Path
import sys
from collections import Counter

from official import EXP,HERE,save,read,sha,digest,packed,check,ec

sys.path.insert(0,str(EXP/"readiness"))
import review_edges as review
from review_edges import run,score
import detector_extras as dx


def panels(parent,child,ident):
    for code,task,state,g in review.views(parent,child,ident,{ident},{ident}):
        if g is None and code in ("C-TQ","C-TG"):
            # The registered score retains the object stage on failed descriptions.
            key = "A-O"+code[-1]+"-P"+code[-1]
            g = dict(nodes=parent.result(f"graph/{key}/{ident}",False)["nodes"],edges=[])
        g = g or dict(nodes=[],edges=[])
        yield code,task,state,g["nodes"],g["edges"]
    if ident in child.plan["decision"]["sample_ids"]:
        task = "D00/"+ident
        ns = [dict(n,uid=n["id"]) for n in parent.result(task,False)["nodes"]]
        allowed = {frozenset(r["id"] for r in pair) for pair in dx.fixed_pairs(ident,ns)}
        rules = dx.rules(ns)
        for code in ("V01","V02"):
            edges = [e for e in rules[code]["edges"] if frozenset((e["subject_id"],e["object_id"])) in allowed]
            yield code,task,"ok" if edges else "empty",ns,edges


def export(write):
    parent,child = (read(EXP/"measurements"/f) for f in ("test-v1.json","test-extra-v1.json"))
    check(all(v["first"]==v["selected"] for v in (parent,child)), "different attempts")
    proof = HERE.parent/"reports/extra/receipt.json"
    signed = read(proof)
    a = run.Source(run.directory("test-v1"))
    b = score.Snapshot(run.directory("test-extra-v1"),a)
    check(a.hashes==signed["parent"] and run.seal(b.folder)==signed["child"] and
          signed["report"]==sha(EXP/"measurements/test-extra-v1.json") and
          signed["registration"]==sha(run.FREEZE),"wrong signed runs")
    check(a.fp==parent["config_sha256"] and b.fp==child["config_sha256"] and
          parent["event_seq"]==a.seq and child["inventory"]["event_seq"]==b.seq,"wrong cut")
    primary = parent["selected"]["rows"]
    extra = {k:v for k,v in child["selected"]["rows"].items() if not k.startswith("V00-")}
    phrase = child["selected"]["phrase"]["rows"]
    expected = {(r["id"],k):r for part in (primary,extra,phrase) for k,rows in part.items() for r in rows}
    check((len(primary),len(extra),len(phrase),len(expected))==(36,44,3,4860),"panel size")
    refs = {r["id"]:r for r in score.log.stream_rows(EXP/"dataset/evaluation/annotations.jsonl")}
    records = []
    for ident in sorted(refs):
        for code,task,state,nodes,edges in panels(a,b,ident):
            y = expected.pop((ident,code))
            det = ec.detect(refs[ident],nodes)
            fwd,rev,_,_ = ec.match(refs[ident],det,edges)
            check((det["both"],bool(fwd),bool(rev),len(edges))==(y["both"],y["hit"],y["reverse"],y["e"]),
                  "primary mismatch "+code+" "+ident)
            records.append(dict(image=ident,condition=code,task=task,status=state,
                                family="fixed" if code in primary else "sample" if code in phrase else "extra",
                                nodes=[{k:n[k] for k in ("uid","label","bbox")} for n in nodes],
                                edges=[{k:e[k] for k in ("subject_id","object_id","predicate")} for e in edges]))
    check(not expected and run.seal(a.folder)==signed["parent"] and run.seal(b.folder)==signed["child"],
          "different run or missing graph")
    rows = sorted(records,key=lambda r:(r["condition"],r["image"]))
    blob = gzip.compress(b"".join(packed(r)+b"\n" for r in rows),mtime=0)
    paths = [Path(__file__),proof,Path(review.__file__),Path(run.__file__),Path(score.__file__),
             Path(dx.__file__),Path(ec.__file__),EXP/"measurements/test-v1.json",
             EXP/"measurements/test-extra-v1.json"]
    stats = dict(proof={k.relative_to(EXP).as_posix():sha(k) for k in paths},
                 archive=digest(blob),graphs=len(rows),states=Counter(r["status"] for r in rows))
    save("views",{"graph.jsonl.gz":blob,"receipt.json":packed(stats)+b"\n"},write)
    print(digest(stats),stats["states"])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    export(p.parse_args().save)
