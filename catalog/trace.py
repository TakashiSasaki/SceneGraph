"""Trace an 015 condition, or the shared and extra calls behind two conditions."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from condition_proof import SRC, check, digest, table
from lineage import MODELS, closure, compare, count, load, selected
from read_record import member

HERE = SRC.parent


def locate(rows, key, image):
    matches = [x for x in rows if x["key"] == key and (not image or x["image_id"] == image)]
    check(matches, "No registered images for " + key + (" / " + image if image else ""))
    return matches


def manifest_roots():
    rows = table((SRC/"archive_registrations.tsv").read_bytes())
    ids = [x["root"] for x in rows if x["root"].startswith("experiments/015/")]
    roots = {p.split("/")[-1]:p for p in ids}
    check(len(roots) == len(ids), "ambiguous run")
    return roots


def prefix(s, roots):
    if s.kind in ("upstream", "reuse"):
        return ""
    a = s.attempt
    return f"{roots[s.run]}/raw/{a[:2]}/{a}/"


def read_file(s, roots, kind, folder):
    base = prefix(s, roots)
    check(base, "No file for this step. For reuse, read the alias step.")
    if kind == "raw":
        file, name = "raw.npz" if s.kind == "D" else "response.bin", s.raw_zip
    elif kind == "crop":
        file, name = "crop.jpg", s.crop_zip
    else:
        file, name = kind + ".json", s.record_zip
    check(name, "No " + kind + " for this step")
    data = member(folder, name, base+file)
    if file.endswith(".json"):
        return json.loads(data)
    meta = dict(package=name, file=base+file, sha256=digest(data), bytes=len(data))
    if file == "raw.npz":
        with ZipFile(io.BytesIO(data)) as z:
            meta["arrays"] = {p.filename:p.file_size for p in z.infolist()}
    elif file == "response.bin":
        try:
            meta["response"] = json.loads(data)
        except (ValueError, UnicodeDecodeError):
            meta["response_utf8"] = data.decode("utf8", errors="replace")
    return meta


def show(ids, steps, roots, model):
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow(("step","kind","stage","outcome","run","event","task_id","attempt","seconds","generated",
                  "parents","alias","record_zip","raw_zip","crop_zip","folder"))
    for i in sorted(ids):
        s = steps[i]
        if model and s.kind != model:
            continue
        out.writerow((i,s.kind,s.stage,s.outcome,s.run,s.event,s.task_id,s.attempt,f"{s.us/1e6:.6f}",
                      s.generated," ".join(map(str,s.parents)),s.alias or "",s.record_zip,s.raw_zip,
                      s.crop_zip,prefix(s, roots)))


def trace(args):
    with gzip.open(HERE/"condition-images.tsv.gz", "rt", encoding="utf8", newline="") as f:
        rows = [x for x in csv.DictReader(f, delimiter="\t") if x["key"] in (args.key, args.vs)]
    chosen = locate(rows, args.key, args.image)
    if args.vs:
        right = locate(rows, args.vs, args.image)
    steps, index = load()
    roots = manifest_roots()
    ids = closure((k for r in chosen for k in selected(r, steps, index)), steps)
    if args.vs:
        result = compare(chosen, right, steps)
        check(result["images"], "No common selected images")
        return dict(keys=[args.key, args.vs], image_id=args.image, **result)
    if args.step is not None:
        check(args.step in ids, "Step is outside this selection")
        s = steps[args.step]
        if args.read:
            return read_file(s, roots, args.read, args.archives)
        return dict(**s._asdict(), folder=prefix(s,roots))
    if args.steps:
        show(ids, steps, roots, args.model)
        return
    counts, calls, names, crops = count(ids, steps)
    names.update(k for r in chosen for k in r["packages"].split())
    return dict(key=args.key, image_id=args.image, registered=len(chosen),
                selected=sum(bool(r["roots"]) for r in chosen),
                status=Counter(x["status"] for x in chosen),
                steps=len(ids), **counts,
                first_call=min(calls, default=None), packages=sorted(names), crop_packages=sorted(crops))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    parser.add_argument("image", nargs="?")
    special = parser.add_mutually_exclusive_group()
    special.add_argument("--vs", help="other condition key, using common selected images only")
    special.add_argument("--steps", action="store_true", help="TSV of distinct steps")
    special.add_argument("--step", type=int, help="inspect one step in this selection")
    parser.add_argument("--model", choices=MODELS, help="limit --steps to one model")
    parser.add_argument("--read", choices=("input","output","raw","crop"),
                        help="read one file for --step, showing metadata for binary image or DINO data")
    parser.add_argument("--archives", type=Path, default=HERE.parent/".local/downloads")
    args = parser.parse_args()
    if args.model and not args.steps:
        parser.error("--model requires --steps")
    if args.read and args.step is None:
        parser.error("--read requires --step")
    data = trace(args)
    if data is not None:
        print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError) as exc:
        sys.exit(str(exc))
