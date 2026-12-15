"""Rank a fixed list of OCR word candidates. No reference annotations are inputs here."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent / "books_media"
READ = HERE.parent / "book_dino_read"
REPORT = HERE / "reports"
PINS = {
    MEDIA / "frozen.json": "f0748092a22806ec57b89aace75f7267210bee471918d78608de89586d007ca6",
    READ / "frozen.json": "3a5434917b72901dc5394d49d4b8eab44ac553cad07bcf7f46e2f2e976c61b6e",
    READ / "clean-frozen.json": "54be763bdab824025b419ced2ac5df6695865a570aa9f78f672bdc8992aa849f",
}
GROUP = "single/R2-low"
ITEMS = ("book", "book spine", "magazine", "dvd case", "cd case")
ORIG = ("native", "large", "left", "right")
UNION = ORIG + ("jp3", "en2", "en3", "block", "tile")
MODES = {
    "original": (ORIG, None),
    "en3/all/keep": (("en3",), None),
    "union/all/keep": (UNION, None),
    "cut/item": ((), "item"),
    "cut/all": ((), "all"),
    "pool/en3/item": (("en3",), "item"),
    "pool/union/all": (UNION, "all"),
}
POLICIES = ("base", "tie_photo_rev", "tie_uid", "tie_raw", "literal",
            "photo", "shared", "near", "near3", "shared_near",
            "photo_edit", "near_edit", "near_swap")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pack(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True,
                       allow_nan=False) + "\n").encode("utf8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, sha):
    raw = path.read_bytes()
    need(digest(raw) == sha, str(path) + " changed")
    return raw


def output(path, raw, save):
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    need(path.read_bytes() == raw, str(path) + " differs")


def normalize(text):
    return re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", unicodedata.normalize("NFKC", text).casefold())


def questions(raw):
    out = {}
    for r in csv.DictReader(io.StringIO(raw.decode("utf8")), delimiter="\t"):
        q = r["question"]
        target = re.findall("「([A-Za-z0-9]+)」", q)
        key = r["id"]
        need(len(target) == 1 and key not in out, "invalid question")
        # Leave a space: A「DANCE」WITH must not become AWITH.
        terms = re.findall("[a-z]+", re.sub("「[^」]+」", " ", q).lower())
        out[key] = dict(raw=target[0], term=normalize(target[0]), context=list(dict.fromkeys(terms)))
    return out


def area(b):
    return (b[2] - b[0]) * (b[3] - b[1])


def intersect(a, b):
    return max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))


def iou(a, b):
    inter = intersect(a, b)
    return inter / (area(a) + area(b) - inter)


def is_item(n):
    return area(n["bbox"]) <= .40 and n["label"] in ITEMS


def containing(word, frame):
    b = word["bbox"]
    return {n["id"] for n in frame["nodes"]
            if is_item(n) and intersect(n["bbox"], b) / area(b) >= .6}


def gap(a, b, size):
    # Short-side normalisation handles a vertical spine as well as a horizontal title.
    w, h = size
    sx = max(0, a[0]-b[2], b[0]-a[2]) * w
    sy = max(0, a[1]-b[3], b[1]-a[3]) * h
    unit = min(min((x[2]-x[0])*w, (x[3]-x[1])*h) for x in (a, b))
    return math.hypot(sx, sy) / unit


@lru_cache(maxsize=65536)
def edit_allowed(term, observed):
    if term == observed:
        return True
    limit = 2 if len(term) >= 8 else int(len(term) >= 5)
    if not limit or abs(len(term)-len(observed)) > limit:
        return False
    row = list(range(len(observed)+1))
    for a in term:
        nxt = [row[0]+1]
        for j, b in enumerate(observed):
            nxt.append(min(row[j]+(a != b), row[j+1]+1, nxt[-1]+1))
        row = nxt
    return row[-1] <= limit


def baseline(words, passes):
    def order(w):
        return -w["conf"], w["image"], passes.index(w["pass"]), w["index"]
    kept = []
    for w in sorted(words, key=order):
        if not any(w["image"] == x["image"] and iou(w["bbox"], x["bbox"]) >= .5 for x in kept):
            kept.append(w)
    return kept


def evidence(w, terms, index, frames, sizes, containers):
    hits = {}
    image, a = w["image"], w["bbox"]

    def boxes(p):
        if p["uid"] not in containers:
            containers[p["uid"]] = containing(p, frames[image])
        return containers[p["uid"]]

    for t in terms:
        best = {}
        for z in index[t][image]:
            b = z["bbox"]
            # Exclude two OCR interpretations of the same patch.
            if w["uid"] == z["uid"] or intersect(a, b) / min(area(a), area(b)) >= .5:
                continue
            d = gap(a, b, sizes[image])
            shared = sorted(boxes(w) & boxes(z))
            exact = normalize(z["raw"]) == t
            for tag in (["edit", "exact"] if exact else ["edit"]):
                for group in ([tag, "shared"] if shared and tag == "exact" else [tag]):
                    key = (d, -z["conf"], z["uid"])
                    if group not in best or key < best[group][0]:
                        best[group] = key, dict(uid=z["uid"], raw=z["raw"], gap=d, shared=shared)
        if best:
            hits[t] = {k: x[1] for k, x in best.items()}
    return hits


def score(policy, hit, terms):
    tag = "shared" if policy.startswith("shared") else "edit" if policy.endswith("_edit") else "exact"
    chosen = [hit[t][tag]["gap"] for t in terms
              if (policy != "near3" or len(t) >= 3) and tag in hit.get(t, {})]
    if "near" in policy:
        return sum(1 / (1 + d) for d in chosen if d <= 3)
    return len(chosen)


def permutations(words, question, swap, supports):
    ids = [w["uid"] for w in words]
    orders = {"base": ids}
    rev = {im: i for i, im in enumerate(sorted({w["image"] for w in words}, reverse=True))}
    controls = {
        "tie_photo_rev": lambda w: (-w["conf"], rev[w["image"]]),
        "tie_uid": lambda w: (-w["conf"], w["uid"]),
        "tie_raw": lambda w: (-w["conf"], w["raw"]),
        "literal": lambda w: w["raw"] != question["raw"],
    }
    for p, key in controls.items():
        orders[p] = [w["uid"] for w in sorted(words, key=key)]
    strengths = {}
    for p in POLICIES:
        if p in orders:
            continue
        terms = swap if p == "near_swap" else question["context"]
        scores = {uid: score(p, supports[uid], terms) for uid in ids}
        orders[p] = sorted(ids, key=lambda k: -scores[k])
        strengths[p] = {k: v for k, v in scores.items() if v}
    need(set(orders) == set(POLICIES) and all(sorted(xs) == sorted(ids)
                                               for xs in orders.values()), "candidate drift")
    return orders, strengths


def sources():
    meta, original, clean = [json.loads(checked(p, h)) for p, h in PINS.items()]
    need(original["inputs"] == clean["inputs"], "clean comparison changed inputs")

    def data(name):
        return checked(MEDIA / name, meta[name])

    def zipped(name):
        p = READ / (name + ".json.gz")
        key = p.relative_to(HERE.parent).as_posix()
        h = original["inputs"].get(key) or original["results"].get(p.name) or clean["results"][p.name]
        return json.loads(gzip.decompress(checked(p, h)))

    images = [json.loads(x) for x in data("inputs.jsonl").splitlines()]
    sizes = {p["id"]: p["size"] for p in images}
    frames = zipped("regions")[GROUP]
    for p in images:
        checked(MEDIA / p["path"], p["sha256"])
        need(frames[p["id"]]["input"] == p["sha256"], "detector photo mismatch")
    qs = questions(data("questions.tsv"))
    need(len(sizes) == len(images) == len(frames) == 8 and len(qs) == 24, "development set changed")
    need(qs["q05"]["term"] == qs["q19"]["term"] == "2", "swap control changed")
    legacy = {x["id"]: x["ranked"] for x in map(json.loads, data("ranks.jsonl").splitlines())
              if x["method"] == "all"}
    whole, cut = zipped("whole"), zipped("words")
    need(len(cut) == 58808 and len(whole) == 17085, "OCR record count")
    warnings = json.loads(checked(READ / "warnings.json", clean["results"]["warnings.json"]))
    flagged = {(w["key"], w["angle"]) for w in warnings["flagged"]}
    roles = zipped("crops")["by_role"]
    for run in ("raw", "clean"):
        selected = [(i, w) for i, w in enumerate(cut)
                    if run == "raw" or (w["source"], w["angle"]) not in flagged]
        need(len(selected) == (58808 if run == "raw" else 58319), "warning exclusion")
        by_crop = defaultdict(list)
        for k, (i, w) in enumerate(selected):
            by_crop[w["source"]].append(dict(w, uid=f"c{k}", original=f"c{i}"))
        cuts = {}
        for kind in ("item", "all"):
            keys = {roles[f"{GROUP}/{im}/{n['id']}/0"]
                    for im, f in frames.items() for n in f["nodes"] if kind == "all" or is_item(n)}
            cuts[kind] = [w for k in sorted(keys) for w in by_crop[k]]
        old = {r["id"]: r["ranks"] for r in zipped(("clean-" if run == "clean" else "")+"rankings")
               if r["group"] == GROUP}
        for name, (passes, kind) in MODES.items():
            words = [w for w in whole if w["pass"] in passes] + cuts.get(kind, [])
            yield (run, name, words, passes + (("cut",) if kind else ()), frames, sizes, qs, legacy, old)


def trial(run, mode, words, passes, frames, sizes, qs, legacy, old):
    lookup = defaultdict(list)
    for w in words:
        lookup[normalize(w["raw"])].append(w)
    context = {t for q in qs.values() for t in q["context"]}
    index = {t: defaultdict(list) for t in context}
    for t in context:
        for key, candidates in lookup.items():
            if edit_allowed(t, key):
                for w in candidates:
                    index[t][w["image"]].append(w)
    candidates = {}
    regions = {}
    targets = []
    for qid, q in qs.items():
        ranked = baseline(lookup[q["term"]], passes)
        if mode == "original":
            need([{k: v for k, v in w.items() if k != "uid"} for w in ranked] == legacy[qid],
                 "original OCR ranking changed")
        else:
            need([w["uid"] for w in ranked] == old[qid][mode], "prior ranking changed " + mode + qid)
        swap = qs[{"q05": "q19", "q19": "q05"}.get(qid, qid)]["context"]
        terms = sorted(set(swap+q["context"]))
        supports = {w["uid"]: evidence(w, terms, index, frames, sizes, regions) for w in ranked}
        orders, scores = permutations(ranked, q, swap, supports)
        targets.append(dict(id=qid, query=q, swap=swap, orders=orders, score=scores, support=supports))
        candidates.update({w["uid"]: w for w in ranked})
    evidence_ids = {s["uid"] for t in targets for h in t["support"].values()
                    for m in h.values() for s in m.values()}
    candidates.update({w["uid"]: w for w in words if w["uid"] in evidence_ids})
    return dict(run=run, mode=mode, pool=len(words), words=candidates, targets=targets)


def execute(save=False):
    rows = [trial(*args) for args in sources()]
    raw = b"".join(pack(row) for row in rows)
    # Ignore gzip's platform header and zlib differences on replay.
    path = REPORT / "rankings.jsonl.gz"
    if save and not path.exists():
        output(path, gzip.compress(raw, mtime=0), True)
    need(gzip.decompress(path.read_bytes()) == raw, "changed ranking bytes")
    seal = dict(sources={p.relative_to(HERE.parent).as_posix(): h for p, h in PINS.items()},
                code=digest(Path(__file__).read_bytes()), rankings=digest(raw),
                blocks=len(rows), matched=sum(len(r["targets"]) for r in rows), policies=POLICIES)
    output(REPORT / "frozen.json", pack(seal), save)
    print("reproduced", seal["matched"], "prior rankings;", len(POLICIES), "policies", digest(raw))
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    execute(cli.parse_args().save)
