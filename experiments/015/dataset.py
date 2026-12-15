"""Build the Open Images V6 selection pool and local screening sheets for 015."""
import argparse
import concurrent.futures
import csv
import hashlib
import html
import json
import os
import re
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = HERE.parent / "003"
CACHE = ROOT / ".local/data/openimages015"
PREVIOUS = ROOT / ".local/data/openimages"
OUT = HERE / "dataset"
EVAL = OUT / "evaluation"
GROUPS = ("object_on", "holding", "person_on", "wearing")
CLASSES = json.loads((OLD / "config.json").read_text(encoding="utf8"))["classes"]
PEOPLE = {"Man", "Woman", "Boy", "Girl", "Person"}
HATS = {"Fedora", "Sun hat", "Cowboy hat"}
OBJECTS = {"Dog", "Bicycle", "Horse", "Chair", "Bottle", "Cup", "Coffee cup", "Wine glass", "Mug"}
LABELS = {**{v: "person" for v in PEOPLE}, **{v: "hat" for v in HATS},
          **{v: v.lower() for v in OBJECTS | {"Table"}}, "Coffee cup": "cup", "Mug": "cup"}
RELS = {"holds": "holding", "wears": "wearing", "on": "on", "ride": "riding"}
BASE = "https://storage.googleapis.com/openimages/"
PINS = {
    "test": {
        "vrd.csv": "418a1e22a6da1fd2fdcffb53cb92fdc796cc41d7ca0c3311cfd298f1639c9ef6",
        "images.csv": "de55c6b8cbda32a79f4a20f28572d54e9c49d527a4006725675764074a51a36d",
        "bbox.csv": "fe22e579b9453875601576859d14ef3304058165de139c66b725e599202bd7b1",
    },
    "validation": {
        "vrd.csv": "347d92ab753b4975f274732914e3fcd645942437dee496c2174f93dde570b82f",
        "images.csv": "ed93a0e121fe345effdfc7359b848dbc64a1ff6778c8c73563157cb500b33a17",
        "bbox.csv": "d8bbd59410af14835d7733165a7bb8a3f0213981b22dd5077b0b9f7878991ff2",
    },
}
for pins in PINS.values():
    pins["classes.csv"] = "2fa47fb1b87e71c90b9fbee2dc1184eb8c59601bb811ea4424b200653cedff8e"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def lines(path):
    return [json.loads(v) for v in path.read_text(encoding="utf8").splitlines()]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")


def rows(path):
    with path.open(encoding="utf8", newline="") as stream:
        yield from csv.DictReader(stream)


def rank(split, image_id):
    return sha(f"015|20261215|{split}|{image_id}".encode())


def download(url, path, digest=None):
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        for n in range(3):
            try:
                with urllib.request.urlopen(url, timeout=45) as h:
                    content = h.read()
                    if h.headers.get("Content-Length") and int(h.headers["Content-Length"]) != len(content):
                        raise OSError("short read")
                if digest and sha(content) != digest:
                    raise ValueError(f"unexpected SHA-256 for {url}")
                tmp = path.with_suffix(".part")
                tmp.write_bytes(content)
                tmp.replace(path)
                break
            except OSError:
                if n == 2:
                    raise
                time.sleep(2 ** n)
    if digest and sha(path.read_bytes()) != digest:
        raise ValueError(f"SHA-256 mismatch in {path}")


def raw_files(split):
    locations = {
        "vrd.csv": f"v6/oidv6-{split}-annotations-vrd.csv",
        "images.csv": f"2018_04/{split}/{split}-images-with-rotation.csv",
        "bbox.csv": f"v5/{split}-annotations-bbox.csv",
        "classes.csv": "v5/class-descriptions-boxable.csv",
    }
    directory = CACHE / split
    if split == "validation" and all((PREVIOUS / k).is_file() for k in locations):
        directory = PREVIOUS
    for name, key in locations.items():
        download(BASE + key, directory / name, PINS[split][name])
    return directory, {name: {"url": BASE + key, "sha256": PINS[split][name]} for name, key in locations.items()}


def prior_images():
    ids, paths = set(), {}
    for item in lines(OLD / "images.jsonl"):
        ids.add(item["id"])
        paths[item["sha256"]] = OLD / item["path"]
    for stem in ("core", "extra"):
        one = HERE.parent / "001"
        for item in read(one / f"{stem}_real_manifest.json")["records"]:
            if item["dataset"].startswith("openimages"):
                ids.add(item["id"])
            p = (ROOT if item["path"].startswith(".local") else one) / item["path"]
            paths[item["sha256"]] = p
    for p in PREVIOUS.glob("*.jpg"):
        ids.add(p.stem)
        paths[sha(p.read_bytes())] = p
    for name in ("review", "extra-review"):
        if (PREVIOUS / f"{name}.json").exists():
            data = read(PREVIOUS / f"{name}.json")
            for record in data if isinstance(data, list) else data["candidates"]:
                ids.add(record["id"])
                if "sha256" in record:
                    paths.setdefault(record["sha256"], PREVIOUS / (record["id"] + ".jpg"))
    return ids, paths


def make_target(group, r, names):
    def box(n):
        b = [float(r[k + str(n)]) for k in ("XMin", "YMin", "XMax", "YMax")]
        if not (0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1):
            raise ValueError("bad annotation box")
        return {"label": LABELS[names[r["LabelName" + str(n)]]], "bbox": b}
    return {"id": r["ImageID"], "group": group, "subject": box(1), "object": box(2),
            "predicate": RELS[r["RelationshipLabel"]], "original": r}


def pool(split):
    path, sources = raw_files(split)
    with (path / "classes.csv").open(encoding="utf8", newline="") as stream:
        names = dict(csv.reader(stream))
    groups = {g: defaultdict(list) for g in GROUPS}
    for r in rows(path / "vrd.csv"):
        a, b, p = names.get(r["LabelName1"]), names.get(r["LabelName2"]), r["RelationshipLabel"]
        if a in PEOPLE and p == "holds" and b in OBJECTS:
            group = "holding"
        elif a in PEOPLE and p in {"on", "ride"} and b in {"Horse", "Bicycle", "Chair"}:
            group = "person_on"
        elif a in PEOPLE and p == "wears" and b in HATS:
            group = "wearing"
        elif a in OBJECTS and p == "on" and b == "Table":
            group = "object_on"
        else:
            continue
        groups[group][r["ImageID"]].append(r)
    eligible_ids = set().union(*groups.values())
    meta = {r["ImageID"]: r for r in rows(path / "images.csv") if r["ImageID"] in eligible_ids}
    previous, _ = prior_images()
    ranked, excluded = defaultdict(list), []
    order = ("LabelName1", "RelationshipLabel", "LabelName2", "XMin1", "YMin1", "XMin2", "YMin2")
    for group, candidates in groups.items():
        for i in sorted(candidates, key=lambda x: rank(split, x)):
            record = meta.get(i, {})
            reason = None
            if i in previous:
                reason = "previous candidate or input"
            elif not (record.get("License", "").startswith("https://creativecommons.org/licenses/by/")
                      and record.get("Author", "").strip() and record.get("OriginalLandingURL")
                      and record["Subset"] == split):
                reason = "missing CC BY, author, matching split or source"
            if reason:
                excluded.append({"id": i, "group": group, "reason": reason})
                continue
            first = min(candidates[i], key=lambda r: tuple(r[k] for k in order))
            ranked[group].append({"id": i, "rank": rank(split, i), "metadata": record,
                                  "target": make_target(group, first, names)})
    return ranked, excluded, sources


def inspect_image(path):
    with Image.open(path) as im:
        if im.format != "JPEG":
            raise ValueError("not a JPEG")
        im.load()
        return {"sha256": sha(path.read_bytes()), "bytes": path.stat().st_size, "width": im.width,
                "height": im.height, "format": im.format, "exif_orientation": im.getexif().get(274, 1)}


def fetch(split, image_id):
    if not re.fullmatch("[0-9a-f]{16}", image_id):
        raise ValueError(image_id)
    url = f"https://open-images-dataset.s3.amazonaws.com/{split}/{image_id}.jpg"
    path = CACHE / split / "images" / f"{image_id}.jpg"
    try:
        download(url, path)
        return {"source_url": url, **inspect_image(path)}
    except (OSError, ValueError) as err:
        return {"source_url": url, "error": str(err)}


def panel(path, caption, annotation=None):
    src = html.escape(path.as_posix(), quote=True)
    if not annotation:
        return f'<figure><img src="{src}"><figcaption>{html.escape(caption)}</figcaption></figure>'
    with Image.open(path) as im:
        w, h = im.size
    boxes = ""
    for side, color in [("subject", "#28ff66"), ("object", "#ff3344")]:
        a, b, c, d = annotation[side]["bbox"]
        boxes += (f'<rect x="{a*w}" y="{b*h}" width="{(c-a)*w}" height="{(d-b)*h}" '
                  f'fill="none" stroke="{color}" stroke-width="2" vector-effect="non-scaling-stroke"/>')
    labels = " ".join([annotation["subject"]["label"], annotation["predicate"], annotation["object"]["label"]])
    return (f'<figure><a href="{src}"><svg viewBox="0 0 {w} {h}"><image href="{src}" width="{w}" '
            f'height="{h}"/>{boxes}</svg></a><figcaption>{html.escape(caption)} {labels}</figcaption></figure>')


def sheet(path, panels, size=(410, 308), columns=4):
    w, h = size
    css = ("body{font:14px Arial;background:#fafafa;margin:0;color:#222;display:grid;"
           f"grid-template-columns:repeat({columns},{w}px)" + "}figure{margin:0;text-align:center}"
           f"img,svg{{width:{w-6}px;height:{h-26}px;object-fit:contain;image-orientation:none}}")
    text = ('<!doctype html><meta charset="utf-8"><title>015 inspection</title><style>' + css +
            "</style>\n" + "\n".join(panels))
    if path.parent == EVAL and path.exists():
        if path.read_text(encoding="utf8") != text:
            raise ValueError(f"Review sheet changed: {path}")
        return
    path.write_text(text, encoding="utf8", newline="\n")


def prepare(split, limit):
    ranked, excluded, sources = pool(split)
    work = CACHE / split
    old_ids, old_paths = prior_images()
    selected = {g: ranked[g][:limit] for g in GROUPS}
    todo = list(dict.fromkeys(r["id"] for group in selected.values() for r in group))
    print("eligible", {g: len(ranked[g]) for g in GROUPS}, "screening", len(todo), flush=True)
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        info = dict(zip(todo, ex.map(lambda i: fetch(split, i), todo)))
    for group, items in selected.items():
        panels = []
        for idx, item in enumerate(items, 1):
            i = item["id"]
            item.update(info[i])
            if item.get("error"):
                print("unavailable", i, item["error"])
                panels.append(f"<figure>unavailable {idx} {i}</figure>")
                continue
            entry = panel(work / "images" / (i + ".jpg"), f"{idx} {i}", item["target"])
            panels.append(entry.replace(work.as_posix() + "/", ""))
        sheet(work / f"{group}.html", panels)
    prior = [panel(Path(os.path.relpath(p, work)), p.stem) for p in old_paths.values() if p.is_file()]
    sheet(work / "prior.html", prior, size=(190, 162), columns=9)
    write(work / "pool.json", {"split": split, "sources": sources, "prior_ids": sorted(old_ids),
                              "prior_hashes": sorted(old_paths), "excluded": excluded,
                              "eligible": {g: len(ranked[g]) for g in GROUPS}, "items": selected})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=PINS, default="test")
    parser.add_argument("--limit", type=int, default=20, help="preview this many candidates per group")
    args = parser.parse_args()
    prepare(args.split, args.limit)
