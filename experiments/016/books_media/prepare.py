"""Validate the Open Images train sample and project TextOCR validation labels onto it."""
import argparse
import csv
import hashlib
import os
import re
import urllib.request
from PIL import Image

from common import HERE, DATA, encode, load, need, questions, rows, save, sha

BY2 = "https://creativecommons.org/licenses/by/2.0/"


def fetch(name, info, online):
    need(name == info["url"].split("/")[-1], "download filename")
    dest = DATA / name
    if not dest.exists() and online:
        tmp = dest.with_suffix(".download")
        with urllib.request.urlopen(info["url"], timeout=180) as r, tmp.open("wb") as f:
            while data := r.read(1024 * 1024):
                f.write(data)
        need(tmp.stat().st_size == info["bytes"] and sha(tmp) == info["sha256"], "source drift " + name)
        tmp.rename(dest)
    need(dest.stat().st_size == info["bytes"] and sha(dest) == info["sha256"], "asset hash " + name)
    return dest


def verify_page(url):
    with urllib.request.urlopen(url, timeout=25) as page:
        need(page.url.rstrip("/") == url and re.search(r'"license":\s*"' + re.escape(BY2) + '"',
                                                      page.read().decode("utf8")), "check rights " + url)


def screen():
    old = rows(HERE.parent / "public_media/assets.jsonl")
    ids, hashes = {x["id"] for x in old}, {x["sha256"] for x in old}
    prior = HERE.parent.parent / "015/dataset/evaluation"
    summary = load(prior / "summary.json")
    pool = rows(prior / "screened-pool.jsonl")
    ids.update(summary["previous_ids"])
    ids.update(a["id"] for a in pool)
    hashes.update(summary["previous_hashes"])
    hashes.update(a["sha256"] for a in pool)
    return ids, hashes, {x["page"].rstrip("/") for x in old}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save", action="store_true", help="allow creating missing manifests")
    ap.add_argument("--fetch", action="store_true", help="download missing files only")
    ap.add_argument("--pages", action="store_true", help="re-check current license on Flickr")
    opt = ap.parse_args()
    DATA.mkdir(exist_ok=True, parents=True)
    cfg = load(HERE / "lock.json")
    assets = cfg["photos"]
    for name, entry in cfg["metadata"].items():
        fetch(name, entry, opt.fetch)
    with (DATA / "train-images-boxable-with-rotation.csv").open(encoding="utf8", newline="") as f:
        it = csv.reader(f)
        header = next(it)
        meta = {r[0]: dict(zip(header, r, strict=True)) for r in it if r and r[0] in assets}
    oc = load(DATA / "TextOCR_0.1_val.json")
    qa = load(DATA / "TextVQA_0.5.1_val.json")["data"]
    ids, hashes, pages = screen()
    inputs, credits, ocr, opaque = [], [], [], {}
    for key, spec in assets.items():
        m, t = meta[key], spec["terms_check"]
        need(m["OriginalLandingURL"] == t["source"] and m["License"] == t["license"] == BY2, "license")
        need(m["Subset"] == "train" and m["Rotation"] in ("", "0", "0.0") and m["Author"], "source")
        need(key not in ids and spec["sha256"] not in hashes and t["source"] not in pages, "duplicate")
        ids.add(key)
        hashes.add(spec["sha256"])
        pages.add(t["source"])
        if opt.pages:
            verify_page(t["source"])
        dest = fetch(key + ".jpg", spec, opt.fetch)
        k = opaque[key] = "b" + spec["sha256"][:10]
        with Image.open(dest) as im:
            im.load()
            size = [im.width, im.height]
            need(im.format == "JPEG" and im.getexif().get(274, 1) == 1, "image format")
            rgb = hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()
        need(size == [oc["imgs"][key][p] for p in ("width", "height")], "OCR coordinates")
        related = [q for q in qa if q["image_id"] == key]
        need(related and all(q["set_name"] == "val" and q["flickr_original_url"] == m["OriginalURL"]
                             and [q["image_width"], q["image_height"]] == size for q in related), "VQA source")
        inputs.append(dict(id=k, path=os.path.relpath(dest, HERE).replace("\\", "/"),
                           sha256=spec["sha256"], size=size, rgb_sha256=rgb))
        credits.append(dict(id=k, openimages_id=key, original=m["OriginalURL"], page=t["source"],
                            author=m["Author"], author_page=m["AuthorProfileURL"], title=m["Title"],
                            license=m["License"], url=spec["url"], checked=t["date"],
                            rotation=m["Rotation"], textvqa_question_ids=[q["question_id"] for q in related]))
        for ann in oc["imgToAnns"][key]:
            obj = oc["anns"][ann]
            need(obj["image_id"] == key and obj["id"] == ann, "OCR annotation identity")
            xs, ys = obj["points"][::2], obj["points"][1::2]
            xywh = [min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)]
            need(max(abs(v-t) for v,t in zip(xywh, obj["bbox"], strict=True)) < 1e-6, "box format")
            ocr.append(obj)
    need(len(set(opaque.values())) == len({r["rgb_sha256"] for r in inputs}) == 8, "repeated image")
    terms, truth = questions(), []
    for row in load(HERE / "selection.json"):
        a = oc["anns"][row["ann_id"]]
        key = a["image_id"]
        w, h = [oc["imgs"][key][p] for p in ("width", "height")]
        x, y, dx, dy = a["bbox"]
        need(0 <= x < x+dx <= w+0.5 and 0 <= y < y+dy <= h+0.5, "reference range")
        need(a["utf8_string"].casefold() == terms[row["id"]] and a["id"] in oc["imgToAnns"][key],
             "wrong text or image")
        truth.append(dict(**row, image=opaque[key], text=a["utf8_string"],
                          bbox=[x/w, y/h, (x+dx)/w, (y+dy)/h], points_px=a["points"]))
    need(len(truth) == len({a["ann_id"] for a in truth}) == len(terms)
         and set(terms) == {t["id"] for t in truth}, "missing or duplicated anchor")
    for file, lines in [("inputs", sorted(inputs, key=lambda a:a["id"])), ("credits", credits),
                        ("truth", truth), ("words", ocr)]:
        save(HERE / (file+".jsonl"), b"".join(map(encode, lines)), opt.save)
    print("verified", len(inputs), "images,", len(ocr), "word records,",
          sum(x["utf8_string"] != "." for x in ocr), "transcriptions,", len(truth), "anchors")


if __name__ == "__main__":
    main()
