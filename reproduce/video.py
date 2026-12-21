"""Reproduce the 25-video last-observation comparison from timestamped predictions, without a GPU."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from restore import require, sha

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"experiments/016"
MEDIA = BASE/"perception_media"
DATA = HERE/"video-inputs.json.gz"


def files():
    stats = json.loads((MEDIA/"reproduction.json").read_bytes())
    require(len(stats["clips"])==25 and sum(c["frames"] for c in stats["clips"].values())==17540, "video set")
    for name,record in sorted(stats["clips"].items()):
        require(re.fullmatch("video_[0-9]+",name),"unexpected recording")
        yield "pts/"+name+".jsonl",record["timeline"]
    yield "reference.jsonl",json.loads((MEDIA/"sampling.json").read_bytes())["reference"]


def create():
    # Run by the maintainer after obtaining and processing Perception Test.
    result = {}
    for name,expected in files():
        raw = (MEDIA/".local"/name).read_bytes()
        require(sha256(raw).hexdigest()==expected,"changed source "+name)
        result[name] = raw.decode("utf8")
    body = json.dumps(result,separators=(",",":"),ensure_ascii=False).encode()
    if not DATA.exists():
        with DATA.open("xb") as f:
            f.write(gzip.compress(body,mtime=0))
    require(gzip.decompress(DATA.read_bytes())==body,"saved data changed")


def prepare():
    payload = json.loads(gzip.decompress(DATA.read_bytes()))
    require(set(payload)==set(dict(files())), "incomplete data")
    todo = []
    for name,expected in files():
        raw = payload[name].encode("utf8")
        output = MEDIA/".local"/name
        require(output.resolve()==output and not output.is_symlink(), "redirected path")
        require(sha256(raw).hexdigest()==expected,"changed time index or annotations")
        if output.exists():
            require(sha(output)==expected,"different file "+str(output))
        else:
            todo.append((output,raw))
    for output,raw in todo:
        output.parent.mkdir(parents=True,exist_ok=True)
        with output.open("xb") as f:
            f.write(raw)
    print("verified Perception Test annotations and 25 time indexes (17,540 frames)",flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--create",action="store_true",help="Package from the original local data")
    args = cli.parse_args()
    if args.create:
        create()
    prepare()
    subprocess.run([sys.executable,"-B","-X","utf8",str(BASE/"perception_eval/five_score/compare.py")],
                   cwd=HERE.parent,check=True)


if __name__=="__main__":
    main()
