"""Distinguish a near miss by one source frame from a much older last candidate."""
from collections import Counter,defaultdict
from pathlib import Path
import statistics
from household_frame import BASE,HERE,INPUT,packed,preserve,read,sha,require,stream_rows


def measure(family,method,query,clip,returned,reference,had_match):
    if returned is None:
        return "miss",None
    if reference is None:
        return "unannotated",None
    dt=returned-reference
    if dt==0:
        return ("exact" if had_match else "wrong_target"),dt
    return ("future" if dt>0 else "adjacent" if dt>=-34 else "stale"),dt


def clocks(m):
    path=BASE/("assessment-"+m+".jsonl")
    frame_summary=read(HERE/"measurements"/("household-frame-"+m+"-v1.json"))
    require(sha(path)==frame_summary["details"] and sha(INPUT.with_name("truth.jsonl"))==frame_summary["truth"],
            "wrong reference")
    for row in stream_rows(path):
        for clip in row["clips"]:
            yield ("frame",row["method"],row["question"],clip["clip"],clip["latest"],
                   clip["reference"],clip["last"])


def summary(entries):
    allrows=[]
    totals=defaultdict(Counter)
    absdt=defaultdict(list)
    seen=set()
    for row in entries:
        family,method,query,clip,returned,reference,exact=row
        key=family+"/"+method
        require((key,query,clip) not in seen,"duplicate")
        seen.add((key,query,clip))
        outcome,dt=measure(*row)
        require(exact==(outcome=="exact"),"inconsistent")
        allrows.append(dict(family=family,method=method,q=query,clip=clip,returned=returned,
                            latest=reference,delta_ms=dt,status=outcome))
        if reference is not None:
            totals[key]["annotated"]+=1
            totals[key][outcome]+=1
            if dt is not None:
                absdt[key].append(abs(dt))
    for k,stats in totals.items():
        values=absdt[k]
        stats["returned"]=len(values)
        stats["median_absolute_ms"]=statistics.median(values) if values else None
        stats["max_absolute_ms"]=max(values,default=None)
    return totals,allrows


def run():
    totals,rows=summary([r for m in "QG" for r in clocks(m)])
    require(len(totals)==20 and len(rows)==20*21*3 and all(v["annotated"]==15 for v in totals.values()),
            "incomplete cohort")
    evidence=BASE/"clock.jsonl"
    preserve(evidence,b"".join(packed(r)+b"\n" for r in rows))
    report=dict(program=sha(Path(__file__)),source={m:sha(BASE/("assessment-"+m+".jsonl")) for m in "QG"},
                evidence=sha(evidence),metrics=totals,
                scope="Frame only. Adjacent = at most 34 ms earlier. Error among returns in annotated clips.")
    preserve(HERE/"measurements/household-frame-clock-v1.json",packed(report)+b"\n")
    for k,v in totals.items():
        if k.endswith(("/prefer","/product","/qualifier")):
            print(k,dict(v))


if __name__=="__main__":
    run()
