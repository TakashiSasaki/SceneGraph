"""CPU OCR over the whole image. Input photos and queries only. No reference imports."""
import argparse
import gzip
import hashlib
import json
import os
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_THREAD_LIMIT"] = "1"
from PIL import Image

from common import HERE, encode, load, need, normalize, questions, rows, save, sha

BRANCHES = {"native": ("native",), "large": ("large",),
            "multi": ("large", "left", "right"), "all": ("native", "large", "left", "right")}


def overlap(a, b):
    x = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    y = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    areas = sum((z[2] - z[0]) * (z[3] - z[1]) for z in (a,b))
    return x*y/(areas-x*y)


def rank(words, term, modes):
    result = []
    for w in sorted((w for w in words if w["pass"] in modes and normalize(w["raw"]) == term),
                    key=lambda w:(-w["conf"], w["image"], modes.index(w["pass"]), w["index"])):
        if not any(w["image"] == t["image"] and overlap(w["bbox"], t["bbox"]) >= .5 for t in result):
            result.append(w)
    return result


def recognize(images):
    sys.path.insert(0, str(HERE.parent))
    import ocr
    weights = load(ocr.MANIFEST)
    for part in weights["files"]:
        if part["name"] in ("eng.traineddata", "jpn.traineddata"):
            need(sha(ocr.DIR / part["name"]) == part["sha256"], "OCR weight drift")
    evidence, runs = [], []
    specs = [(tag.removeprefix("R0-ocr-"), spec) for tag,spec in ocr.configs()
             if spec["languages"] == "jpn+eng"]
    need(tuple(a for a,_ in specs) == BRANCHES["all"], "unexpected OCR passes")
    for record in images:
        p = HERE / record["path"]
        need(sha(p) == record["sha256"], "changed photo")
        with Image.open(p) as source:
            rgb = source.convert("RGB")
        need(hashlib.sha256(rgb.tobytes()).hexdigest() == record["rgb_sha256"], "decoded pixels differ")
        for tag,spec in specs:
            im = rgb
            if spec["angle"]:
                im = im.transpose({90:Image.Transpose.ROTATE_90,270:Image.Transpose.ROTATE_270}[spec["angle"]])
            if spec["scale"] != 1:
                need(max(im.size)*spec["scale"] <= 3600, "oversized photo")
                im = im.resize(tuple(s*spec["scale"] for s in im.size), Image.Resampling.LANCZOS)
            with ocr.t.PyTessBaseAPI(path=str(ocr.DIR), lang=spec["languages"], psm=spec["psm"]) as api:
                api.SetImage(im)
                api.Recognize()
                tsv = api.GetTSVText(0)
            items = ocr.words(tsv, *im.size, spec["angle"])
            for n, w in enumerate(items):
                evidence.append({"pass":tag,"image":record["id"],"index":n,"bbox":w["bbox"],
                                 "raw":w["raw"],"conf":w["conf"]})
            runs.append(dict(image=record["id"], mode=tag, spec=spec, count=len(items),
                             tsv_sha256=hashlib.sha256(tsv.encode()).hexdigest()))
    return dict(runs=runs, words=evidence, engine=ocr.t.tesseract_version().splitlines()[0],
                weights=sha(ocr.MANIFEST), ocr_script=sha(ocr.__file__))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--cached", action="store_true", help="regenerate rankings from locked word predictions")
    opt = ap.parse_args()
    archive = HERE / "ocr.json.gz"
    images = rows(HERE / "inputs.jsonl")
    need(len(images) == len({x["id"] for x in images}) == 8, "missing input")
    if opt.cached:
        data = json.loads(gzip.decompress(archive.read_bytes()))
    else:
        data = recognize(images)
        data["inputs"] = sha(HERE / "inputs.jsonl")
        if opt.save and not archive.exists():
            save(archive, gzip.compress(encode(data), mtime=0), True)
        need(gzip.decompress(archive.read_bytes()) == encode(data), "OCR differs")
    need(data["inputs"] == sha(HERE / "inputs.jsonl") and len(data["runs"]) == 32, "input mismatch")
    q = questions()
    predictions = [dict(id=k, method=method, ranked=rank(data["words"],v,modes))
                   for method,modes in BRANCHES.items() for k,v in q.items()]
    rank_file = HERE / "ranks.jsonl"
    save(rank_file, b"".join(map(encode, predictions)), opt.save)
    names = ["ocr.json.gz","inputs.jsonl","questions.tsv","rank.py","common.py","ranks.jsonl"]
    save(HERE / "frozen.json", encode({n:sha(HERE/n) for n in names}), opt.save)
    print(data["engine"], len(data["words"]), "words,", len(predictions), "rankings,", sha(rank_file))


if __name__ == "__main__":
    main()
