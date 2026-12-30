"""List or download selected 017 evidence. Hash and size come from the Kaggle result."""
import argparse
import sys
from pathlib import Path

from verify import HERE, read, check, verify

REPO="TakashiSasaki/SceneGraph"
TAG="evidence-kaggle-017-20261230"
ROOT=HERE.parents[1]
FILES=("dev8","index","rank","evidence")


def inventory():
    out={}
    for d in sorted((HERE/"records").glob("sg017-*")):
        stage=read(d/"submission.json")["stage"]
        if stage not in ("gpu","rank") or not (d/"result.json").is_file():
            continue
        check(verify(d)=="verified","incomplete run "+d.name)
        report=read(d/"result.json")["outputs"]
        items={"dev8.zip":report["archive"]} if stage=="gpu" else report["files"]
        for name,meta in items.items():
            check(name in {k+".zip" for k in FILES} and name not in out,"ambiguous evidence file")
            out[name]=dict(run=d.name,size=meta["size"],sha256=meta["sha256"],
                        url=f"https://github.com/{REPO}/releases/download/{TAG}/{name}")
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("parts",nargs="*",help="dev8, index, rank, evidence or all. Omit to list without downloading.")
    p.add_argument("--folder",type=Path,default=ROOT/".local/evidence/017")
    p.add_argument("--offline",action="store_true",help="check previously downloaded files only")
    args=p.parse_args()
    available=inventory()
    if not args.parts:
        for name,entry in available.items():
            print(name,entry["size"],entry["sha256"],entry["run"])
        return
    labels=FILES if args.parts==["all"] else args.parts
    names=[k+".zip" for k in labels]
    check(len(set(names))==len(names) and all(k in available for k in names),"invalid or unavailable evidence")
    sys.path.insert(0,str(ROOT/"reproduce"))
    from restore import fetch
    for name in names:
        meta=available[name]
        fetch(meta["url"],args.folder/name,meta["size"],meta["sha256"],offline=args.offline)
        print("verified",name,meta["size"],meta["sha256"])


if __name__=="__main__":
    main()
