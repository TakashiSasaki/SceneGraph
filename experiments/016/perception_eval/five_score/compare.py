"""Extend the original paired analysis while verifying that the four old arms are unchanged."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
FIVE = EXP/"five"
sys.path.insert(0,str(EXP/"last_seen"))
import evaluate as e
from evaluate import r, s, assess, digest, packed, sha, check, replay

NEW = ("five-30","five-20")
ARMS = tuple(r.CONDITIONS[:2])+NEW+tuple(r.CONDITIONS[2:])


def additional():
    cfg = r.read(FIVE/"registration/config.json")
    ref = r.read(EXP/"registration/config.json")
    proof = r.read(FIVE/"predictions/receipt.json")
    check(all(cfg[k]==ref[k] for k in ("source","sources","cuts","versions")) and
          cfg["queries"]=={"five":[" ".join(r.QUERIES["single"])]} and cfg["n"]==620 and
          digest(cfg)==proof["job"] and set(proof["hashes"])=={"candidates.jsonl.gz","attempts.jsonl.gz"} and
          all(sha(FIVE/"predictions"/k)==v for k,v in proof["hashes"].items()),"five-word input or output")
    with gzip.open(FIVE/"predictions/candidates.jsonl.gz") as f:
        rows = list(map(json.loads,f))
    check(digest([dict(id=x["id"],condition=x["condition"]) for x in rows])==cfg["units"]
          and len(rows)==cfg["outputs"]==1240,"prediction sequence")
    return rows,proof,cfg["queries"]


def project(rows,selectors):
    groups = defaultdict(list)
    for row in rows:
        groups[row["clip"],row["condition"]].append(row)
    with patch.dict(r.QUERIES,selectors):
        qs = [q for v,clock in r.times().items() for c in NEW for limit in r.DEADLINES
              for q in r.project(v,clock,limit,c,groups[v,c])]
    check(len(groups)==50 and len(qs)==500,"five-word question count")
    return qs


def verify_prior(files,directory):
    for key,blob in files.items():
        raw = (directory/key).read_bytes()
        if key.endswith(".gz"):
            blob,raw = gzip.decompress(blob),gzip.decompress(raw)
        lines = blob.splitlines(keepends=True)
        fields = lines[0].decode().strip().split("\t")
        idx = [fields.index(k) for k in ["condition","base","test"] if k in fields]
        check(len(idx) in (1,2),"columns")
        old = b"".join(line for line in lines if not any(
            line.split(b"\t")[i].decode() in NEW for i in idx))
        check(old==raw,"prior scores differ "+key)


def calculate(save):
    pred,orig,prior = r.run(False)
    more,proof,selectors = additional()
    qs = project(more,selectors)
    data = replay.compress(qs)
    rank = dict(prior=digest(prior),five=digest(proof),orders=digest(data),n=len(qs),
                source=sha(Path(__file__)),plan=sha(HERE/"PLAN.md"))
    replay.store({"orders.jsonl.gz":data,"retrieval.json":packed(rank)+b"\n"},HERE/"tables",save)
    refs = assess.refs()
    clock = s.official_timeline(refs)
    check({k:list(v.values()) for k,v in clock.items()}==r.times(),"timeline")
    annotations = {x["video"]:s.references(x)[0] for x in refs}
    with patch.object(s,"CONDITIONS",ARMS),patch.object(r,"CONDITIONS",list(ARMS)):
        detection = s.tables(pred+more,refs)
        results = e.evaluate(orig+qs,annotations,clock)
        summary = list(e.summarize(results))
        comparisons = list(e.contrasts(results))
    check(len(results)==4500 and len(summary)==216 and len(comparisons)==108,"analysis count")
    for a in summary:
        check(a["n"]==a["second_1"]+a["lost_rank"]+a["no_match"]+a["no_near_sample"]
              and a["exact_1"]<=a["second_1"]<=a["second_3"]<=a["opportunity"],"totals")
    search = {"queries.tsv.gz":s.encode(results,compress=True),"summary.tsv":s.encode(summary),
              "paired.tsv":s.encode(comparisons)}
    verify_prior(detection,EXP/"assessment/detector")
    verify_prior(search,EXP/"last_seen/tables")
    files = {**detection,**{"search_"+key:value for key,value in search.items()}}
    receipt = dict(retrieval=digest(rank),positive_reference=sha(assess.TRUTH),arms=ARMS,
                   seed=e.SEED,replicates=e.DRAWS,numpy=e.np.__version__,
                   scripts={m.__name__:sha(Path(m.__file__)) for m in (e,r,s,assess)},
                   hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    replay.store(files,HERE/"tables",save)
    print(detection["summary.tsv"].decode())
    print(s.encode([a for a in summary if a["rule"]=="latest" and a["label"]=="all"
                    and a["limit"]=="full"]).decode())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    calculate(parser.parse_args().save)
