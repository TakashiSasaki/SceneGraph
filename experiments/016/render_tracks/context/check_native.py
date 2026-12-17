"""Replay sealed OCR in a child process with synchronized native stderr and status checks."""
import argparse
from collections import Counter
import contextlib
import gzip
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from PIL import Image
import read_marks as rm
from read_marks import HERE, OUT, packed, digest, require, sha, stable

API = rm.ocr.t.PyTessBaseAPI
MARK = "@@sg016-ocr "
STATUSES = []


class Observed:
    def __init__(self, instance):
        self.wrapped = instance

    def __getattr__(self, name):
        return getattr(self.wrapped,name)

    def Recognize(self):
        answer = self.wrapped.Recognize()
        STATUSES.append(answer)
        return answer


@contextlib.contextmanager
def instrument(**kw):
    with API(**kw) as api:
        yield Observed(api)


def child():
    _, _, tasks, _, results = rm.checked()
    frame, image = None, None
    with patch.object(rm.ocr.t, "PyTessBaseAPI", instrument):
        for job in tasks:
            if frame != job["frame"]:
                frame = job["frame"]
                with Image.open(rm.image_file(frame)) as im:
                    image = im.convert("RGB")
            STATUSES.clear()
            i = job["id"]
            print(MARK+i, file=sys.stderr, flush=True)
            replay = rm.recognize(image, job)
            require(len(STATUSES) == 1, "missing API status")
            print(packed(dict(id=i, status=bool(STATUSES[0]), output=digest(replay),
                              same=packed(results[i]) == packed(replay))).decode(), flush=True)


def diagnostics(stderr, ids):
    target, messages, seen = None, {}, []
    for row in stderr.splitlines():
        if row.startswith(MARK):
            target = row[len(MARK):]
            seen.append(target)
        elif row.strip():
            require(target is not None, "native diagnostic before invocation")
            messages.setdefault(target,[]).append(row)
    require(ids == seen, "incomplete stderr stream")
    return messages


def replay(save=False):
    _, _, tasks, _, results = rm.checked()
    child_run = subprocess.run([sys.executable,"-B","-X","utf8","-u",str(Path(__file__).resolve()),"--child"],
                               capture_output=True, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if child_run.returncode:
        raise RuntimeError(child_run.stderr[-1600:].decode("utf-8",errors="replace"))
    records = [json.loads(row) for row in child_run.stdout.splitlines()]
    ids = [x["id"] for x in tasks]
    require([x["id"] for x in records] == ids, "incomplete replay")
    messages = diagnostics(child_run.stderr.decode("utf8","replace"), ids)
    affected = []
    for job, row in zip(tasks, records, strict=True):
        i = row["id"]
        row["stderr"] = messages.get(i,[])
        require(row["same"] == (digest(results[i]) == row["output"]), "mismatch")
        if row["stderr"] or not row["status"] or not row["same"]:
            affected.append(dict(**job, replay=row, words=len(results[i]["words"])))
    files = {"replay.jsonl.gz":gzip.compress(b"".join(packed(x)+b"\n" for x in records),mtime=0)}
    proof = dict(script=sha(Path(__file__)), source=sha(OUT/"receipt.json"), requests=len(tasks),
                 same=sum(x["same"] for x in records), success=sum(x["status"] for x in records),
                 diagnostics=len(messages), lines=Counter(s for v in messages.values() for s in v),
                 affected=affected, files={k:digest(v) for k,v in files.items()})
    files["native.json"] = packed(proof)+b"\n"
    for k, v in files.items():
        stable(OUT/k, v, save)
    print(len(records), proof["same"], proof["success"], len(messages), dict(proof["lines"]), digest(proof))
    require(proof["same"] == proof["success"] == len(tasks), "changed output or OCR failure")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    child() if args.child else replay(args.save)
