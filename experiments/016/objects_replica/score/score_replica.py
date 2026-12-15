"""CPU-only scoring of the preselected eight conditions. No model loading, queue or writes upstream."""
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1]/"objects_transfer"/"batches"/"consensus"
MEDIA, RECORD = HERE.parent/"media", HERE.parent/"record"
OUT = HERE/"reports"
sys.path.insert(0, str(OLD))
import consensus as c
from consensus import g, m, digest, sha, check, packed, store, read
import assess as a

PLAN = "ed287086714f2a1e5d7b5f002f35d5393db79b2cc3c68da4ef82ad8e4520045e"
CFG = "7df05719d6a3dc1cf231f87c32b176854d4d1a0b4fb64abe19a7d9d6fec2bb05"
PIN = {
    HERE/"PLAN.md": PLAN,
    HERE/"media_lock.json": "a5422fb93ad88654b0c61dbd28866fe847efc2bfa54794f6bb3aa41e6f4edfad",
    OLD/"consensus.py": "2f50f26648d01b5558142e1598a02f58fd17623b2df7a4ed5745b14dd95114be",
    OLD/"reports/scores/receipt.json": "acb8f53e007ab90406c437b6a88c62de9d797c37c5c5677d20c3a48f21907a71",
    OLD/"reports/predictions/lock.json": "f76418ffcd043fa77600fae5a07014420a50d2d6452cc5494b5250132a7beeea",
    OLD/"assess.py": "14dea0f4ae73fc939556cb521d4c84b43ad4c0514d6107a44ea8ba8c83407688",
    OLD.parent/"group.py": "d2cb3245ce0265a3b1891be1fbbfce7db206a26da362df1fb0dc3b836ecd0c3e",
    OLD.parents[1]/"matching.py": "5ea2ed339dde4da8d4b5d96ca343713a10e7968d0eb50844d81842a330399eb7",
    g.b.INPUT: "cb8dacbb8f966c1c68c20b27fae42c08a39e32faf3d65cfca76c58f0a5b77924",
}
USED = {k: c.USED[k] for k in ("S", "S+T", "guard+T", "B", "F", "T", "S-any")}
USED["guard"] = "SBFT"
COST = {"S": 10, "B": 5, "F": 2, "T": 1}
BASE = {"bare-"+v for v in c.SOURCE.values()}


def pins():
    for file, expected in PIN.items():
        check(sha(file) == expected, "reference or plan changed "+str(file))
    check((c.HERE, g.HERE, Path(m.__file__).resolve(), Path(a.__file__).resolve()) ==
          (OLD, OLD.parent, OLD.parents[1]/"matching.py", OLD/"assess.py"), "unexpected module")
    c.upstream()


def unique(rows, category):
    result = {r["id"]: r for r in rows}
    check(result and len(result) == len(rows), "missing or duplicate "+category)
    return result


def cohort(images, old):
    current = unique(images, "image")
    hashes = {r["sha256"] for r in images}
    check(len(hashes) == len(images), "duplicate image SHA")
    check(not current.keys() & {r["id"] for r in old}
          and not hashes & {r["sha256"] for r in old}, "overlap with original 56")
    return current


def project(rows, archive, prior=None):
    """Rebuild from the four saved methods. No evaluation metadata is used here."""
    check(rows and rows.keys() == archive.keys(), "incomplete/wrong archive")
    results = {}
    for i, im in rows.items():
        check(set(archive[i]) == BASE, "expected four records for "+i)
        blocks = {}
        for k, name in c.SOURCE.items():
            r = archive[i]["bare-"+name]
            ids = [g.b.tid("bare", i, j) if k == "S" else g.ident("bare", name, im, j)
                   for j in range(COST[k])]
            check(r["status"] == "ok" and r["requests"] == ids, "failed or wrong requests "+i+" "+name)
            blocks[k] = r
        item = c.combine(i, blocks)
        if prior is not None:
            check(item == prior[i], "selection or decision trail changed "+i)
        selected = {k: item["before_add"] if k == "guard" else item["selected"][k] for k in USED}
        additions = {k: item["additions"][k] for k in ("S+T", "guard+T")}
        results[i] = dict(item, selected=selected, additions=additions)
    return results


def pairings(arms):
    check(set(arms) == USED.keys(), "conditions changed")
    return [("single", "S", k) for k in USED if k != "S"] + [
        ("addition", "S+T", "guard+T"), ("addition", "guard", "guard+T")]


def primary(pred, refs, snapshots, tables):
    totals = {(r["condition"], r["iou"]): r for r in a.parsed(tables["summary.tsv"]) if r["scope"] == "all"}
    pairs = {(r["base"], r["test"]): r for r in a.parsed(tables["pairs.tsv"])
             if r["scope"] == "all" and r["iou"] == "0.50"}
    denom = {k: sum(len(ref[k]) for ref in refs.values()) for k in ("present", "absent", "unknown")}
    summary = []
    for k, uses in USED.items():
        t = totals[k, "0.50"]
        p = pairs.get(("S", k), {})
        n = Counter()
        for i, x in snapshots.items():
            nodes = pred[i][k]["nodes"]
            n["unknown_emitted"] += len({v["label"] for v in nodes} & set(refs[i]["unknown"]))
            n["supported"] += sum(bool(x["links"][v["uid"]]) for v in nodes if v["origin"] == "S")
            if k in ("guard+T", "guard"):
                n["guard_rejections"] += len(x["guarded_out"])
            if k in ("guard+T", "guard", "S-any"):
                n["lost_nodes"] += len(set(x["selected"]["S"]) - set(x["selected"][k]))
            n.update(v["action"] for v in x["additions"].get(k, {}).values())
        summary.append(dict(method=k, requests_per_image=sum(COST[j] for j in uses),
            **{f: int(t[f]) for f in ("images", "predictions", "positive_images", "boxes", "matched",
                                      "complete", "absent_pairs", "absent_emitted", "absent_boxes")},
            matched30=int(totals[k, "0.30"]["matched"]), matched70=int(totals[k, "0.70"]["matched"]),
            present_pairs=denom["present"], unknown_pairs=denom["unknown"], unknown_emitted=n["unknown_emitted"],
            **{j: int(p.get(j, 0)) for j in ("gain", "loss", "new_absent", "cleared_absent",
                                             "complete_gain", "complete_loss")},
            excluded_single=n["lost_nodes"], added=n["admit"], skipped_duplicate=n["duplicate"],
            at_cap=n["at_cap"], guard_rejections=n["guard_rejections"],
            single_nodes_supported_in_any_batch=n["supported"]))
    by_method = {row["method"]: row for row in summary}
    base, plus, guarded = [by_method[k] for k in ("S", "S+T", "guard+T")]
    for row in summary:
        for field, gain, loss in [("matched", "gain", "loss"), ("complete", "complete_gain", "complete_loss"),
                                  ("absent_emitted", "new_absent", "cleared_absent")]:
            check(row[field]-base[field] == row[gain]-row[loss], "inconsistent change "+field)
        check(row["absent_pairs"] == denom["absent"], "incorrect absence denominator")
    evaluable = bool(base["boxes"] and base["absent_pairs"])
    criteria = dict(evaluable=evaluable,
        S_plus_T=(plus["matched"] > base["matched"] and not plus["loss"]
                  and plus["absent_emitted"] <= base["absent_emitted"]) if evaluable else None,
        guard_plus_T=(guarded["matched"] >= base["matched"]
                      and guarded["absent_emitted"] < base["absent_emitted"]) if evaluable else None,
        guard_keeps_every_S_match=not guarded["loss"] if base["matched"] else None)
    return summary, criteria


def inspect_guard(pred, refs, snapshots):
    """Individual changes when applying the veto before the same T additions."""
    fields = "id gt label change source_uid iou reason request raw_index".split()
    rows = []
    for i in sorted(refs):
        x, boxes = snapshots[i], refs[i]["boxes"]
        links = {}
        for k in ("S+T", "guard+T"):
            nodes = pred[i][k]["nodes"]
            matches = m.matches(boxes, nodes)[0][.5]
            links[k] = {j: (nodes[z], iou) for j, (z, iou) in matches.items()}
        for j in sorted(links["S+T"].keys() ^ links["guard+T"].keys()):
            gain = j in links["guard+T"]
            node, overlap = links["guard+T" if gain else "S+T"][j]
            uid = node["uid"]
            other = "S+T" if gain else "guard+T"
            if uid in x["selected"][other]:
                reason = "reassigned"
            elif uid in x["guarded_out"]:
                reason = "veto"
            else:
                reason = x["additions"][other][uid]["action"]
            rows.append(dict(id=i, gt=j+1, label=boxes[j]["label"], change="gain" if gain else "loss",
                             source_uid=uid, iou=overlap, reason=reason, request=node["request"],
                             raw_index=node["raw_index"]))
    return m.encode(rows, fields)


def evaluate(snapshots, annotations):
    refs = unique(annotations, "annotation")
    check(all(Counter(k for field in ("present", "absent", "unknown") for k in ref[field]) == Counter(m.LABELS)
              for ref in refs.values()), "incorrect annotation partition")
    pred = {i: {k: c.candidates(x, k) for k in USED} for i, x in snapshots.items()}
    check(all(i == x["id"] and x["selected"].keys() == USED.keys() for i, x in snapshots.items()),
          "prediction key mismatch")
    with patch.object(m, "comparisons", pairings):
        tables = m.tables(pred, refs)
    summary, decisions = primary(pred, refs, snapshots, tables)
    with patch.object(a, "USED", USED):
        changes = list(a.paired_evidence(pred, refs))
    check(len(changes) == sum(r["gain"]+r["loss"] for r in summary), "incorrect change count")
    fields = "method id gt label change uid gold bbox iou request raw_index".split()
    files = {k if k.endswith(".gz") else k+".gz": gzip.decompress(v) if k.endswith(".gz") else v
             for k, v in tables.items()}
    files.update({"main.tsv": m.encode(summary), "criteria.json": packed(decisions)+b"\n",
                  "changes.tsv": m.encode(changes, fields), "guard_vs_plus.tsv": inspect_guard(pred, refs, snapshots)})
    return files


def compare_prior(files):
    """Compare common columns on all overlapping methods and every recorded row."""
    folder = OLD/"reports"/"scores"
    hashes = read(folder/"receipt.json")["hashes"]
    counts = {}
    for name, expected in hashes.items():
        raw = (folder/name).read_bytes()
        content = gzip.decompress(raw) if name.endswith(".gz") else raw
        check(digest(content) == expected, "old score changed "+name)
        rows = a.parsed(content)
        if name == "guard.tsv":
            # The prior study recorded the guard-only control as two per-image transitions.
            other = []
            for r in a.parsed(files["paired_images.tsv.gz"]):
                if r["iou"] == "0.50" and r["test"] == "guard":
                    other.append(dict(stage="veto", **r))
                if r["iou"] == "0.50" and r["base"] == "guard":
                    other.append(dict(stage="addition", **r))
        else:
            other = a.parsed(files[name])
            labels = set(USED) - {"guard"}

            def shared(r):
                if "base" in r:
                    return (r["comparison"], r["base"], r["test"]) in pairings(USED) and "guard" not in (r["base"], r["test"])
                return r.get("condition", r.get("method")) in labels

            rows, other = [[r for r in dataset if shared(r)] for dataset in (rows, other)]
        columns = list(rows[0])

        def as_counter(data):
            return Counter(tuple(r[k] for k in columns) for r in data)

        check(as_counter(rows) == as_counter(other), "old scoring drift in "+name)
        counts[name] = len(rows)
    return counts


def sealed_files(files):
    return {k: digest(v) for k, v in files.items()}


def reference(save=False, raw=False):
    pins()
    if raw:
        c.freeze(False)  # Also audit the original request logs and saved outputs.
    lock = c.upstream()
    path = c.PREV/"records.jsonl.gz"
    check(sha(path) == lock["files"][path.name], "original candidate file drift")
    archive = {}
    with gzip.open(path, "rb") as stream:
        for row in map(json.loads, stream):
            i, k = row.pop("id"), row.pop("method")
            if k in BASE:
                check(k not in archive.setdefault(i, {}), "duplicate candidates")
                archive[i][k] = row
    original = gzip.decompress((c.REPORTS/"predictions/ledger.jsonl.gz").read_bytes())
    check(read(c.REPORTS/"predictions/lock.json")["sha256"] == digest(original), "old ledger drift")
    prior = unique(list(map(json.loads, original.splitlines())), "prior ledger")
    rows = unique(list(g.stream_rows(g.b.INPUT)), "prior input")
    check(len(rows) == 56 and rows.keys() == prior.keys(), "original cohort changed")
    snapshots = project(rows, archive, prior)
    check(sha(g.re.TRUTH) == lock["truth"], "old truth drift")
    files = evaluate(snapshots, list(g.stream_rows(g.re.TRUTH)))
    receipt = dict(plan=PLAN, script=sha(Path(__file__)), prior=sha(c.REPORTS/"scores/receipt.json"),
                   candidates=sha(path), images=len(rows), input_records=sum(map(len, archive.values())),
                   original_ledger=digest(original), projected=digest(snapshots),
                   compared=compare_prior(files), computed=sealed_files(files))
    store(OUT/"reference", {"receipt.json": packed(receipt)+b"\n", "main.tsv": files["main.tsv"],
                            "criteria.json": files["criteria.json"]}, save)
    print("verified reference", receipt["compared"], digest(receipt), flush=True)
    return receipt


def locked_rows(name, lock):
    data = (MEDIA/name).read_bytes()
    check(digest(data) == lock[name], "changed replica media "+name)
    return list(map(json.loads, data.splitlines()))


def freeze(manifest, archive, receipt, original, save):
    check(receipt["images"] == len(manifest) and receipt["calls"] == len(manifest)*sum(COST.values())
          and receipt["outputs"] == len(manifest)*len(BASE), "wrong record totals")
    snapshots = project(manifest, archive)
    data = b"".join(packed(r)+b"\n" for r in snapshots.values())
    seal = dict(plan=PLAN, script=sha(Path(__file__)), reference=digest(original), method=USED,
                images=len(manifest), source=receipt["source"], records=digest(receipt), ledger=digest(data))
    store(OUT/"predictions", {"lock.json": packed(seal)+b"\n", "ledger.jsonl.gz": data}, save)
    print("verified replica predictions", len(manifest), digest(data), flush=True)
    return snapshots, seal


def score(save=False):
    prior = reference()
    manifest = read(HERE/"media_lock.json")
    check(manifest["plan"] == PLAN, "wrong media plan")
    images = locked_rows("images.jsonl", manifest)
    current = cohort(images, list(g.stream_rows(g.b.INPUT)))
    sys.path.insert(0, str(RECORD))
    import replica
    check(replica.HERE == RECORD and replica.g is g, "wrong replica verifier")
    archive, receipt = replica.verify()
    check(receipt["source"] == manifest["images.jsonl"] and receipt["cfg"] == CFG
          and receipt == read(RECORD/"reports/receipt.json"),
          "wrong image receipt")
    snapshots, seal = freeze(current, archive, receipt, prior, save)

    # The replica verification above reads the image list and detector data only.
    check(sha(MEDIA/"candidate_order.json") == manifest["candidate_order.json"], "changed sampling plan")
    check(sha(MEDIA/"evaluation.jsonl") == manifest["evaluation.jsonl"], "changed evaluation data")
    subprocess.run([sys.executable, "-B", str(MEDIA/"verify.py")], check=True)
    refs = locked_rows("evaluation.jsonl", manifest)
    check([r["id"] for r in refs] == list(current), "labels reordered")
    files = evaluate(snapshots, refs)
    result = dict(lock=digest(seal), media=manifest, hashes=sealed_files(files))
    files["receipt.json"] = packed(result)+b"\n"
    store(OUT/"scores", files, save)
    print("verified replica", digest(result), flush=True)
    print(files["main.tsv"].decode(), files["criteria.json"].decode())


if __name__ == "__main__":
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("reference", "score"))
    cli.add_argument("--save", action="store_true", help="create missing reports only, never overwrite")
    args = cli.parse_args()
    if args.stage == "reference":
        reference(args.save, raw=True)
    else:
        score(args.save)
