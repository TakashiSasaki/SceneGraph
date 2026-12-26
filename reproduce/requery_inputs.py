"""Verify the two frozen last-box request grids with only the Python standard library."""
from collections import Counter, defaultdict
import csv
import gzip
from pathlib import Path
import re

from diagnose_recognition import digest, read, require

DEST = Path(__file__).resolve().parent/"inventory/requery"
HEX = re.compile("[0-9a-f]{64}")


def verify(group,plan,data):
    box = group=="box"
    limit = 18967 if box else 20400
    expected_ids = range(570) if box else range(210,391)
    segment = "ego_7115c084e3af" if box else "freiburg1_desk"
    expected = {f"{segment}:{i:08d}" for i in expected_ids}
    local = {f"{segment}:{i:08d}" for i in range(420,570)} if box else expected
    require(plan["question"]==dict(at_ms=limit,query_id=segment+"-q03",segment=segment,text="箱を最後に見た場所")
            and plan["missing_seed_frames"]==(0 if box else 88) and len(plan["anchors"])==(3 if box else 1)
            and plan["frames"]==(570 if box else 613) and plan["window"]==len(local),"source or deadline")
    scope = {"I5-Q":local,"I5-G":local}
    if box:
        scope.update({m:expected for m in ("D","I6-Q","I6-G","I6-D-Q","I6-D-G")})
    require(set(plan["methods"])==set(scope)-{"D"} and
            plan["requests"]=={m:len(s) for m,s in scope.items()},"different grid")
    per_frame = {}
    seen = defaultdict(dict)
    for r in data:
        m,qid,f = r["task"].split("/")
        require(m in scope and f in scope[m] and qid==plan["question"]["query_id"] and f not in seen[m],
                "duplicate or foreign input")
        state = r["milliseconds"],r["rgb"],r["png"]
        require(all(HEX.fullmatch(r[k]) for k in ("rgb","png","request","wire")) and
                per_frame.setdefault(f,state)==state and 0<=r["milliseconds"]<=limit,"frame mismatch")
        require((1<=r["proposals"]<=8) if m.startswith("I6-D-") else (r["proposals"]==0),
                "unexpected proposal count")
        seen[m][f] = r
    require({k:set(v) for k,v in seen.items()}==scope,"missing inputs")
    times = [per_frame[f][0] for f in sorted(per_frame)]
    require(all(a<b for a,b in zip(times,times[1:])),"out-of-order frames")
    for rank,a in enumerate(plan["anchors"],1):
        stamp = per_frame[a["frame_id"]][0]
        require(a["rank"]==rank and a["t_ms"]==stamp and a["start"]==max(stamp-3000,0)
                and a["stop"]==min(stamp+3000,limit),"wrong anchor")
    require({i for i,(t,r,p) in per_frame.items() if any(a["start"]<=t<=a["stop"]
            for a in plan["anchors"])}==local,"different window")
    if box:
        for model in "QG":
            for f in local:
                a,b = seen["I5-"+model][f],seen["I6-"+model][f]
                require(a["wire"]==b["wire"] and a["request"]!=b["request"],"wrong paired input")
            require(sum(r["proposals"] for r in seen["I6-D-"+model].values())==plan["proposals"]==1486,
                    "candidate coverage")
        require(all(seen["I6-D-Q"][f]["proposals"]==seen["I6-D-G"][f]["proposals"]
                    for f in expected),"detector sharing")
    payloads = Counter(row["wire"] for key,entries in seen.items() if key!="D" for row in entries.values())
    require(Counter(payloads.values())==({1:1980,2:300} if box else {1:362})
            and len(payloads)==plan["vlm_wires"] and digest(data)==plan["ledger"],"different wire grid")
    return len(data),sum(payloads.values()),len(payloads)


def inputs(group):
    folder = DEST/group
    plan = read(folder/"protocol.json")
    with gzip.open(folder/"inputs.tsv.gz","rt",encoding="utf8",newline="") as stream:
        data = [dict(r,milliseconds=int(r["milliseconds"]),proposals=int(r["proposals"]))
                for r in csv.DictReader(stream,delimiter="\t")]
    return plan,data


if __name__=="__main__":
    for stage in ("box","desk"):
        n,calls,distinct = verify(stage,*inputs(stage))
        print(stage,n,"rows,",calls,"model requests,",distinct,"different VLM payloads")
