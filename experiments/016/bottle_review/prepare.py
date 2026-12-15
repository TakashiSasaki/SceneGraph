"""Create a local, blind review packet. No model calls and no external resources."""
import argparse
from collections import Counter
import csv
import io
import json
import math
from pathlib import Path
import re
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from bottle_check import OPTIONS, ROOT, digest, registered, require, sha

PACKET = HERE / ".local" / "kit"
FIELDS = ["slot", "label", "note"]
# Present all answers with the same weight, ordered by the Japanese captions.
CHOICES = {"hand": "手", "electronic_device": "電子機器", "box": "箱", "bottle": "ボトル",
           "other": "その他", "uncertain": "判別できない"}
COUNTS = {"box-k2-v1": 5, "box-gap-v1": 17, "storage-v1": 19}


def geometry(box, width, height, margin=.75):
    x, y, r, s = box
    require(0 <= x < r <= 1 and 0 <= y < s <= 1, "invalid target")
    pad_x, pad_y = (r-x)*margin, (s-y)*margin
    extent = [max(0, math.floor((x-pad_x)*width)), max(0, math.floor((y-pad_y)*height)),
              min(width, math.ceil((r+pad_x)*width)), min(height, math.ceil((s+pad_y)*height))]
    actual = [x*width, y*height, r*width, s*height]
    return actual, extent


def csv_template(slots):
    buf = io.StringIO(newline="")
    out = csv.writer(buf, lineterminator="\r\n")
    out.writerow(FIELDS)
    out.writerows([slot, "", ""] for slot in slots)
    return buf.getvalue().encode("utf-8-sig")


def inspect_csv(raw, slots, *, blank=False):
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    require(next(rows, None) == FIELDS, "unexpected header")
    found = set()
    done = 0
    for entry in rows:
        require(len(entry) == 3, "unexpected column count")
        slot, label, note = entry
        require(slot in slots and slot not in found, "missing, duplicate or foreign slot")
        require(not label or label in CHOICES, "invalid label")
        require(not blank or not (label or note), "template contains answers")
        found.add(slot)
        done += bool(label)
    require(found == set(slots), "incomplete slot list")
    return {"rows": len(found), "judged": done, "unanswered": len(found)-done}


def frames(items):
    media = {}
    cards = []
    for rec in sorted(items, key=lambda x: digest(["review-order-v1", x["id"]])):
        slot, raw = rec["id"], rec["image"]
        require(slot == digest([rec["run_id"], rec["frame_id"], rec["node"], rec["box"]])[:16],
                "slot mismatch")
        path = ROOT / rec["path"]
        if raw not in media:
            require(sha(path) == raw, "frame changed")
            with Image.open(path) as pic:
                require(pic.format == "PNG" and pic.mode == "RGB" and not pic.info, "unexpected metadata")
                pic.verify()
            with Image.open(path) as pic:
                pic.load()
                size = pic.size
            media[raw] = (path, f"media/{len(media)+1:02d}.png", size)
        _, name, (width, height) = media[raw]
        target, zoom = geometry(rec["box"], width, height)
        cards.append(dict(slot=slot, src=name, width=width, height=height,
                          rect=target, zoom=zoom))
    return cards, media


def documents(cards):
    slots = [c["slot"] for c in cards]
    require(set(CHOICES) == set(OPTIONS["category"]), "class mismatch")
    require(len(slots) == len(set(slots)) == 41, "slot count")
    template = (HERE / "page.template").read_text(encoding="utf-8")
    encode = lambda obj: json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    html = template.replace("@@CARDS@@", encode(cards)).replace("@@CHOICES@@", encode(CHOICES))
    require(not re.search(r"(R2-low|R2-D|DINO|Qwen|Gemma|ego_|score|storage-v1|box-k2|box-gap"
                          r"|sha256|frame_id|run_id|clip_id|https?://|file://|\.\./|@@)", html, re.I),
            "unexpected source data or external reference")
    blank = csv_template(slots)
    inspect_csv(blank, slots, blank=True)
    return {"review.html": html.encode(), "review.csv": blank}


def new_or_identical(path, data, build):
    if build and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
    require(path.is_file() and sha(path) == digest(data), f"missing or modified {path.name}, no overwrite")


def packet(build=False, answers=None):
    items = registered()  # read-only manifest, raw response, prediction and input hash verification
    require(Counter(i["run_id"] for i in items) == COUNTS, "cohort drift")
    cards, media = frames(items)
    require(len(media) == 34, "frame count")
    docs = documents(cards)
    for expected, (src, name, _) in media.items():
        target = PACKET / name
        if build and not target.exists():
            raw = src.read_bytes()
            require(digest(raw) == expected, "frame changed during copy")
            new_or_identical(target, raw, True)
        require(target.is_file() and sha(target) == expected, "media mismatch")
    for name, data in docs.items():
        new_or_identical(PACKET / name, data, build)
    new_or_identical(HERE / "review.csv", docs["review.csv"], build)
    expected_paths = set(docs) | {c["src"] for c in cards}
    require(expected_paths == {p.relative_to(PACKET).as_posix() for p in PACKET.rglob("*") if p.is_file()},
            "extra or absent packet files")
    report = {
        "selection": COUNTS, "slots": len(cards), "images": len(media),
        "registry_sha256": digest(items), "packet_media_sha256": digest({r[1]: h for h,r in media.items()}),
        "files": {name: digest(raw) for name, raw in docs.items()},
        "template": inspect_csv(docs["review.csv"], [c["slot"] for c in cards], blank=True),
    }
    new_or_identical(HERE / "verification.json",
                     (json.dumps(report, indent=2, sort_keys=True)+"\n").encode(), build)
    if answers:
        report["answers"] = inspect_csv(answers.read_bytes(), [c["slot"] for c in cards])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="only create missing local files")
    parser.add_argument("--answers", type=Path, help="validate a separate review CSV")
    args = parser.parse_args()
    print(json.dumps(packet(args.build, args.answers), indent=2))
