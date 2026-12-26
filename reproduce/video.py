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


def aligned_records():
    """Recompute the published annotation alignment from archived timestamps, without reading MP4s."""
    from fractions import Fraction

    def read(path):
        return json.loads((MEDIA/path).read_bytes())

    def lines(path):
        return [json.loads(x) for x in (MEDIA/path).read_bytes().splitlines()]

    stats = read("reproduction.json")
    clips = stats["clips"]
    files = read("fetch_receipt.json")["videos"]
    hashes = {x["id"]:x["sha256"] for x in files}
    refs = lines(".local/reference.jsonl")
    records = {x["video"]:x for x in refs}
    require(len(hashes)==len(files)==len(refs)==len(records)==25 and records.keys()==clips.keys()==hashes.keys()
            and sha(MEDIA/".local/reference.jsonl")==read("sampling.json")["reference"]
            and sha(MEDIA/"inputs.jsonl")==stats["inputs"],"different action video set")
    frames = lines("inputs.jsonl")
    samples = {(r["clip"],r["frame"]):r for r in frames}
    require(len(samples)==len(frames)==stats["count"]==1204,"different frame samples")
    output, exceptions = {}, {}
    for clip,meta in clips.items():
        require(re.fullmatch(r"video_[0-9]+",clip),"invalid clip id")
        path = ".local/pts/"+clip+".jsonl"
        require(sha(MEDIA/path)==meta["timeline"] and meta["source"]==hashes[clip],"wrong timeline")
        ts = lines(path)
        n = len(ts)
        require(n==meta["frames"] and ts[-1]["t_us"]==meta["last_us"],"record length")
        start = ts[0]["pts"]*Fraction(ts[0]["time_base"])
        for i,row in enumerate(ts):
            us = round((row["pts"]*Fraction(row["time_base"])-start)*1_000_000)
            require(row["frame"]==i and us==row["t_us"] and (not i or ts[i-1]["t_us"]<us),"wrong PTS")
            if i%15==0 or i==n-1:
                require(samples.pop((clip,i),None)==dict(row,clip=clip,detection=i%30==0 or i==n-1),
                        "sample mismatch")

        def errors(items):
            pairs = [(i,t) for r in items for i,t in zip(r["frame_ids"],r["timestamps"],strict=True)]
            require(pairs and all(0<=i<n for i,t in pairs),"annotation outside recording")
            return len(pairs),max(i for i,t in pairs),max(abs(ts[i]["t_us"]-t) for i,t in pairs)

        ann = records[clip]
        public = ann["metadata"]["num_frames"]
        count,last,te = errors(ann["object_tracking"])
        acts,_,ae = errors(x for x in ann["action_localisation"] if x["label_id"] in (38,46,53))
        require(max(te,ae)<15000,"annotation drift")
        if public!=n:
            exceptions[clip]=dict(public=public,decoded=n,mp4_samples=n,last_track_frame=last,max_track_error_us=te)
        output[clip]=dict(mp4=n,public=public,track_marks=count,max_track_error_us=te,
                          action_marks=acts,max_action_error_us=ae)
    summary = {k:(max if k.startswith("max") else sum)(c[k] for c in output.values())
               for k in next(iter(output.values()))}
    require(not samples and exceptions==read("frame_exceptions.json") and
            dict(summary=summary,clips=output,exceptions=exceptions)==read("alignment.json"),
            "alignment report mismatch")
    return output


def train_check():
    from unittest.mock import patch
    prepare()
    sys.path.insert(0,str(BASE/"perception_valid/search"))
    import check_train
    import alignment
    require(Path(alignment.__file__).resolve()==MEDIA/"alignment.py","wrong alignment module")
    with patch.object(alignment,"verify",return_value=aligned_records()):
        check_train.main()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--create",action="store_true",help="Package from the original local data")
    cli.add_argument("--train-check",action="store_true",help="re-score 17 development tables from archived PTS")
    args = cli.parse_args()
    if args.train_check:
        return train_check()
    if args.create:
        create()
    prepare()
    subprocess.run([sys.executable,"-B","-X","utf8",str(BASE/"perception_eval/five_score/compare.py")],
                   cwd=HERE.parent,check=True)


if __name__=="__main__":
    main()
