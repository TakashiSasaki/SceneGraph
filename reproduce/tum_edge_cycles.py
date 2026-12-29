"""Find repeated groups of complete relationship triples in published TUM outputs.

Work with raw emitted order, before discarding self-edges, unresolved IDs or
duplicates. Assess both suffixes and earlier prefixes, including normal stops.
"""
import argparse
from collections import defaultdict
import gzip
import json

import tum_recheck as rc
from generation_limits import complete_objects
from tum_recheck import td, audit, unique, tsv, write_or_verify, check


def cycles(items):
    """Return 1-based index when k copies first finish and shortest triplicated suffix.

    For a lag w, c matching entries at that lag give floor(c/w)+1
    complete copies at the current position. Break ties by shorter width.
    """
    n = len(items)
    first3 = first8 = single = width8 = tail = copies = 0
    for width in range(1,n//3+1):
        count = 0
        for pos in range(width,n):
            count = count+1 if items[pos]==items[pos-width] else 0
            if count<2*width:
                continue
            if not first3 or pos+1<first3:
                first3 = pos+1
            if count>=7*width:
                if width==1 and not single:
                    single = pos+1
                if not first8 or pos+1<first8:
                    first8,width8 = pos+1,width
        if not tail and count>=2*width:
            tail,copies = width,1+count//width
    return dict(first3=first3,single8=single,first8=first8,width8=width8,
                suffix_width=tail,suffix_copies=copies)


def observations(model,n):
    if not n:
        base = rc.gate.BASE/"through-6"
        selected = [x for x in td.rows(base/"calls.tsv.gz") if x["condition"] in ("R1-Q","R1-G")]
        check(len(selected)==2*sum(td.CLIPS.values()),"incomplete direct replies")
    else:
        base = rc.HOME/model/f"through-{n}"
        selected = [x for clip in td.indices(n) for x in td.rows(rc.HOME/model/clip/"outcomes.tsv.gz")
                    if x["kind"]=="reply"]
        summary = [x for x in rc.gl.read_table(base/"changes.tsv") if x["first"]=="all"]
        check(len(selected)==sum(int(x["calls"]) for x in summary),"incomplete rechecks")
    by = unique(selected,"attempt")
    result = {}
    for rel in sorted({r["raw_file"] for r in selected}):
        p = audit.ROOT/rel
        check(p.resolve()==p and p.is_relative_to(td.BASE) and p.name=="responses.jsonl.gz","source path")
        with gzip.open(p,"rb")as f:
            for rec in map(json.loads,f):
                key = rec["attempt"]
                if (key,) not in by:
                    continue
                a = by[key,]
                check(key not in result and rec["task"]==a["task"] and a["raw_file"]==rel and
                      audit.digest(rec["raw"].encode())==a["response"],"changed response")
                obj = json.loads(rec["raw"])
                content = obj["choices"][0]["message"]["content"]
                check(audit.digest(content.encode())==a["body"],"wrong content")
                edges = [(e["subject_id"],e["predicate"],e["object_id"])
                         for kind,e in complete_objects(content) if kind=="edges"]
                if not n:
                    check(len(edges)==int(a["complete_edges"]),"changed relation parser")
                run = 0
                for e in reversed(edges):
                    if e!=edges[-1]:
                        break
                    run += 1
                check(run==int(a["edge_run"]),"changed last run")
                fts = cycles(edges)
                stop,width = fts["first8"],fts["width8"]
                block = edges[stop-width:stop]
                state = a["status"] if a["status"] in ("truncated","invalid") else "ok"
                check(state==a.get("outcome",state) and
                      (state=="truncated")== (obj["choices"][0]["finish_reason"]=="length"),"outcome mismatch")
                result[key] = dict(clip=a["clip"],frame=a["frame"],condition=a["condition"],attempt=key,
                                   outcome=state,boundary=a["boundary"],generated=a["generated"],spare=a["spare"],
                                   complete=len(edges),distinct=len(set(edges)),last_run=run,**fts,
                                   block=" / ".join(" ".join(e) for e in block) or "-")
    check(len(result)==len(selected),"missing response")
    return base,[result[r["attempt"]] for r in selected]


def summarize(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["condition"],row["outcome"]].append(row)
    for cond in sorted({r["condition"]for r in rows}):
        for outcome in ("ok","invalid","truncated"):
            rs = grouped[cond,outcome]
            def count(f):
                return sum(bool(f(a))for a in rs)
            yield dict(condition=cond,outcome=outcome,calls=len(rs),
                       last_single8=count(lambda x:x["last_run"]>=8),
                       single8=count(lambda x:x["single8"]),any3=count(lambda x:x["first3"]),
                       any8=count(lambda x:x["first8"]),
                       extra8=count(lambda x:x["first8"] and not x["single8"]),
                       earlier8=count(lambda x:x["first8"] and x["first8"]<x["complete"]),
                       longest_width8=max((x["width8"]for x in rs),default=0))


def sections(rows):
    scopes = (("desk",td.ORDER[:3]),("office",td.ORDER[3:4]),("cabinet",td.ORDER[4:]))
    for name,clips in scopes:
        part = [r for r in rows if r["clip"] in clips]
        for result in summarize(part):
            yield dict(scene=name,**result)


def collect(model,n,save):
    base,rows = observations(model,n)
    write_or_verify(base,{"edge-cycles.tsv":tsv(list(summarize(rows))),
                          "edge-prefixes.tsv.gz":tsv(rows), "edge-scenes.tsv":tsv(list(sections(rows)))},save)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_mutually_exclusive_group(required=True)
    s.add_argument("--direct",action="store_true")
    s.add_argument("--model",choices=("Q","G"))
    p.add_argument("--through",type=int,choices=range(1,7))
    p.add_argument("--write",action="store_true")
    arg = p.parse_args()
    check(bool(arg.model)==bool(arg.through),"use --direct alone or --model with --through")
    collect(arg.model,arg.through,arg.write)
