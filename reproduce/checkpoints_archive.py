"""Freeze explicitly verified 016 stages under distinct names without modifying a run."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import shutil

from checkpoints import COUNTS, GROUP, FROZEN, DEMO, check, original
from extend_evidence import extend
from extra_runs_archive import freeze
from restore import ROOT, catalog, destination, require, sha


def preserve(name):
    source = original(name)
    snapshots = []
    for src in sorted(source.rglob("*")):
        if src.is_dir() or src.name=="writer.lock":
            continue
        rel = src.relative_to(source)
        copy = FROZEN/name/rel
        require(src.is_file() and src==src.resolve() and not src.is_symlink() and
                copy==destination(ROOT,copy.relative_to(ROOT).as_posix()), "unsupported " + str(rel))
        if src.name=="server.log":
            require((src.parent/"stop.json").is_file(), "server still running")
        size,token = src.stat().st_size,sha(src)
        if not copy.exists():
            copy.parent.mkdir(exist_ok=True,parents=True)
            with src.open("rb") as f, copy.open("xb") as g:
                shutil.copyfileobj(f,g)
        require(copy.stat().st_size==size and sha(copy)==token, "changed snapshot " + str(copy))
        snapshots.append((copy,token,size))
    require({p for p in (FROZEN/name).rglob("*") if p.is_file()}=={p for p,h,n in snapshots},
            "stale file " + name)
    return snapshots


def demo():
    data = []
    for p in sorted((ROOT/DEMO).rglob("*")):
        if not p.is_file():
            continue
        require(p==destination(ROOT,p.relative_to(ROOT).as_posix()), "unexpected synthetic attachment")
        data.append((p,sha(p),p.stat().st_size))
    require(len(data)==293,"expected 288 frames, five source files")
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tag", required=True)
    cli.add_argument("--output", type=Path, required=True)
    a = cli.parse_args()
    require(a.tag=="evidence-checkpoints-20261227" and not a.output.exists(),"use the original tag and new output")
    before = catalog()
    require(a.tag not in {v["release"] for v in before["files"].values()},"published tag")
    packages = defaultdict(list)
    for name in COUNTS:
        for item in preserve(name):
            packages["016-checkpoint-logs" if item[0].suffix==".log" else GROUP[name]].append(item)
    require(len(packages["016-checkpoint-logs"])==6, "missing service logs")
    packages["016-demo-inputs"] = demo()
    check(list(COUNTS),pixels=True)
    additions = [freeze(key,items,"logs" if key=="016-checkpoint-logs" else "checkpoints")
                 for key,items in sorted(packages.items())]
    with a.output.open("x",encoding="utf8",newline="\n") as f:
        json.dump(extend(before,a.tag,additions),f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
