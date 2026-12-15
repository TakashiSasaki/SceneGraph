"""Prospective 015 factorial ledger, link audit or first-attempt development scoring."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import re

from design import HERE, EXP, REGISTRY, registry, contrasts, cells, prospective, describe, require
from reuse import PHASES, inspect_run, probe
from score import evaluate, interactions
from sg_log import digest, packed, sha


def tsv(rows):
    out = io.StringIO()
    rows = list(rows)
    w = csv.DictWriter(out,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def jsonl(rows):
    return b"".join(packed(v)+b"\n" for v in rows)


def build(args):
    arms = registry()
    rows = contrasts(arms)
    stats, blind, files = {}, {}, {}
    summary = dict(schema=1, command=args.mode, formal_selection=False,
                   ledger_sha256=sha(REGISTRY), source_sha256=sha(EXP/"dataset/dev40.jsonl"),
                   design=describe(arms,rows))
    if args.mode == "plan":
        files["contrasts.tsv"] = tsv(rows)
        files["compositions.tsv"] = tsv(prospective(rows,arms))
    elif args.mode == "probe":
        summary["evidence"], graphs, views, jobs, pairs = probe(inspect_run(args.run))
        files["pair_options.jsonl"] = jsonl(pairs)
        files.update({"core.tsv":tsv(graphs), "verification.jsonl":jsonl(views), "text.jsonl":jsonl(jobs)})
    else:
        summary["dev40"],stats,units,diffs,blind = evaluate(arms,rows,args.review,args.reviewer,args.blind)
        files.update({"image_rows.jsonl":jsonl(x for col in units.values() for x in col),
                      "outcomes.tsv":tsv(dict(condition=k,**v) for k,v in stats.items()),
                      "deltas.tsv":tsv(diffs)})
    matrix = list(cells(rows,arms,stats))
    files["cells.tsv"] = tsv(matrix)
    if args.mode == "score":
        summary["interactions"] = interactions(matrix,units)
    summary["states"] = Counter(x["state"] for x in matrix)
    deps = [HERE/name for name in ("factorial.py","design.py","score.py","reuse.py")]
    deps += [EXP/name for name in ("conditions.tsv","evaluate_core.py","evaluate_extras.py","graphs.py","combinations.py",
                                    "review_human.py","isolation/replay.py","coverage_plan/audit.py")]
    summary["code_sha256"] = {path.relative_to(EXP).as_posix():sha(path) for path in deps}
    summary["files_sha256"] = {k:digest(v) for k,v in files.items()}
    files["summary.json"] = (json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    return files,blind


def publish(root,name,files,check):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",name), "invalid report id")
    folder = root/name
    require(folder.resolve() == folder and folder.parent == root, "redirected report")
    if check:
        require(set(files)=={p.name for p in folder.iterdir()}, "report inventory differs")
        for filename,body in files.items():
            target = folder/filename
            require(target.resolve()==target and target.read_bytes()==body, "report differs "+filename)
    else:
        folder.mkdir(parents=True,exist_ok=False)
        for filename,body in files.items():
            with (folder/filename).open("xb") as f:
                f.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["plan","probe","score"])
    parser.add_argument("--run", choices=PHASES)
    parser.add_argument("--review",action="append",type=Path,default=[])
    parser.add_argument("--reviewer",default="")
    parser.add_argument("--blind",action="store_true")
    out = parser.add_mutually_exclusive_group()
    out.add_argument("--save")
    out.add_argument("--check")
    args = parser.parse_args()
    require(bool(args.run)==(args.mode=="probe"), "only probe requires --run")
    require(args.mode=="score" or not (args.review or args.reviewer or args.blind), "only score uses review")
    require(not args.blind or args.save or args.check, "use --save or --check for private packet")
    files,blind = build(args)
    name = args.save or args.check
    if name:
        private = args.mode=="score"
        root = HERE/(".local" if private else "reports")
        if blind:
            publish(root/"blind",name,blind,bool(args.check))
        publish(root/"audit" if private else root,name,files,bool(args.check))
    print(files["summary.json"].decode())


if __name__=="__main__":
    main()
