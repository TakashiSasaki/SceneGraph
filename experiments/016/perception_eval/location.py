"""Join predictions to the selected evaluation labels after detector-only archive validation."""
import argparse
from pathlib import Path
import gzip
import json

import scoring
import assess
from detect import HERE,sha,digest,packed,read,replay


def score(save=False):
    directory=HERE/"predictions"
    report=read(directory/"receipt.json")
    cfg=read(HERE/"registration/config.json")
    if report["job"]!=digest(cfg):
        raise ValueError("different study")
    for name,checksum in report["hashes"].items():
        if sha(directory/name)!=checksum:
            raise ValueError("changed prediction artifact")
    with gzip.open(directory/"candidates.jsonl.gz") as fh:
        preds=list(map(json.loads,fh))
    if digest([dict(id=x["id"],condition=x["condition"]) for x in preds])!=cfg["units"]:
        raise ValueError("sampling changed")
    refs=assess.refs()
    outputs=scoring.tables(preds,refs)
    code={p.name:sha(p) for p in (Path(__file__),Path(assess.__file__),Path(scoring.__file__))}
    audit=dict(study=report["job"],sources=report["hashes"],reference=sha(assess.TRUTH),code=code,
               hashes={k:digest(v) for k,v in outputs.items()})
    outputs["receipt.json"]=packed(audit)+b"\n"
    replay.store(outputs,HERE/"assessment/detector",save)
    print(len(preds),digest(outputs["receipt.json"]))
    print(outputs["summary.tsv"].decode())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    score(p.parse_args().save)
