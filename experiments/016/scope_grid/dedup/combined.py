"""Measure whether compacting R5 and arranging the remaining IDs together helps parent visibility."""
import argparse
from collections import Counter
from pathlib import Path
import sys

from make_graphs import (TRIALS, FRAME_IDS, HERE, ROOT, score, s, tsv, decode, require, register,
                         load_inputs, manifest, reduce)
from by_object import GROUPS

sys.path.insert(0, str(HERE.parent / "grouping"))
import register_groups as rg

DIR = HERE / "layout"
RULES = [(a, b) for a in rg.arrange.ORDERS for b in rg.arrange.EXTRAS]
KEY = ("registered", "same")


def plan(save=False):
    rg.plan()
    rows = [dict(**x, order=a, extra=b) for x in register() for a, b in RULES]
    require(len(rows) == len({tuple(x.values()) for x in rows}) == 5760, "bad plan")
    score.publish(DIR / "design.tsv", tsv(rows), save)
    return rows


def measure(groups, ids, mapping, parents, items):
    """Each child has one primary slot, which can select main and helper IDs only there."""
    where = {}
    helpers = 0
    for main, aux in groups:
        all_ids = set(main + aux)
        require(0 < len(main) <= 12 and len(aux) <= 3 and len(all_ids) == len(main)+len(aux)
                and all_ids <= ids and where.keys().isdisjoint(main), "invalid group")
        helpers += len(aux)
        for key in main:
            where[key] = all_ids
    require(where.keys() == ids and len(groups) == (len(ids)+11)//12, "missing candidates")
    require(len(set(mapping.values())) == len(mapping) and set(mapping.values()) <= ids, "bad assignment")
    both = {c for c, p in parents.items() if c in mapping and p in mapping}
    seen = {c for c in both if mapping[parents[c]] in where[mapping[c]]}
    chain = {c for c in seen if parents[c] in seen}
    counts = dict(images=1, main=len(ids), calls=len(groups), helpers=helpers,
                  edges=len(parents), items=len(items))
    detail = {}
    for name, keys in (("both", both), ("shown", seen), ("chain", chain)):
        counts[name] = len(keys)
        counts["item_"+name] = len(items & keys)
        detail[name] = sorted(keys)
    return dict(counts=counts, **detail)


def photo(t, key, src, pool, old, prior):
    nodes, sha = pool
    require(src["sha256"] == sha and src["incomplete"] == nodes["incomplete"], "different source")
    plans = {}
    for policy in reduce.POLICIES:
        expected = src["variants"][policy]["groups"]
        ids = {n for g in expected for n in g}
        keep = [n for n in nodes["nodes"] if n["id"] in ids]
        require(len(keep) == len(ids) and (policy != "raw" or len(ids) == len(nodes["nodes"])), "missing IDs")
        if policy == "raw":
            choices = {(a, b):prior[t.name, key, a, b] for a, b in RULES}
        else:
            choices = {(a, b):g for a, b, g in rg.arrange.layouts(keep, s, rg.parent_context.parent_hint)}
        require([main for main, _ in choices[KEY]] == expected and not any(aux for _, aux in choices[KEY])
                and list(choices) == RULES, "different original order")
        plans[policy] = ids, choices
    refs = score.references()[key]["nodes"]
    parents = {k:x["parent"] for k,x in refs.items() if x["relation"] == "inside" and x["parent"]}
    items = {k for k,x in refs.items() if GROUPS[x["category"]] == "item"}
    require(items <= parents.keys(), "unpaired item")
    rows = []
    for policy, (ids, choices) in plans.items():
        links = old[t.name, key, policy]["links"]["typed"]
        for (a, b), groups in choices.items():
            obj = measure(groups, ids, links["mapping"], parents, items)
            if (a, b) == KEY:
                require((obj["both"], obj["shown"]) == (links["both"], links["shown"]), "baseline drift")
            if not rows:
                base = set(obj["shown"])
            gain = set(obj["shown"]) - base
            loss = base - set(obj["shown"])
            obj["counts"].update(gain=len(gain), loss=len(loss), item_gain=len(gain & items),
                                 item_loss=len(loss & items))
            rows.append(dict(**t.parameters(), image=key, policy=policy, order=a, extra=b, **obj,
                             gain=sorted(gain), loss=sorted(loss), items=sorted(items),
                             groups=groups if policy != "raw" else None))
    return rows

def run(n, save=False):
    start = 0 if n == 10 else n-1
    design = plan()[480*start:480*n]
    folder = ROOT / str(n)
    gen, check = [s.read(folder / file) for file in ("generation.json", "proof.json")]
    require(check["source"] == s.sha(folder / "generation.json") and check["references"] == s.digest(score.references())
            and s.digest(GROUPS) == check["categories"] and check["code"] == s.sha(HERE / "evaluate.py")
            and gen["count"] == n*48 and gen == dict(**manifest(gen["sources"]), graphs=gen["graphs"], count=n*48),
            "unverified reduction")
    def index(path, stamp, fields, count):
        raw = path.read_bytes()
        require(s.digest(raw) == stamp, "hash mismatch")
        events = decode(raw)
        data = {tuple(x[k] for k in fields):x for x in events}
        require(len(data) == len(events) == count, "missing or duplicate records")
        return data
    sources = index(folder / "graphs.jsonl.gz", gen["graphs"], ("run","image"), 12*n)
    old = index(folder / "cases.jsonl.gz", check["files"]["cases.jsonl.gz"], ("run","image","policy"), 48*n)
    profiles = score.register()
    raw, files = {}, {}
    for t in TRIALS[2*start:2*n:2]:
        block = f"{t.model}-t{int(t.tiles)}-d{t.max_depth}"
        previous = rg.HERE / "reports" / block
        proof = s.read(previous / "proof.json")
        require(proof["block"] == block and proof["design"] == s.sha(rg.PLAN), "grouping drift")
        files[block] = s.sha(previous / "proof.json")
        source = index(previous / "groups.jsonl.gz", proof["hashes"]["groups.jsonl.gz"],
                       ("run","mode","image","order","extra"), 180)
        raw.update({(r,i,a,b):v["groups"] for (r,m,i,a,b),v in source.items() if m == "r5"})
    rows, totals = [], []
    for t in TRIALS[2*start:2*n]:
        records, pools, stamp = load_inputs(t, profiles)
        require(stamp == gen["sources"][t.name], "input drift")
        sums = {}
        for key in FRAME_IDS:
            src = sources[t.name,key]
            require(records[key]["pool_file"] == src["path"], "unexpected pool path")
            for row in photo(t, key, src, pools[key], old, raw):
                rows.append(row)
                tag = row["policy"], row["order"], row["extra"]
                sums.setdefault(tag, Counter()).update(row["counts"])
        for (policy,a,b), counts in sums.items():
            require((counts["images"],counts["items"],counts["edges"]) == (6,20,44), "missing relations")
            totals.append(dict(**t.parameters(),policy=policy,order=a,extra=b,**counts))
        print(t.name,len(rows),flush=True)
    require([{k:r[k] for k in design[0]} for r in rows] == design, "stage mismatch")
    output = {"cases.jsonl.gz":score.compressed(rows), "summary.tsv":tsv(totals)}
    proof = dict(stage=n, rows=len(rows), layouts=files, reduction=s.sha(folder / "proof.json"),
                 code=s.sha(Path(__file__)), plan=s.sha(DIR / "PLAN.md"), design=s.sha(DIR / "design.tsv"),
                 hashes={k:s.digest(v) for k,v in output.items()})
    output["proof.json"] = s.packed(proof)+b"\n"
    for k,v in output.items():
        score.publish(DIR / str(n) / k, v, save)
    print("verified",len(rows),len(totals),s.digest(proof))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("plan","10","11","12"))
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    if args.stage == "plan":
        print(len(plan(args.save)))
    else:
        run(int(args.stage), args.save)
