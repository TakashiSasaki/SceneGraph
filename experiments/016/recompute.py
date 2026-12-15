"""Recompute every observation, ranking and positive-box score from an immutable export."""
import argparse
from pathlib import Path
import tempfile

from bridge import build, ask
from measure import boxes
from frames import digest,load,save
from model_inputs import HERE
from process_predictions import check_archive


def recompute(report_path):
    report=load(report_path)
    root=HERE/report["archive"]
    spec=report["specification"]
    check_archive(root)
    predictions=root/"predictions.jsonl"
    if digest(predictions)!=spec["snapshot_sha256"]:
        raise ValueError("Snapshot hash mismatch")
    with tempfile.TemporaryDirectory(dir=HERE/".local") as scratch:
        temp=Path(scratch)
        build(predictions,temp/"idx",spec["track"],spec["selection"])
        ask(temp/"idx",temp/"search")
        boxes(temp/"idx",temp/"search",temp/"metrics")
        detail={}
        for stage in ("idx","search","metrics"):
            files=lambda folder:{p.relative_to(folder) for p in (folder/stage).rglob("*") if p.is_file()}
            original,new=files(root),files(temp)
            if original!=new:
                raise ValueError(f"File sets differ {stage}")
            for path in original:
                old,new=load(root/path) if path.suffix==".json" else None,None
                if path.name in ("indexes.json","retrieval.json","measurement.json"):
                    new=load(temp/path)
                    # Different analysis code or metadata hashes are expected for later readers.
                    for key in ("code_sha256","indexes_sha256","retrieval_sha256"):
                        old.pop(key,None)
                        new.pop(key,None)
                    if old!=new:
                        raise ValueError(f"Summary mismatch {path}")
                elif digest(root/path)!=digest(temp/path):
                    raise ValueError(f"Different output {path}")
            detail[stage]=len(original)
    return dict(run=report["run"],snapshot_sha256=spec["snapshot_sha256"],
                reproduced_files=detail,verified=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("reports",nargs="+",type=Path)
    cli.add_argument("--out",type=Path)
    args=cli.parse_args()
    values=[recompute(t) for t in args.reports]
    if args.out:
        if args.out.exists() and load(args.out)!=values:
            raise ValueError("Verification changed")
        if not args.out.exists():
            save(args.out,values)
    print(values)
