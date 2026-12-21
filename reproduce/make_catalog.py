"""Make a release inventory from sealed archives, retaining their exact GitHub tag and hashes."""
import argparse
import json
from pathlib import Path
import re

from build_evidence import C02, OUT, STILL, choose, grid, require, sha

HERE = Path(__file__).resolve().parent


def group_names():
    groups = {}
    for run in STILL:
        tag = run.removesuffix("-v1")
        images = ["test-images"] if tag.startswith("test") else []
        groups[tag] = images+[run+"-"+s for s in ("records","raw","crops")]
    groups["015-scores"] = ["test-images"]+[run+"-records" for run in STILL[:4]]
    groups["015-core"] = list(dict.fromkeys(k for r in ("smoke","dev8","dev40","test") for k in groups[r]))
    groups["015-all"] = list(dict.fromkeys(groups["015-core"]+groups["test-extra"]+[
        "budget-dev8-v1","budget-test-v1","015-controls","015-crop-order"]))
    configs = ["grid-config","render","render-r22"]
    runs = [r for r in grid() if (C02/"reports"/r/"receipt.json").is_file()]
    groups["grid-sample"] = configs+["scope-grid-Q-t0-d0-b20-v1","scope-grid-Q-t0-d0-b30-v1"]
    groups["grid-all"] = configs+runs
    for model in ("Q","G"):
        groups["grid-"+model] = configs+[r for r in runs if "-"+model+"-" in r]
    groups["photos"] = ["016-images","016-replication-images"]
    groups["storage-panel"] = ["016-images","render","render-a","render-b","render-r22"]
    groups["storage-base"] = groups["storage-panel"]+[
        "grid-config","render-pilot-v1","016-inventory","016-observations","016-bin-video","016-replications"]
    groups["storage"] = groups["storage-base"]+["016-still-storage"]
    groups["history"] = ["016-history","016-inventory","016-bin-video"]
    groups["logs"] = ["server-logs","replication-logs","dispatch-349"]
    return groups


def generate(tag):
    require(re.fullmatch(r"[A-Za-z0-9_.-]+",tag) and tag not in {".",".."}, "unsafe tag")
    files = {}
    for name,_ in choose():
        require(name not in files, "duplicate package "+name)
        receipt = OUT/(name+".json")
        archive = OUT/(name+".zip")
        require(receipt.exists() and archive.exists() and not (OUT/(name+".review")).exists(),
                "missing or unreviewed package "+name)
        item = json.loads(receipt.read_bytes())
        require(item["bytes"]==archive.stat().st_size<2**31 and item["sha256"]==sha(archive),
                "wrong asset: "+name)
        files[name] = dict(release=tag,**item)
    groups = group_names()
    require(not set(groups).intersection(files) and all(len(g)==len(set(g)) and set(g)<=set(files)
            for g in groups.values()), "invalid group")
    groups["all"] = sorted(files)
    return dict(files=dict(sorted(files.items())),groups=groups)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tag")
    cli.add_argument("--output",type=Path,default=HERE/"assets.json")
    args = cli.parse_args()
    data = generate(args.tag)
    payload = (json.dumps(data,indent=2)+"\n").encode()
    if not args.output.exists():
        with args.output.open("xb") as out:
            out.write(payload)
    require(args.output.read_bytes()==payload,"different catalog exists")
    print(len(data["files"]),"ZIPs",sum(x["files"] for x in data["files"].values()),"file paths",
          sum(x["bytes"] for x in data["files"].values()),"bytes")


if __name__=="__main__":
    main()
