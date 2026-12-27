"""Independent reruns of the 016 TUM direct prompts. This never appends to the parent experiment."""
import argparse
import csv
import io
import re
from types import SimpleNamespace
from unittest.mock import patch

import tum_direct as td
from tum_direct import di, check, audit, ev, tsv, unique, write_or_verify
import replay_recognition as replay

ROOT = audit.ROOT
PARENT = ROOT/".local"/"tum-direct-repeats"


class Isolated:
    parent = audit.BASE.parent

    def __truediv__(self, name):
        check(name=="runs", "unexpected output folder")
        return PARENT


def locations(model,through,label):
    td.conditions(model)
    td.indices(through)
    check(bool(re.fullmatch("[a-z][a-z0-9-]{0,23}",label)),"invalid trial name")
    trial = PARENT/("tum-"+model.lower()+"-"+str(through)+"-"+label)
    report = trial/"analysis"
    for p in (trial,report):
        check(p.resolve()==p and p.is_relative_to(ROOT), "unexpected trial destination")
    return trial,report


def source(through):
    all_items,_,_ = td.inputs()
    return [r for r in all_items if r["clip_id"] in td.indices(through)]


def checked_source(through):
    items = source(through)
    for item in items:
        p = ROOT/item["path"]
        check(p.resolve()==p==ROOT/".local/data/tum016/K2"/(item["id"]+".png")
              and p.is_file() and audit.digest(p.read_bytes())==item["sha256"], "restore "+item["id"])
    print(len(items),"restored input images")
    return items


def run(model,through,label):
    trial,_ = locations(model,through,label)
    check(not trial.exists(), "use a new trial name")
    items = checked_source(through)
    import infer
    import torch
    check(torch.cuda.is_available(), "use a CUDA environment")
    infer.portable()
    args = SimpleNamespace(run=trial.name, selection="tum-direct-"+str(through),
                           dataset="tum", stages=[model])
    # Use the same registration and writer lock as the main experiment. R0 and R1 have no predecessors.
    with patch.object(replay.r,"HERE",Isolated()),patch.object(replay.r,"sources",lambda *a:items):
        replay.r.run(args)


def compare(model, through, calls, expect_same):
    control = td.BASE/model/("through-"+str(through))
    methods = td.conditions(model)
    original = unique(td.rows(control/"calls.tsv.gz"), "task")
    check(len(calls)==len(original)==len({r["attempt"] for r in calls}) and
          set(original)=={(r["task"],) for r in calls}, "incomplete trial")
    pairs = di.pack_frames(calls,methods)
    info = []
    for a in calls:
        ref = original[a["task"],]
        check(ref["source"]==a["source"] and ref["condition"]==a["condition"] and
              ref["payload"]==a["payload"],"different image or model request")
        fields = ("body","status","tokens","chars","standard_at","eight_at","nodes","edges","attempt")
        check(not expect_same or all(str(a[v])==ref[v] for v in fields),"offline replay mismatch")
        check(expect_same or (ref["attempt"]!=a["attempt"] and ref["run"]!=a["run"]),
              "not an independent trial")
        info.append(dict(frame=ref["frame"],condition=a["condition"],original=ref["attempt"],trial=a["attempt"],
                         same_body=int(a["body"]==ref["body"]),before=ref["status"],after=a["status"],
                         nodes_before=ref["nodes"] or "-",nodes_after=a["nodes"] if a["nodes"]!="" else "-",
                         tokens_before=ref["tokens"],tokens_after=a["tokens"]))
    print(len(pairs),"frames",len(info),"calls,",sum(r["same_body"] for r in info),"identical response texts")
    result = di.summary([("closed",calls)],methods)
    result["paired.tsv"] = tsv(info)
    result["calls.tsv.gz"] = tsv(calls)
    return result


def check_scores(model, through):
    control = td.BASE/model/("through-"+str(through))
    calls = []
    for clip in td.indices(through):
        folder = td.where(model,clip)
        tasks,records = ev.block(folder,False)
        calls.extend(di.material(tasks,records,clip,folder,True))
    result = compare(model,through,calls,True)
    for name in ("summary.tsv","prefix.tsv","pairs.tsv"):
        with (control/name).open(encoding="utf8") as fp:
            expected = [x for x in csv.DictReader(fp,delimiter="\t") if x["sample"]=="closed"]
        actual = list(csv.DictReader(io.StringIO(result[name].decode()),delimiter="\t"))
        check(actual==expected,"different scores "+name)


def score(model,through,label):
    trial,dest = locations(model,through,label)
    cfg = audit.read(trial/"manifest.json")
    items = checked_source(through)
    check(cfg["run_id"]==trial.name and cfg["config"]["sources"]==items,"wrong run or sources")
    signals = [x for x in audit.rows(trial/"checks.jsonl") if x["event"]=="end"]
    check([x["stage"] for x in signals]==[model],"incomplete run")
    active = td.conditions(model)
    tasks = [ev.normalize(x) for x in audit.inspect(trial,"base",pixels=True) if x["condition"] in active]
    with patch.object(audit,"run_path",lambda name:trial):
        raw = list(replay.collect(tasks))
    calls = list(di.material(tasks,raw,trial.name,dest,True))
    tables = compare(model,through,calls,False)
    tables.update({"tasks.tsv":audit.tsv(tasks), "responses.jsonl.gz":ev.pack(raw)})
    write_or_verify(dest,tables,True)
    print(dest)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("inputs","run","score","check"))
    p.add_argument("model",choices=("Q","G"))
    p.add_argument("--through",type=int,required=True,choices=range(1,7))
    p.add_argument("--label")
    args = p.parse_args()
    if args.action=="inputs":
        checked_source(args.through)
    elif args.action=="check":
        check_scores(args.model,args.through)
    else:
        check(args.label,"specify a new execution label")
        (run if args.action=="run" else score)(args.model,args.through,args.label)
