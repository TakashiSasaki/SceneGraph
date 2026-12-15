"""Snapshot a recognition run; do not block inference or mix changing exports."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from uuid import uuid4

import bridge
from frames import digest, lines, load, save
from history import fingerprint
from measure import boxes
from model_inputs import HERE


def check_archive(out):
    expected=load(out/"checksums.json")
    for rel,check in expected.items():
        if digest(out/rel)!=check:
            raise ValueError(f"Corrupt archived artifact {rel}")


def process(name,track,emit=None):
    if not re.fullmatch("[A-Za-z0-9_-]+",name):
        raise ValueError("Invalid run ID")
    run=HERE/"runs"/name
    manifest=load(run/"manifest.json")
    dataset=manifest["config"]["dataset"]
    selection="K2" if dataset in ("tum","ego") else "K3"
    original=run/"predictions.jsonl"
    snapshot=original.read_bytes()
    if not snapshot.strip():
        raise ValueError("No completed outputs yet")
    spec=dict(snapshot_sha256=sha256(snapshot).hexdigest(),
              track=track,selection=selection,questions_sha256=digest(HERE/f"queries/{dataset}.jsonl"),
              manifest_sha256=digest(run/"manifest.json"),
              scripts={script:digest(HERE/(script+".py")) for script in
                       ["bridge","measure","history","evaluate","process_predictions"]})
    key=fingerprint(spec)
    out=HERE/".local/measured"/name/key[:16]
    if out.exists():
        check_archive(out)
        report=load(out/"report.json")
    else:
        tmp=out.with_suffix(f".{uuid4().hex}.partial")
        tmp.mkdir(parents=True)
        (tmp/"predictions.jsonl").write_bytes(snapshot)
        # Verify against the journal without opening it for repair or mutation.
        artifacts={a["path"]:a["sha256"] for a in lines(run/"artifacts.jsonl")}
        verified=0
        for row in lines(tmp/"predictions.jsonl"):
            if row["run_id"]!=name:
                raise ValueError("Mixed run IDs")
            ref=row.get("source_ref")
            if ref is None:
                if bridge.usable(row):
                    raise ValueError("Missing response artifact")
            else:
                source=(run/ref).resolve()
                if not source.is_relative_to(run.resolve()) or digest(source)!=artifacts[ref]:
                    raise ValueError("Corrupt raw response")
                source_data=load(source)
                if row["outcome"]!=source_data["outcome"]:
                    raise ValueError("Outcome differs from original")
                raw=source_data["result"] or {}
                if bridge.usable(row) and (raw.get("nodes",[])!=row.get("nodes",[])
                                           or raw.get("edges",[])!=row.get("edges",[])
                                           or row["condition"].startswith("R0") and
                                              raw.get("text","")!=row.get("text","")):
                    raise ValueError("Predictions differ from source")
                verified+=1
        bridge.build(tmp/"predictions.jsonl",tmp/"idx",track,selection)
        bridge.ask(tmp/"idx",tmp/"search")
        measurements=boxes(tmp/"idx",tmp/"search",tmp/"metrics")
        groups=load(tmp/"idx/indexes.json")["groups"]
        summary={}
        for scope,r in measurements.items():
            condition=scope.split("/")[-1]
            g=[x for x in groups if x["condition"]==condition]
            stats=dict(expected=len(manifest["config"]["sources"]),received=r["requested_frames"],
                       valid=r["valid_frames"],events=r["events"],tracks=sum(x["tracks"] for x in g),
                       outcomes=dict(sum((Counter(x["outcomes"]) for x in g),Counter())),
                       search=r["search"])
            if "boxes" in r:
                stats["boxes"]={k:v for k,v in r["boxes"].items() if k!="by_label"}
            if "public_I4_candidate_box_only" in r:
                stats["positive_probes"]=r["public_I4_candidate_box_only"]
            summary[condition]=stats
        report=dict(run=name,source=dataset,selection=manifest["config"]["selection"],
                    scope="Development snapshot. Box coverage and candidate retrieval only. No location accuracy.",
                    specification=spec,archive=out.relative_to(HERE).as_posix(),
                    raw_verified=verified,summary=summary)
        save(tmp/"report.json",report)
        save(tmp/"checksums.json",{p.relative_to(tmp).as_posix():digest(p) for p in tmp.rglob("*") if p.is_file()})
        tmp.rename(out)
        check_archive(out)
    if emit:
        if emit.exists() and load(emit)!=report:
            raise ValueError("Report already exists. Use another filename for this snapshot.")
        if not emit.exists():
            save(emit,report)
    print(report["archive"],report["raw_verified"],"verified responses")
    for k,r in report["summary"].items():
        print(k,r["valid"],"/",r["received"],"events",r["events"],
              "query candidates",r["search"].get("I4",r["search"].get("I0",{})).get("candidate_returned"),
              r.get("boxes",""),r.get("positive_probes",""))
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--track",choices=["independent","iou","features"],default="features")
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    process(args.run,args.track,args.report)
