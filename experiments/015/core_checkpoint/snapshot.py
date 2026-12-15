"""Seal an append-only journal prefix after assembly, before extending with extra conditions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
import evaluate_core as core
import core_tables as tables
from sg_log import sha,read,packed,digest
from dev_reports import publish
from core_tables import check

LOGS = ("tasks.jsonl","attempts.jsonl","artifacts.jsonl","gpu.jsonl","checks.jsonl")


def prefix(path,marker,rows=False):
    if not path.exists():
        check(not marker["size"] and marker["sha256"] is None,"missing "+path.name)
        return
    left = marker["size"]
    h = hashlib.sha256()
    with path.open("rb") as f:
        while left:
            b = f.readline(left) if rows else f.read(min(1024*1024,left))
            check(bool(b) and (not rows or b.endswith(b"\n")),"incomplete "+path.name)
            h.update(b)
            left -= len(b)
            if rows:
                yield json.loads(b)
    check(h.hexdigest()==marker["sha256"],"changed "+path.name)


def snapshot(name,save,dest=HERE/"reports"):
    count = {"dev8-v1":8,"dev40-v1":40}[name]
    run = EXP/"runs"/name
    path = dest/(name+"-prefix.json")
    if path.exists():
        metadata = read(path)
    else:
        check(save,"no checkpoint")
        metadata = dict(run=name,manifest=sha(run/"manifest.json"),logs={
            k:dict(size=(run/k).stat().st_size,sha256=sha(run/k)) if (run/k).exists()
            else dict(size=0,sha256=None) for k in LOGS})
    check(metadata["run"]==name and metadata["manifest"]==sha(run/"manifest.json")
          and sorted(metadata["logs"])==sorted(LOGS),"manifest")
    def bounded(p):
        check(p.parent==run and p.name in LOGS,"unknown journal")
        yield from prefix(p,metadata["logs"][p.name],True)
    with patch.object(core,"prefix",bounded):
        result = core.evaluate(run)
    check(result["run_id"]==name and result["complete"] and result["planned_images"]==count
          and result["planned_graphs"]==count*36,"unfinished graphs")
    matrix = tables.matrix(result)
    for k in LOGS:
        list(prefix(run/k,metadata["logs"][k]))
    if save:
        dest.mkdir(parents=True,exist_ok=True)
    publish(path,packed(metadata)+b"\n",save)
    publish(dest/(name+".json"),packed(result)+b"\n",save)
    publish(dest/(name+"-tables.json"),packed(matrix)+b"\n",save)
    md = tables.markdown(matrix,result).replace(b"(../EVALUATION.md)",b"(../../EVALUATION.md)")
    publish(dest/(name+"-tables.md"),md,save)
    print(core.brief(result))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("name",choices=["dev8-v1","dev40-v1"])
    stage = cli.add_mutually_exclusive_group()
    stage.add_argument("--save",action="store_true")
    stage.add_argument("--verify-extended",action="store_true")
    args = cli.parse_args()
    snapshot(args.name,args.save)
    if args.verify_extended:
        original = read(HERE/"reports"/(args.name+"-tables.json"))
        after = read(EXP/"measurements"/(args.name+"-tables.json"))
        for matrix,folder in ((original,HERE/"reports"),(after,EXP/"measurements")):
            check(matrix.pop("report")==digest(read(folder/(args.name+".json"))),"broken report link")
        check(original==after,"core matrix changed after extras")
