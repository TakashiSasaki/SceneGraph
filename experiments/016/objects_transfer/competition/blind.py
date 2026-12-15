"""Replay single-word DINO queries. No annotation or evaluation inputs in this stage."""
import argparse
import gzip
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TRANSFER = HERE.parent
OLD = TRANSFER / "reports/detector"
OUT = HERE / "reports"
sys.path.insert(0, str(TRANSFER))
import replay
import record as rec
from record import digest, packed, read, sha

PIN = "9323116b5ac541fed43df9e26f0cb66c214068c46d55172a66dccf5633fc3dbd"
CUTS = tuple(range(20, 91, 5))
CAP = 24
CROSS = (70, 80, 90)
POLICIES = ("keep", *(f"{n}-{action}" for n in CROSS for action in ("refill", "fixed")))
FORMS = ("bare", "article")


def need(check, msg):
    if not check:
        raise ValueError(msg)


def official():
    need(sha(OLD / "receipt.json") == PIN, "wrong detector report")
    lock = read(OLD / "receipt.json")
    need(sha(Path(replay.__file__)) == lock["scoring"], "changed raw verifier")
    return lock


def compare_official(name, raw):
    data = (OLD / name).read_bytes()
    need(digest(data) == official()["files"][name], "changed official output " + name)
    unpack = gzip.decompress if name.endswith(".gz") else lambda x: x
    need(unpack(raw) == unpack(data), "different replay " + name)


def publish(folder, files, save):
    need(folder.resolve() == folder, "redirected output")
    if save and not folder.exists():
        folder.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=folder.parent) as temp:
            stage = Path(temp)/"results"
            stage.mkdir()
            for name, raw in files.items():
                (stage/name).write_bytes(gzip.compress(raw, compresslevel=6, mtime=0)
                                         if name.endswith(".gz") else raw)
            stage.rename(folder)
    need(folder.is_dir() and {p.name for p in folder.iterdir()} == files.keys(), "missing or extra report")
    for name, expected in files.items():
        data = (folder/name).read_bytes()
        need((gzip.decompress(data) if name.endswith(".gz") else data) == expected, "changed report " + name)


def condition(form, cut, policy):
    return f"{form}-{cut:02d}-{policy}"


def key(row):
    return "%d.%d" % tuple(row["source"])


def suppress(seq, policy, cap=CAP):
    """Input is sorted and already cleaned. Return kept IDs and blocker IDs in original order."""
    need(policy in POLICIES, "bad cross policy")
    threshold = None if policy == "keep" else int(policy[:2])/100
    fixed = policy.endswith("-fixed")
    ids, blocked = [], {}
    for k, v in enumerate(seq):
        if fixed and k >= cap or len(ids) == cap:
            break
        clash = next(((j, rec.d.iou(seq[j]["bbox"], v["bbox"])) for j in ids
                      if seq[j]["label"] != v["label"] and rec.d.iou(seq[j]["bbox"], v["bbox"]) >= threshold),
                     None) if threshold is not None else None
        if clash is not None:
            j, overlap = clash
            blocked[key(v)] = dict(by=key(seq[j]), iou=overlap)
        else:
            ids.append(k)
    return dict(kept=[key(seq[k]) for k in ids], suppressed=blocked, refill=sum(k >= cap for k in ids))


def materialize(block, policy):
    lookup = {key(r): r for r in block["sequence"]}
    arm = block["selection"][policy]
    kept = [lookup[k] for k in arm["kept"]]
    need(len(kept) == len(set(arm["kept"])) <= CAP, "invalid subset")
    # Reassign n1, n2, ... as in the official scorer. Cross-condition identity is the (query, raw index).
    return dict(status="ok", nodes=[dict(id=f"n{i}", label=n["label"], bbox=n["bbox"], score=n["score"],
                                         source=key(n)) for i, n in enumerate(kept, 1)])


def block(p, form, cut, preds):
    with patch.object(rec.d, "CLASSES", rec.LABELS):
        result = rec.d.select(preds, rec.LABELS, box=cut/100, nms=.50, cap=None)
    changes = []
    seq = rec.boundary.clean(result, form, (p["width"], p["height"]), "clip1px", p["id"], changes)
    need(seq["status"] == "ok", "unsupported clean result")
    nodes = [dict(source=r["source"], label=r["label"], score=r["score"], bbox=r["bbox"])
             for r in seq["trace"]]
    need(len({key(x) for x in nodes}) == len(nodes)
         and all(x["score"] >= y["score"] for x, y in zip(nodes, nodes[1:])), "source or order drift")
    states = {key(x): x["state"] for x in result["trace"]}
    for x in changes:
        states[key(x)] = x["action"]
    selections = {s: suppress(nodes, s) for s in POLICIES}
    unit = dict(id=p["id"], form=form, cut=cut, sequence=nodes, changes=changes, states=states, selection=selections)
    base = materialize(unit, "keep")
    need([{k: n[k] for k in ("id", "label", "bbox", "score")} for n in base["nodes"]]
         == rec.boundary.rescore(seq, CAP)["nodes"], "changed boundary/cap")
    for x in CROSS:
        fixed, refill = [selections[f"{x}-{s}"]["kept"] for s in ("fixed", "refill")]
        need(refill[:len(fixed)] == fixed, "unexpected refill order")
    return unit


def replay_inputs():
    import torch
    torch.set_num_threads(1)
    lock = official()
    cfg = rec.manifest()
    need(digest(cfg) == lock["job"] and len(cfg["sources"]) == 56, "wrong cohort or config")
    jobs = rec.registration(cfg, False)
    results, states, receipts = replay.audit(rec.FOLDER, cfg, jobs, False)
    need(len(results) == len(receipts) == len(states) == 1120
         and set(states.values()) == {"ok"}, "incomplete detector")
    compare_official("attempts.jsonl.gz", replay.compress(receipts))
    old = {p["id"]: rec.detections(p, results) for p in cfg["sources"]}
    compare_official("records.jsonl.gz", replay.compress(dict(id=i, method=m, **row)
                                                   for i, arms in old.items() for m, row in arms.items()))
    return cfg, old, results


def freeze(save=False):
    cfg, prior, raw = replay_inputs()
    blocks = []
    for p in cfg["sources"]:
        i = p["id"]
        for form in FORMS:
            preds = [raw[rec.tid(form, i, j)] for j in range(10)]
            prev = None
            for cut in CUTS:
                b = block(p, form, cut, preds)
                seq = b["sequence"]
                if prev is not None:
                    need(prev[:len(seq)] == seq, "not a prefix after raising threshold")
                prev = seq
                if cut == 30:
                    ref = prior[i][form+"-clip1px-24"]
                    base = materialize(b, "keep")
                    need(ref["status"] == base["status"]
                         and ref["nodes"] == [{k: v for k, v in r.items() if k != "source"} for r in base["nodes"]]
                         and ref["changes"] == b["changes"], "official clip1px-24 mismatch")
                blocks.append(b)
    content = b"".join(packed(x)+b"\n" for x in blocks)
    seal = dict(code=sha(Path(__file__)), prior=PIN, job=digest(cfg), blocks=len(blocks),
                detector_requests=len(raw), cuts=CUTS, cap=CAP, policies=POLICIES, forms=FORMS,
                serialized_sha256=digest(content))
    publish(OUT/"predictions", {"pools.jsonl.gz": content, "lock.json": packed(seal)+b"\n"}, save)
    print("verified 560 official detector outputs and", len(blocks)*len(POLICIES),
          "additional image results", digest(content))
    return prior, blocks


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    freeze(cli.parse_args().save)
