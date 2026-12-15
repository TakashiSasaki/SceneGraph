"""Compare only the frozen rankings against the YCB-V references."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from replay import (ARMS, EXP, OUT, flatten, freeze, load, packed, products, read, require, rows,
                    save_or_check, sha, tracker)


TRUTH = EXP / "household_media/truth.jsonl"
FIXED = products.VOTE / "pairs.jsonl"
SCOPE = products.VOTE / "all_clips.jsonl"


def references(clips):
    pinned = {TRUTH: "38e8b84f81f367cf9b9472dd092fe38bb6ed387b9899ad68777d22d0dc87865e",
              FIXED: "d8f17f8561525cb82303a74eb75b6dbc98e1dbafd1800fbb68467ee16d58b77e",
              SCOPE: "b5c26ecad0618bf1435034829e6e90b245899a03a52c72bcde2a1aa3db3dac58"}
    for p, checksum in pinned.items():
        require(sha(p.read_bytes()) == checksum, "reference drift")
    frames = {f["frame"]: f for seq in clips.values() for f in seq}
    targets = {}
    for r in map(json.loads, TRUTH.read_bytes().splitlines()):
        f = frames[r["frame_id"]]
        require((f["clip"], f["sha256"], f["t"]) == (r["clip_id"], r["sha256"], r["t_ms"]),
                "reference mismatch")
        targets[r["frame_id"]] = {o["obj_id"]: o for o in r["objects"] if o["pixels"]}
    matches = {}
    for a in map(json.loads, FIXED.read_bytes().splitlines()):
        if a["pred"]:
            key = a["frame"].replace(":", "_") + "-" + a["pred"]
            require(key not in matches and key in frames[a["frame"]]["nodes"], "pairing mismatch")
            matches[key] = a["id"] if a["status"] == "matched" else None
    prior = {(c, r["q"]): v for r in map(json.loads, SCOPE.read_bytes().splitlines())
             if r["method"] == "majority-crop" for c, v in r["clips"].items()}
    require(len(matches) == 150 and len(prior) == 63 and len(targets) == 24, "incomplete reference")
    return targets, matches, prior, {p.relative_to(EXP).as_posix(): d for p, d in pinned.items()}


def measure(nodes, targets, matches, at, q, expected, out):
    order = out["hits"].get(str(q), [])
    if not order:
        return dict(status="miss" if expected is not None else "silent", exact=False, paired=False,
                    confirmed=False, key=None, donors=[], gap=None, borrowed=False, future=False)
    key = order[0]
    n = nodes[key]
    require(n["t"] <= at, "later location")
    donors = out["holds"].get(key, {}).get("support", [key])
    require(donors and all(nodes[k]["clip"] == n["clip"] and nodes[k]["direct"] == q for k in donors),
            "missing name source")
    ref = targets[n["frame"]].get(q)
    iou = tracker.overlap(n["box"], ref["bbox"]) if ref else None
    gap = expected - n["t"] if expected is not None else None
    right = iou is not None and iou >= .5
    exact = gap == 0 and right
    assigned = exact and matches[key] == ref["id"]
    if gap is None:
        status = "unannotated"
    elif gap < 0:
        status = "later_than_reference"
    elif gap > 0:
        status = "older_right" if right else "older_other"
    else:
        status = "exact" if right else "other_box"
    return dict(status=status, exact=exact, paired=assigned,
                confirmed=assigned and all(matches[k] == ref["id"] for k in donors),
                key=key, donors=donors, gap=gap, iou=iou, borrowed=not n["direct"],
                future=all(nodes[k]["t"] > at for k in donors),
                any_future=any(nodes[k]["t"] > at for k in donors))


def anchor(metrics, prior):
    # Reproduce the old single-endpoint results before comparing the additional time points.
    last = prior["last"]
    key = last["frame"].replace(":", "_") + "-" + last["key"] if last else None
    require(key == metrics["key"] and prior["correct_last"] == metrics["exact"], "prior differs")


def sum_rows(cases, arm):
    c = Counter()
    for case in cases:
        r = case["out"][arm]
        base = case["out"]["direct"]
        annotated = case["target"] is not None
        c["positive" if annotated else "outside"] += 1
        c[r["status"]] += 1
        c["gain"] += int(r["exact"] and not base["exact"])
        c["loss"] += int(base["exact"] and not r["exact"])
        c["new_outside"] += int(not annotated and bool(r["key"]) and not base["key"])
        for k in ("paired", "confirmed", "borrowed", "future", "any_future"):
            c[k] += int(r.get(k, False))
        c["future_exact"] += int(r["future"] and r["exact"])
        c["borrowed_exact"] += int(r["borrowed"] and r["exact"])
        c["borrowed_confirmed"] += int(r["borrowed"] and r["confirmed"])
        if case["end"]:
            c["end_exact"] += int(r["exact"])
            c["end_outside"] += int(r["status"] == "unannotated")
    return c


def evaluate(clips, catalog, rankings):
    targets, matches, prior, hashes = references(clips)
    cases = []
    for r in rankings:
        clip, at = r["clip"], r["cutoff"]
        seq = clips[clip]
        nodes = flatten(seq)
        end = at == seq[-1]["t"]
        for item in catalog:
            q = item["id"]
            target = max((f["t"] for f in seq if f["t"] <= at and q in targets[f["frame"]]), default=None)
            out = {arm: measure(nodes, targets, matches, at, q, target, r["methods"][arm]) for arm in ARMS}
            if end:
                anchor(out["direct"], prior[clip, q])
            last = prior[clip, q]["last"]
            cases.append(dict(clip=clip, at=at, q=q, product=item["aliases"][0], target=target,
                              end=end, unsafe=bool(last and last["time"] > at), out=out))
    require(len(cases) == len({(r["clip"], r["at"], r["q"]) for r in cases}) == 504,
            "wrong query set")
    return cases, hashes


FIELDS = ("positive exact gain loss other_box older_right older_other miss later_than_reference "
          "paired confirmed borrowed borrowed_exact borrowed_confirmed future future_exact any_future "
          "outside unannotated new_outside silent end_exact end_outside").split()


def report(save):
    freeze(False)
    clips, catalog, rankings = load()
    cases, hashes = evaluate(clips, catalog, rankings)
    counts = ["clip\tarm\t" + "\t".join(FIELDS)]
    changes = ["clip\tms\tproduct\tarm\told\told_key\tnew\tnew_key\tdonors\tfuture_only\tpaired_chain"]
    for clip in ["all", *clips]:
        selected = cases if clip == "all" else [r for r in cases if r["clip"] == clip]
        for arm in ARMS:
            c = sum_rows(selected, arm)
            counts.append("\t".join([clip, arm, *(str(c[k]) for k in FIELDS)]))
            if clip == "all":
                print(arm, *(c[k] for k in ("exact", "confirmed", "borrowed", "future", "unannotated")))
    for r in cases:
        base = r["out"]["direct"]
        for arm, v in r["out"].items():
            if base["key"] != v["key"]:
                changes.append("\t".join(map(str, [r["clip"], r["at"], r["product"], arm, base["status"],
                        base["key"] or "", v["status"], v["key"], ",".join(v["donors"]),
                        int(v["future"]), int(v["confirmed"])])))
    files = {"comparisons.tsv": ("\n".join(counts)+"\n").encode(),
             "changes.tsv": ("\n".join(changes)+"\n").encode(),
             "assessed.jsonl.gz": gzip.compress(rows(cases), mtime=0)}
    stats = dict(ranking=sha((OUT/"frozen.json").read_bytes()), script=sha(Path(__file__).read_bytes()),
                 references=hashes, questions=len(cases), unsafe_latest=sum(r["unsafe"] for r in cases),
                 unsafe_annotated=sum(r["unsafe"] and r["target"] is not None for r in cases),
                 files={k: sha(v) for k, v in files.items()})
    files["metrics.json"] = packed(stats) + b"\n"
    save_or_check(files, save)
    print(stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    report(p.parse_args().save)
