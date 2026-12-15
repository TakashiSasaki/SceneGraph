"""Pre-score replay. Read no ground truth, only prior receipts, detection artifacts and inputs."""
import argparse
import gzip
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import group as g
from group import matching as m, packed, sha, digest, read

PREV = HERE.parent / "reports"
REPORTS = HERE / "reports"
PLAN = "5b0a9e96aec48d8cad45d900f0b02551a82f968aea1314bb75ff37de561a3b1c"
PREV_PIN = "467c45ec17e562c1eaed1b5a6318b219d823e8773409f9537aa6aa29654977f2"
SOURCE = {"S": "fixed", "B": "two", "F": "five", "T": "ten"}
USED = {**{x: x for x in SOURCE}, "S-B": "SB", "S-F": "SF", "S-T": "ST", "S-any": "SBFT",
        "B+S": "BS", "T+S": "TS", "S+T": "ST", "B+S-FT": "BSFT", "T+S-BF": "TSBF", "guard+T": "SBFT"}
CAP = 24


def check(ok, error):
    if not ok:
        raise ValueError(error)


def store(folder, outputs, save):
    check(folder.resolve() == folder, "redirected destination")
    if save and not folder.exists():
        folder.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=folder.parent) as d:
            stage = Path(d)/"report"
            stage.mkdir()
            for name, content in outputs.items():
                (stage/name).write_bytes(gzip.compress(content, mtime=0) if name.endswith(".gz") else content)
            stage.rename(folder)
    check(folder.is_dir() and {p.name for p in folder.iterdir()} == outputs.keys(), "report inventory changed")
    for name, content in outputs.items():
        data = (folder/name).read_bytes()
        check((gzip.decompress(data) if name.endswith(".gz") else data) == content, "report mismatch " + name)


def upstream():
    check(sha(HERE/"PLAN.md") == PLAN and sha(PREV/"receipt.json") == PREV_PIN, "plan or receipt changed")
    batch = read(PREV/"receipt.json")
    check(sha(g.PRIOR/"receipt.json") == batch["prior"], "single result changed")
    return batch


def replay():
    """Audit both prior archives against imagery, prompts, raw tensors and hashes, without re-running models."""
    import torch
    torch.set_num_threads(1)
    lock = upstream()
    prev, cfg, jobs = g.config()
    check(digest(cfg) == lock["cfg"] and len(cfg["sources"]) == 56, "batch configuration changed")
    one, _, log = g.re.audit(g.b.FOLDER, prev, g.b.registration(prev, False), False)
    many, _, extra = g.re.audit(g.RUN, cfg, jobs, False)
    check(len(one) == len(log) == 1120 and len(many) == len(extra) == 1008, "incomplete archives")
    for records, folder in [(log, g.PRIOR), (extra, PREV)]:
        path = folder/"attempts.jsonl.gz"
        check(sha(path) == read(folder/"receipt.json")["files"][path.name]
              and gzip.decompress(path.read_bytes()) == gzip.decompress(g.re.compress(records)), "attempt drift")
    path = PREV/"records.jsonl.gz"
    check(sha(path) == lock["files"][path.name], "records changed")
    archive = {}
    with gzip.open(path, "rb") as stream:
        for line in stream:
            r = json.loads(line)
            i, k = r.pop("id"), r.pop("method")
            check(k not in archive.setdefault(i, {}), "duplicate image-method")
            archive[i][k] = r
    check(len(archive) == 56 and all(len(rows) == 12 for rows in archive.values()), "incomplete prior")
    selected = {}
    for row in cfg["sources"]:
        i = row["id"]
        selected[i] = {}
        for name, k in SOURCE.items():
            r = g.one(row, "bare", k, one, many)
            check(r["status"] == "ok" and r == archive[i]["bare-"+k], "different candidate list " + i + k)
            selected[i][name] = r
    return archive, selected


def tagged(name, block):
    trace = {x["id"]: x for x in block["trace"] if "id" in x}
    out = []
    check(block["status"] == "ok" and len(block["nodes"]) <= CAP, "invalid source")
    for node in block["nodes"]:
        src = trace[node["id"]]
        check(all(src[k] == v for k, v in node.items()) and src["rank"] <= CAP, "lost provenance")
        request_index, original = src["source"]
        out.append(dict(node, uid=name+"/"+node["id"], origin=name, raw_index=original,
                        request=block["requests"][request_index]))
    check(len(out) == len({n["uid"] for n in out}), "duplicate source id")
    return out


def overlap(a, b):
    return m.overlap(m.coords(a), m.coords(b))


def confirmations(single, other):
    links, _ = m.matches(single, other)
    return {single[j]["uid"]: dict(uid=other[k]["uid"], iou=v) for j, (k, v) in links[.5].items()}


def guard(single, evidence, tens):
    """Return reason for each tentative removal. Absence of support alone never removes a node."""
    reasons = {}
    for u in single:
        if evidence[u["uid"]]:
            continue
        hits = [(overlap(u, v), v["uid"]) for v in tens if v["label"] != u["label"] and overlap(u, v) >= .80]
        if hits:
            iou, owner = max(hits)
            reasons[u["uid"]] = dict(iou=iou, uid=owner)
    return reasons


def add(prior, extras, cap=CAP):
    check(len(prior) <= cap, "primary over cap")
    out, trace = list(prior), {}
    for x in extras:
        if len(out) >= cap:
            trace[x["uid"]] = dict(action="at_cap")
            continue
        rivals = [(overlap(x, y), y["uid"]) for y in out if y["label"] == x["label"]]
        iou, rival = max(rivals, default=(0, None))
        if iou >= .50:
            trace[x["uid"]] = dict(action="duplicate", uid=rival, iou=iou)
        else:
            trace[x["uid"]] = dict(action="admit")
            out.append(x)
    return out, trace


def combine(i, inputs):
    base = {name: tagged(name, r) for name, r in inputs.items()}
    single, two, ten = base["S"], base["B"], base["T"]
    linked = {x["uid"]: {} for x in single}
    for k in "BFT":
        for uid, hit in confirmations(single, base[k]).items():
            linked[uid][k] = hit

    def verified(names):
        return [x for x in single if set(names) & linked[x["uid"]].keys()]

    proposal = dict(base)
    for k in "BFT":
        proposal["S-"+k] = verified(k)
    proposal["S-any"] = verified("BFT")
    veto = guard(single, linked, ten)
    guarded = [x for x in single if x["uid"] not in veto]
    additions = {}
    for k, first, extra in [("B+S", two, single), ("T+S", ten, single), ("S+T", single, ten),
                            ("B+S-FT", two, verified("FT")), ("T+S-BF", ten, verified("BF")),
                            ("guard+T", guarded, ten)]:
        proposal[k], additions[k] = add(first, extra)
    check(proposal.keys() == USED.keys(), "wrong conditions")
    selected = {k: [x["uid"] for x in nodes] for k, nodes in proposal.items()}
    check(all(len(row) == len(set(row)) <= CAP for row in selected.values()), "wrong node count")
    return dict(id=i, bank={x["uid"]: x for group in base.values() for x in group},
                links=linked, guarded_out=veto, additions=additions, selected=selected,
                before_add=[x["uid"] for x in guarded])


def candidates(row, k):
    # Keep original IDs of unmodified controls. A merged list receives rank IDs and retains source IDs.
    nodes = [dict(row["bank"][uid]) for uid in row["selected"][k]]
    if k not in SOURCE:
        for j, x in enumerate(nodes, 1):
            x["id"] = "n"+str(j)
    return dict(status="ok", nodes=nodes)


def freeze(save=False):
    original, data = replay()
    snapshots = [combine(i, x) for i, x in data.items()]
    content = b"".join(packed(x)+b"\n" for x in snapshots)
    seal = dict(plan=PLAN, code=sha(Path(__file__)), prior=PREV_PIN, uses=USED,
                sha256=digest(content), images=len(snapshots), extra_rules=len(USED)-len(SOURCE))
    store(REPORTS/"predictions", {"ledger.jsonl.gz": content, "lock.json": packed(seal)+b"\n"}, save)
    print("verified 224 prior candidate lists and 10 post-hoc combinations", digest(content))
    return original, snapshots


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    freeze(parser.parse_args().save)
