"""Count initial and revised judgments separately. Never infer human times from UI checks."""
import argparse
from collections import defaultdict,Counter
from datetime import datetime
from pathlib import Path
from statistics import median
import json

from make_packet import HERE, BASE, PRIVATE, METHODS, PROTOCOL, blind, read, sha, require
from origins import stream_rows


def seconds(rows):
    vals=list(rows)
    return dict(n=len(vals),visible_median_s=median(r["active_ms"] for r in vals)/1000 if vals else None,
                wall_median_s=median(r["elapsed_ms"] for r in vals)/1000 if vals else None,
                visible_total_s=sum(r["active_ms"] for r in vals)/1000,
                wall_total_s=sum(r["elapsed_ms"] for r in vals)/1000)


def aggregate(mapping,rows):
    memberships={m:{cid for cid,links in mapping.items() if any(x["method"]==m for x in links)}
                 for m in METHODS}
    people=defaultdict(lambda:defaultdict(dict))
    for row in rows:
        case=row["case_id"]
        person=row["reviewer"].strip()
        require(row["protocol"]==PROTOCOL and case in mapping and person and person==row["reviewer"],
                "unknown packet, case or reviewer")
        stamp=datetime.fromisoformat(row["time"])
        require(stamp.tzinfo is not None,"missing time zone")
        require(all(type(row[k]) is int and row[k]>=0 for k in ("elapsed_ms","active_ms","away_ms"))
                and row["elapsed_ms"]==row["active_ms"]+row["away_ms"],"invalid timing")
        blind.verdict(row)
        if "不明" in [row[k] for k in ("subject","object","relation")]:
            require(row["note"].strip(),"missing reason")
        require(people[person][case].setdefault(stamp,row)==row,"conflicting revisions")
    reports={}
    for person,history in people.items():
        first={cid:items[min(items)] for cid,items in history.items()}
        last={cid:items[max(items)] for cid,items in history.items()}
        allrows=[r for log in history.values() for r in log.values()]
        def group(keys):
            done=sorted(set(first)&keys)
            return dict(cases=len(keys),remaining=len(keys)-len(done),first=seconds(first[i] for i in done),
                        latest=Counter(blind.verdict(last[i]) for i in done))
        reports[person]=dict(overall=group(set(mapping)),revisions=len(allrows)-len(first),
                             with_revisions=seconds(allrows),
                             by_method={m:group(keys) for m,keys in memberships.items()})
    return dict(protocol=PROTOCOL,unique=len(mapping),reviewers=reports)


def status(files):
    proof=read(HERE/"summary.json")
    require(proof["protocol"]==PROTOCOL and
            all(sha(BASE/p)==v for p,v in proof["hashes"].items()), "review material changed")
    return aggregate(read(PRIVATE/"mapping.json"),(r for p in files for r in stream_rows(p)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history",nargs="*",type=Path)
    print(json.dumps(status(parser.parse_args().history),ensure_ascii=False,indent=2))
