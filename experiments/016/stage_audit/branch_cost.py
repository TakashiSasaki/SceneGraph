"""Post-hoc cost and evidence from the proposal tree of C01. Never change a scored graph."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re

import replay as rp
from replay import Archive, EXP, HERE, digest, lines, packed, read, render, require, s, sha
import scoring


class Proposed(Archive):
    """Recheck only complete proposal checkpoints, independent of any later stage appends."""

    def __init__(self, model, preview):
        self.name = rp.run_name("render", model)
        self.folder = (EXP/"runs"/self.name).resolve()
        man = read(self.folder/"manifest.json")
        self.cfg = c = man["config"]
        self.fp = digest(c)
        require(man["run_id"] == self.name and man["config_sha256"] == self.fp
                and c["model"] == model and not c["mock"] and c["dataset"] == "render3d"
                and c["max_depth"] == 2 and not c["tiles"] and c["modes"] == list(s.MODES),
                "wrong proposal configuration")
        scripts = set(s.SCRIPTS) | {rp.WRAPPER}
        require({x.name:sha(x) for x in scripts} == c["code"], "recipe changed")
        for path in scripts:
            require(sha(self.folder/"recipe"/path.name) == c["code"][path.name], "changed original code")
        self.sources = {f["id"]:f for f in c["sources"]}
        require(len(c["sources"]) == 6 and list(self.sources) == [f"r22_{i:08d}" for i in range(6)],
                "wrong cohort")
        self.tasks = {}
        for seq, t in enumerate(self.prefix("tasks"), 1):
            require(t["event_seq"] == seq and t["config_sha256"] == self.fp, "task journal")
            self.tasks[t["task_id"]] = t
        complete = [i for i in self.sources if self.tasks.get("proposed/"+i, {}).get("outcome") == "ok"]
        require(complete and complete == list(self.sources)[:len(complete)], "no complete proposal prefix")
        if not preview:
            require(len(complete) == 6 and [e["event"] for e in self.prefix("checks")
                    if e["stage"] == "propose"][-1:] == ["end"], "finish propose first")
        self.complete = complete
        self.ends = {r["attempt_id"]:r for r in self.prefix("attempts") if r["event"] == "end"}
        self.art = {r["artifact_id"]:r for r in self.prefix("artifacts")}
        self.verified = {}

    def prefix(self, key):
        with (self.folder/(key+".jsonl")).open("rb") as fh:
            for line in fh:
                if not line.endswith(b"\n"):
                    break
                r = json.loads(line)
                require(r["run_id"] == self.name, "foreign journal")
                yield r


def repeated(text):
    """A repeated four-word sequence is counted within the unfinished value only."""
    tokens = re.findall(r"[a-z]+|[0-9]+", text.casefold())
    grams = Counter(tuple(tokens[i:i+4]) for i in range(len(tokens)-3))
    return max(grams.values(), default=0)


def stopped(text):
    unknown = dict(open_key=None, occurrence=None, chars=None, most_common_four=None)
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        if not e.msg.startswith("Unterminated string"):
            return unknown
        prefix = text[:e.pos]
        prop = re.search(r'"([a-zA-Z_]+)"\s*:\s*$', prefix)
        if prop is None:
            return unknown
        key = prop[1]
        value = text[e.pos+1:]
        return dict(open_key=key, occurrence=len(re.findall('"'+key+r'"\s*:', prefix)),
                    chars=len(value), most_common_four=repeated(value))
    return unknown


def calls(arc, events):
    rows = []
    for e in events:
        if e["stage"] != "objects":
            continue
        tid = e["task"]
        req, out, _, _ = arc.evidence(tid)
        _, path, image = tid.split("/")
        depth = path.count(".")
        term = e["outcome"]
        reason = "truncated" if term == "truncated" else "cap" if e["hit_limit"] else None
        row = dict(image=image, task=tid, attempt=e["attempt"], evidence=e["source_ref"],
                   input_sha256=e["input_sha256"], rect=e["rect"], depth=depth,
                   parent="objects/"+path.rsplit(".",1)[0]+"/"+image if depth else None,
                   state=term, limited=reason, items=e["items"], tokens=e["tokens"], seconds=e["seconds"],
                   max_tokens=req["settings"]["max_tokens"], root="objects/"+path.split(".")[0]+"/"+image)
        if term == "truncated":
            require("items" not in out and out["finish_reason"] != "stop", "incomplete input leaked")
            row.update(stopped(out["text"]))
        rows.append(row)
    return rows


def inspect_tree(rows):
    by_id = {r["task"]:r for r in rows}
    require(len(by_id) == len(rows), "duplicate request")
    children = Counter(r["parent"] for r in rows)
    for r in rows:
        key = r["task"]
        if r["parent"]:
            parent = by_id[r["parent"]]
            require(parent["limited"] and r["depth"] == parent["depth"]+1, "unexplained child")
        split = r["limited"] and r["depth"] < 2 and s.tiles(r["rect"])
        require(children[key] == (4 if split else 0), "wrong descendants")
        r["split"] = bool(split)
        r["unresolved"] = bool((r["limited"] or r["state"] != "ok") and not split)
    roots = []
    for head in (r for r in rows if r["depth"] == 0):
        below = [r for r in rows if r["root"] == head["task"] and r["depth"] > 0]
        roots.append(dict(image=head["image"], root=head["task"], state=head["state"],
                          items=head["items"], trigger=head["limited"], children=len(below),
                          seconds=sum(r["seconds"] for r in below),
                          child_items=sum(r["items"] for r in below),
                          failed_leaves=sum(r["unresolved"] for r in below)))
    return roots


def totals(rows):
    stops = [r for r in rows if r["state"] == "truncated"]
    return dict(calls=len(rows), outcomes=Counter(r["state"] for r in rows),
                limited=Counter(r["limited"] for r in rows if r["limited"]),
                unresolved=sum(r["unresolved"] for r in rows),
                seconds=round(sum(r["seconds"] for r in rows),3),
                truncated_seconds=round(sum(r["seconds"] for r in stops),3),
                tokens=sum(r["tokens"] or 0 for r in rows),
                cap_reached=sum(r["tokens"] == r["max_tokens"] for r in stops),
                first_label=sum(r["open_key"] == "label" and r["occurrence"] == 1 for r in stops),
                repeated_10=sum((r["most_common_four"] or 0) >= 10 for r in stops),
                unfinished=Counter(r["open_key"] or "unknown" for r in stops))

def view(unit, label, nodes):
    truth = {k:g for k,g in unit["objects"].items() if g["pixels"]}
    pairs = scoring.assignment(nodes, list(truth.values()))
    matched = []
    for k, n in sorted(pairs.items()):
        g = truth[k]
        matched.append(dict(target=k, origin=n["origin"], candidate=n["id"], label=n["label"],
                            category=g["category"], iou=scoring.iou(n["bbox"],g["bbox"]),
                            kind_ok=scoring.LABELS.get(scoring.norm(n["label"])) == g["category"],
                            code_ok=bool(g["code"] and scoring.norm(n.get("text")) == scoring.norm(g["code"]))))
    return dict(image=unit["meta"]["id"], level=label, proposals=len(nodes), visible=len(truth),
                positions=len(pairs), names=sum(v["kind_ok"] for v in matched),
                codes=sum(v["code_ok"] for v in matched), matches=matched, misses=sorted(set(truth)-set(pairs)))


def positions(arc, unit, events, rows):
    ident = unit["meta"]["id"]
    require(arc.sources[ident] == unit["source"], "wrong image for mask")
    areas = arc.evidence("areas/"+ident)[1]
    saved = arc.evidence("r1-pool/"+ident)[1]
    unresolved = [r["task"] for r in rows if r["unresolved"]]
    require([e["task"] for e in saved["incomplete"]] ==
            [e["task"] for e in areas["incomplete"]] + unresolved, "wrong incomplete leaves")
    zones = [(e["task"], arc.evidence(e["task"])[1]["items"]) for e in events
             if e["stage"] == "zones" and e["outcome"] == "ok"]
    views = []
    for max_depth in (-1,0,1,2):
        parts = [(r["task"],arc.evidence(r["task"])[1]["items"]) for r in rows
                 if r["depth"] <= max_depth and r["state"] == "ok"]
        current = s.merge_candidates(zones + parts)
        if max_depth == 2:
            require(all(saved[k] == v for k,v in current.items()), "stored merge does not match")
        name = "zones" if max_depth < 0 else "depth"+str(max_depth)
        v = view(unit, name, current["nodes"])
        v.update(full_pool_incomplete=bool(saved["incomplete"]), mask=unit["mask_sha256"])
        views.append(v)
    return views


def rollup(views, level):
    v = [r for r in views if r["level"] == level]
    fields = ("visible","proposals","positions","names","codes")
    return {k:sum(z[k] for z in v) for k in fields}


def calculate(model, preview):
    arc = Proposed(model, preview)
    ledger = rp.Ledger(arc)
    frames, specs = render.catalog()
    all_rows, roots, views = [], [], []
    for ident in arc.complete:
        unit = render.sample(frames[ident], specs[ident])
        before = len(ledger.events)
        ledger.frame = rp.Replay(ledger, arc.cfg, arc.sources[ident], arc.raw(ident))
        ledger.frame.propose()
        events = ledger.events[before:]
        rows = calls(arc, events)
        roots.extend(inspect_tree(rows))
        all_rows.extend(rows)
        views.extend(positions(arc, unit, events, rows))
    eligible = [r for r in roots if r["state"] == "truncated"]
    summary = dict(all=totals(all_rows), by_depth=[totals([r for r in all_rows if r["depth"] == d])
                   for d in range(3)], completed=len(arc.complete),
                   roots_truncated=len(eligible), nonempty_descendants=sum(r["child_items"]>0 for r in eligible),
                   unresolved_subtrees=sum(r["failed_leaves"]>0 for r in eligible),
                   full_pool_incomplete=sum(v["full_pool_incomplete"] for v in views if v["level"]=="depth2"),
                   visibility={k:rollup(views, k) for k in ("zones","depth0","depth1","depth2")})
    if preview:
        print(json.dumps(summary, ensure_ascii=False))
        return
    require(summary["visibility"]["depth2"]["visible"] == 72, "changed target population")
    data = {key+".jsonl.gz":gzip.compress(lines(items),mtime=0)
            for key,items in (("requests",all_rows),("roots",roots),("visibility",views))}
    pin = dict(run=arc.name, manifest=arc.fp, source=digest(ledger.events), results=summary,
               inputs={p.relative_to(EXP).as_posix():sha(p) for p in
                       (Path(__file__), Path(rp.__file__), EXP/"local_compare/records.py",
                        EXP/"render3d_eval/scoring.py", EXP/"render3d_eval/reference.py")},
               files={k:digest(v) for k,v in data.items()})
    data["receipt.json"] = packed(pin)+b"\n"
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", choices=["Q","G"])
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--preview", action="store_true")
    group.add_argument("--save", action="store_true")
    args = cli.parse_args()
    data = calculate(args.model, args.preview)
    if args.preview:
        return
    out = HERE/"reports"/("branch-"+args.model)
    if args.save:
        out.mkdir(exist_ok=True, parents=True)
    for key, content in data.items():
        f = out/key
        if args.save and not f.exists():
            with f.open("xb") as stream:
                stream.write(content)
        require(f.read_bytes() == content, "different recomputation " + key)
    print(args.model, sha(out/"receipt.json"))


if __name__ == "__main__":
    main()
