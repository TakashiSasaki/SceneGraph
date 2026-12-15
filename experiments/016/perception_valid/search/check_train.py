"""Prove this split adapter reproduces all the original selected training scores."""
from pathlib import Path
import gzip
import json
from score_valid import v, check, s
import score_valid as scoring
from compare import additional


def main():
    old = v.DEV/"five_score/tables"
    baseline = v.DEV/"credible/tables"
    data = v.r.inputs()[1]+additional()[0]
    times = v.clock(v.DEV.parent/"perception_media")
    queries,controls = v.generate(data,times)
    check(v.replay.compress(controls)==(baseline/"orders.jsonl.gz").read_bytes(),"controls changed")
    order = [q for q in queries if q["condition"].startswith("five-")]
    check(v.replay.compress(order)==(old/"orders.jsonl.gz").read_bytes(),"five ranks changed")
    expected = [q for q in queries if not q["condition"].startswith("five-")]
    check(v.replay.compress(expected)==(v.DEV/"last_seen/tables/orders.jsonl.gz").read_bytes(),"ranks changed")
    refs = v.c.assess.refs()
    check(times==s.official_timeline(refs),"clock changed")
    outputs = scoring.measure(data,times,queries,controls,refs)
    count = 0
    for k,blob in outputs.items():
        if k.startswith("expanded_") or k=="paired_events.tsv":
            continue
        path = baseline/k.removeprefix("control_") if k.startswith("control_") else old/k
        want = path.read_bytes()
        if k=="search_queries.tsv.gz":
            # Individual five-word searches used to be appended as a separate run.
            left,right = [gzip.decompress(b).splitlines() for b in (blob,want)]
            check(left[:1]==right[:1] and sorted(left[1:])==sorted(right[1:]),"changed search results")
        else:
            check(blob==want,"mismatch "+k)
        count += 1
    check(count==17,"reference count")
    try:
        v.generate(data[:-1],times)
    except ValueError:
        pass
    else:
        raise AssertionError("missing frame not rejected")
    print("verified",len(queries),len(controls),count,"tables",len(outputs),"including expansion")


if __name__=="__main__":
    main()
