"""Replay Japanese catalog retrieval using three matched schema conditions for all 24 frames."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import household_search as s
import household_view as view
from household_search import sha,read,digest,require,packed,preserve,stream_rows,INPUT

NAME="household-search-schema-v1"
ARMS=("baseline","root","root_and_fields")
ORIGINAL="household-common-v1"


def records():
    paths={"reports":("audit","results","household-schema-v1"),
           "remaining":("seal","data","household-schema-rest-v1")}
    base={x["id"]:x for x in stream_rows(INPUT)}
    result={}
    seals={}
    for group,(file,field,expected) in paths.items():
        folder=HERE/group
        lock=folder/(file+".json")
        source=folder/"responses.jsonl"
        require(read(lock)[field]==sha(source),"wrong decisions")
        seals[group]=sha(lock)
        for r in stream_rows(source):
            if r["arm"] not in ARMS:
                require(group=="reports" and r["arm"]=="relations","additional arm")
                continue
            unit=r["id"]
            m=r["model"]
            run=ORIGINAL if r["arm"]=="baseline" else expected
            root=(s.HERE/"runs" if run==ORIGINAL else HERE/".local")/run
            f=(root/r["source_ref"]).resolve()
            require(f.is_relative_to(root) and sha(f)==r["output_sha256"] and r["run"]==run
                    and r["sha256"]==base[unit]["sha256"] and m in ("Q","G"),"source drift")
            require(r["outcome"]=="ok" or not r["nodes"],"failed nonempty record")
            name="R1-"+m+("" if run==ORIGINAL else "-"+r["arm"])
            key=name,unit
            require(key not in result,"duplicate")
            result[key]=dict(base[unit],condition=name,run_id=run,source_ref=run+"/"+r["source_ref"],
                outcome=r["outcome"],nodes=r["nodes"],edges=r["edges"])
    require(len(result)==144 and len(base)==24,"not the full comparison")
    groups={n:[result[n,i] for i in base] for n in sorted({a for a,b in result})}
    for m in ("Q","G"):
        name="R1-"+m
        old={r["id"]:r for r in s.read_frames("common",name)}
        for new in groups[name]:
            require(all(old[new["id"]][k]==new[k] for k in ("sha256","outcome","nodes","edges")),
                    "baseline drift")
    return groups,seals


def main(phase):
    groups,seals=records()
    out=s.HERE/".local"/NAME
    lock=out/"inputs.json"
    key=dict(archive=seals,images=sha(INPUT),script=sha(Path(__file__)),rows=digest(groups))
    if phase=="rank":
        preserve(lock,packed(key)+b"\n")
    else:
        require(read(lock)==key,"wrong locked data")
    with patch.object(s,"read_frames",lambda g,c:groups[c]):
        s.execute(NAME,["common"],list(groups),phase=="score")
    if phase=="score":
        note=s.HERE/"measurements"
        before=read(note/"household-search-solo-v1.json")["scores"]
        scores=read(note/(NAME+".json"))["scores"]
        require(all(scores[k]==v for k,v in before.items()),"different baseline score")
        for k,v in scores.items():
            if k.endswith(("/prefer","/product")):
                print(k,*[v[t] for t in ("top1","top3","last","unverified_proposals")])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=["rank","score","view"])
    args=p.parse_args()
    if args.phase=="view":
        with patch.dict(view.BASES, {"schema":NAME}):
            view.build(["schema"])
    else:
        main(args.phase)
