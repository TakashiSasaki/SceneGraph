"""Cross-check exported tables and inspect sampled continuity without re-running inference."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
KEYS = ("group","condition","method","label","cadence")
COUNTS = {"adjacent":(12,60,60),"stride2":(18,90,30),"target15":(4,22,16),"chronological":(21,105,15)}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def csv_rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def lines(path):
    with gzip.open(path,"rt",encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def key(row):
    return tuple(row[k] for k in KEYS)


def check(name):
    require(re.fullmatch("[a-zA-Z0-9_-]{1,64}",name),"bad name")
    stage = HERE/"reports"/name
    for folder in (stage/"prediction",stage/"evaluation"):
        proof = json.loads((folder/"manifest.json").read_bytes())
        for fname,fp in proof["files"].items():
            require(Path(fname).name==fname and sha256((folder/fname).read_bytes()).hexdigest()==fp,"file drift")
    require(proof["prediction_manifest"]==sha256((stage/"prediction/manifest.json").read_bytes()).hexdigest(),
            "mixed prediction versions")
    root = stage/"evaluation"
    rows = csv_rows(root/"totals.csv")
    totals = {key(r):r for r in rows}
    require(len(totals)==len(rows),"duplicate total")
    counts,seen = defaultdict(Counter),set()
    for row in lines(root/"transitions.jsonl.gz"):
        k = key(row)
        unit = (k,row["start"],row["end"],row["object_id"])
        require(unit not in seen,"duplicate transition")
        seen.add(unit)
        before,after = row["before"],row["after"]
        both = bool(before and after)
        held = both and row["forward"]==after and row["backward"]==before
        require(both==row["both"] and held==row["linked"],"identity continuity")
        counts[k].update(opportunities=1,both=int(both),same_identity=int(held),
                         robust_both=int(row["mask_clear"]),robust_same=int(held and row["mask_clear"]))
    for row in lines(root/"chains.jsonl.gz"):
        k = key(row)
        ids = row["track_ids"]
        require(len(ids)==row["length"] and row["observations"]==sum(bool(t) for t in ids),"chain extent")
        unbroken = bool(all(ids) and len(set(ids))==1)
        counts[k].update(sequences=1,fully_seen=int(all(ids)),unbroken=int(unbroken),
                         transitions_by_tracks=sum(bool(a and a==b) for a,b in zip(ids,ids[1:])))
    for row in lines(root/"intervals.jsonl.gz"):
        require(row["selected"]==row["same_identity"]+row["unresolved"]+row["wrong_identity"],
                "selected link partition")
        counts[key(row)].update(frame_pairs=1,selected=row["selected"],unresolved=row["unresolved"],
                                wrong_identity=row["wrong_identity"])
    require(counts.keys()==totals.keys(),"scope changed")
    exposure = defaultdict(set)
    for k,row in totals.items():
        count = counts[k]
        require(count.pop("transitions_by_tracks")==count["same_identity"],"ID chain/readout disagreement")
        require((count["frame_pairs"],count["opportunities"],count["sequences"])==COUNTS[row["cadence"]],
                "temporal coverage")
        require(all(int(row[field])==n for field,n in count.items()),"reduced table mismatch")
        exposure[row["group"],row["condition"],row["cadence"]].add(
            (row["both"],row["fully_seen"],row["robust_both"]))
    require(all(len(v)==1 for v in exposure.values()),"tracker changed detection counts")
    for r in csv_rows(root/"label_deltas.csv"):
        k = r["group"],r["condition"],r["method"]
        for label in ("same","any"):
            base = totals[(*k,label,r["cadence"])]
            require(int(base["same_identity"])==int(r["both_linked"])+int(r[label+"_only"]),"paired drift")
    print(len(totals),"conditions,",len(seen),"object transitions verified")
    return root


def show(root,oid,group,condition,method,label,cadence):
    selected = group,condition,method,label,cadence
    found = 0
    for row in lines(root/"transitions.jsonl.gz"):
        if key(row)!=selected or row["object_id"]!=oid:
            continue
        found += 1
        if row["linked"]:
            reason = "継続"
        elif not row["both"]:
            reason = "片側または両側の対応枠なし"
        elif row["forward_object"]:
            reason = "別物体へ接続 "+row["forward_object"]
        elif row["forward"]:
            reason = "未対応の候補へ接続"
        else:
            reason = "接続なし"
        print(row["start"],row["before"] or "-",row["before_label"] or "-", "→",
              row["end"],row["after"] or "-",row["after_label"] or "-",reason)
    require(found,"no matching sequence")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("name")
    cli.add_argument("--object")
    cli.add_argument("--group",default="common")
    cli.add_argument("--condition",default="R2-D")
    cli.add_argument("--method",default="position")
    cli.add_argument("--label",default="any")
    cli.add_argument("--cadence",default="chronological")
    args = cli.parse_args()
    result = check(args.name)
    if args.object:
        show(result,args.object,args.group,args.condition,args.method,args.label,args.cadence)
