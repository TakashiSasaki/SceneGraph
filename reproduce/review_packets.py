"""Recreate the original blinded review packets. Never read or write a person's judgments."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments/015"
READY = EXP / "readiness"
DATA = ROOT / "reproduce/cases/review"
TRIALS = {
    "dev8": ("dev8-v1", None, 8, 288, 1335, 700),
    "dev40": ("dev40-v1", None, 40, 1440, 5140, 2695),
    "test": ("test-v1", "test-extra-v1", 60, 3060, 9758, 4638),
}
PROTOCOL = "015-blind-v1"
JSON_FILES = ("blind/cases.json", "audit/rows.json", "audit/mapping.json", "audit/summary.json")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(obj):
    return sha256(obj if isinstance(obj, bytes) else encode(obj)).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def put(path, body, save):
    check(path.resolve() == path and path.is_relative_to(ROOT), "indirect path")
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(body)
    check(path.is_file() and path.read_bytes() == body, "missing or changed file " + str(path))


def render(cases):
    # The original HTML used insertion order, the cases.json file sorted all keys.
    def obj(node):
        return dict(label=node["label"], bbox=node["bbox"])
    ordered = [dict(image=c["image"], case_id=c["case_id"], a=obj(c["a"]), b=obj(c["b"]),
                    predicate=c["predicate"]) for c in cases]
    check(ordered == cases, "unexpected visible fields")
    data = json.dumps(ordered, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    template = (EXP / "review.html").read_text("utf8")
    check(template.count("/*ITEMS*/[]") == 1, "changed review template")
    return template.replace("/*ITEMS*/[]", data).encode()


def source_path(group, identity):
    check(re.fullmatch("[0-9a-f]{16}", identity), "invalid image id")
    folder = EXP / "dataset/images" if group == "test" else ROOT / "experiments/003/images"
    return folder / (identity + ".jpg")


def assemble(group, packet, image_root=None):
    parent, child, count, graphs, edges, total = TRIALS[group]
    cases, rows, mapping, summary = (packet[key] for key in JSON_FILES)
    check((summary["parent"], summary["child"], summary["protocol"]) == (parent, child, PROTOCOL),
          "wrong experiment")
    check(summary["core_images"] == count == len(packet["sources"]) and
          summary["extra_images"] == (20 if child else 0), "wrong image count")
    check(summary["case_sha256"] == digest(cases) and summary["origin_sha256"] == digest(mapping),
          "changed review data")
    check(len(rows) == graphs and len(cases) == len(mapping) == total == summary["unique"] and
          summary["edges"] == edges and set(mapping) == {c["case_id"] for c in cases}, "wrong scope")
    check(Counter(r["state"] for r in rows) == summary["states"] and
          sorted({r["condition"] for r in rows}) == summary["conditions"], "wrong conditions")
    bodies = {name: encode(packet[name]) + b"\n" for name in JSON_FILES}
    bodies["blind/index.html"] = render(cases)
    images = {}
    for identity, sha in packet["sources"].items():
        path = source_path(group, identity)
        alias = digest([PROTOCOL, sha])[:16] + ".jpg"
        check(alias not in images, "duplicate image")
        images[alias] = identity
        if image_root is not None:
            path = image_root / path.relative_to(ROOT)
        check(path.is_file(), "missing photo " + str(path) +
              (" (restore.py test-images)" if group == "test" else " (see sparse-review.txt)"))
        body = path.read_bytes()
        check(digest(body) == sha, "changed photo " + identity)
        bodies["blind/" + alias] = body
    check({c["image"] for c in cases} == set(images), "image mismatch")
    expected = {(r["condition"], r["id"], r["key"]): r["edges"] for r in rows}
    check(len(expected) == graphs and sum(expected.values()) == edges, "invalid graph counts")
    observed = Counter()
    for c in cases:
        identity = images[c["image"]]
        sha = packet["sources"][identity]
        key = dict(sha256=sha, a=c["a"], b=c["b"], predicate=c["predicate"])
        check(c["case_id"] == digest([PROTOCOL, key])[:24], "case identity drift")
        origins = mapping[c["case_id"]]
        check(origins, "missing source")
        for o in origins:
            check(o["source"] == sha and o["unit_id"] == identity and o["edge"]["predicate"] == c["predicate"],
                  "invalid source")
            observed[o["condition"], identity, o["graph"]] += 1
    check(observed == Counter(expected), "graph multiplicity drift")
    return bodies


def export(group):
    parent, child, *_ = TRIALS[group]
    base = READY / ".local" / (("test-v1" if child else group) + "-packet")
    packet = {name: read(base / name) for name in JSON_FILES}
    sources = read(EXP / "runs" / parent / "manifest.json")["config"]["sources"]
    packet["sources"] = {s["id"]: s["sha256"] for s in sources}
    bodies = assemble(group, packet)
    for name, body in bodies.items():
        put(base / name, body, False)
    path = DATA / (group + ".json.gz")
    if not path.exists():
        put(path, gzip.compress(encode(packet), mtime=0), True)
    check(gzip.decompress(path.read_bytes()) == encode(packet), "changed snapshot")
    return dict(snapshot=digest(path.read_bytes()), files={k: digest(v) for k, v in bodies.items()})


def verify_runs(group, summary):
    sys.path.insert(0, str(READY))
    import review_edges
    parent, child = TRIALS[group][:2]
    calculated = review_edges.build(None, parent, child)
    check(calculated == summary, "source replay changed")
    print("Original run replay matched", parent, child or "")


def verify(group, save=False, runs=False, target=None):
    index = read(DATA / "files.json")[group]
    raw = (DATA / (group + ".json.gz")).read_bytes()
    check(digest(raw) == index["snapshot"], "snapshot changed")
    data = json.loads(gzip.decompress(raw))
    bodies = assemble(group, data)
    check({k: digest(v) for k, v in bodies.items()} == index["files"], "packet drift")
    if runs:
        verify_runs(group, data["audit/summary.json"])
    out = target if target is not None else READY / ".local" / ("public-" + group)
    check(out.resolve() == out and out.is_relative_to(ROOT), "unsafe output folder")
    if out.exists():
        check(all(p.resolve() == p and (p.is_dir() or p.relative_to(out).as_posix() in bodies)
                  for p in out.rglob("*")), "unexpected files, keep judgments outside packet")
    for name, body in bodies.items():
        put(out / name, body, save)
    print(group, len(bodies), "files;", TRIALS[group][4], "edges;", TRIALS[group][5], "cases;",
          index["files"]["blind/index.html"])
    print((out / "blind/index.html").relative_to(ROOT).as_posix())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=TRIALS)
    cli.add_argument("--save", action="store_true", help="write missing packet files without overwriting")
    cli.add_argument("--from-runs", action="store_true", help="also recalculate the mapping from restored trials")
    args = cli.parse_args()
    verify(args.group, args.save, args.from_runs)
