"""Check repeated direct object descriptions, including different IDs at the same coordinates."""
import argparse
from collections import Counter, defaultdict
import itertools
import json
from pathlib import Path

import generation_limits as gl
from generation_limits import audit, check, ev, td, tsv, unique, write_or_verify

FIELDS = {"bbox", "kind", "label", "color", "text", "id"}
ROOT = gl.HERE
EXAMPLES = ("freiburg3_long_office_household_00000448", "freiburg3_long_office_household_00001020",
            "freiburg1_desk2_00000180", "freiburg1_desk_00000300")


def node_stats(nodes):
    """Within one response. No coordinate tolerance, case folding or fuzzy string matching."""
    keys, locs, group = [], [], {}
    for node in nodes:
        check(set(node) == FIELDS and isinstance(node["bbox"], list) and len(node["bbox"]) == 4
              and all(type(c) is int for c in node["bbox"]), "unexpected direct object")
        point = tuple(node["bbox"])
        locs.append(point)
        key = (point, node["kind"], node["label"], node["color"], node["text"])
        group.setdefault(key, []).append(node["id"])
        keys.append(key)
    counts = Counter(keys)
    runs = [len(list(rows)) for _, rows in itertools.groupby(keys)]
    same = max((len(set(values)) for values in group.values()), default=0)
    return dict(complete=len(keys), ids=len({n["id"] for n in nodes}), boxes=len(set(locs)),
                distinct=len(counts), repeated=len(keys)-len(counts),
                most=max(counts.values(), default=0), max_ids=same,
                longest=max(runs, default=0), last=runs[-1] if runs else 0)


def sources(n):
    prior = td.di.HERE/"calls.tsv.gz"
    seen = set()
    for v in td.rows(prior):
        if v["output"] == "graph" and v["first"] == "1":
            check(v["condition"] in ("R1-Q", "R1-G") and (v["model"], v["source"]) not in seen,
                  "wrong reference choice")
            seen.add((v["model"], v["source"]))
            yield "prior-"+v["model"], v, 0
    check(len(seen) == 1510 and len({sha for _, sha in seen}) == 755, "reference coverage")
    count = Counter()
    for v in td.rows(td.BASE/"Q"/f"through-{n}"/"calls.tsv.gz"):
        if v["condition"] == "R1-Q":
            old = ("Q", v["source"]) in seen
            check(old == (v["old_attempt"] != "-"), "pilot mismatch")
            count[v["clip"]] += 1
            yield v["clip"], v, int(old)
    check(count == {k:td.CLIPS[k] for k in td.indices(n)}, "TUM coverage")


def inspect(n, validate=False):
    groups = defaultdict(list)
    for src, item, old in sources(n):
        groups[item["raw_file"]].append((src, item, old))
    cases = {}
    rows = []
    for rel, items in sorted(groups.items()):
        path = (audit.ROOT/rel).resolve()
        check(path.name == "responses.jsonl.gz" and path.is_relative_to(td.di.BASE), "untrusted file")
        tasks, records = ev.block(path.parent, validate)
        raw, by = unique(records, "attempt"), unique(tasks, "run", "task")
        for src, v, old in items:
            rec = raw[v["attempt"],]
            task = by[v["run"], v["task"]]
            check(v["task"] == rec["task"] and v["run"] == rec["run"] and v["attempt"] == task["attempt"]
                  and v["response"] == task["response"] and v["source"] == rec["request"]["image_sha256"]
                  and v["outcome"] == task["outcome"], "different original response")
            choice, = json.loads(rec["raw"])["choices"]
            text = choice["message"]["content"]
            check(audit.digest(text.encode()) == v["body"] and choice["finish_reason"] == v["finish"],
                  "different text or reason")
            nodes = [x for k, x in gl.complete_objects(text) if k == "nodes"]
            stats = node_stats(nodes)
            if v["outcome"] == "ok":
                check(nodes == json.loads(text)["nodes"] and
                      stats["complete"] == stats["ids"] == task["nodes"], "accepted nodes do not match")
            name = v["task"].split("/")[1]
            row = dict(group=src, pilot=old, run=v["run"], task=v["task"], attempt=v["attempt"],
                       image=v["source"], outcome=v["outcome"], finish=v["finish"], **stats,
                       accepted=task["nodes"] if task["nodes"] != "" else "-",
                       edges=task["edges"] if task["edges"] != "" else "-",
                       response=v["response"], raw_file=rel)
            if v["run"] == td.RUN and name in EXAMPLES:
                check(name not in cases, "duplicate example")
                cases[name] = dict(row, nodes=nodes)
            rows.append(row)
    check(len(unique(rows, "attempt")) == 1510+sum(td.CLIPS[k] for k in td.indices(n))
          and set(cases) == set(EXAMPLES), "incomplete set")
    return sorted(rows, key=lambda v:(v["group"], v["task"])), cases


def summarize(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["group"]].append(r)
        if r["run"] == td.RUN:
            by["tum-all"].append(r)
            if not r["pilot"]:
                by["tum-new"].append(r)
    for name, part in sorted(by.items()):
        for outcome in ("ok", "truncated", "invalid"):
            g = [r for r in part if r["outcome"] == outcome]
            yield dict(group=name, outcome=outcome, calls=len(g),
                       with_nodes=sum(bool(r["complete"]) for r in g),
                       duplicate=sum(r["repeated"] > 0 for r in g),
                       different_ids=sum(r["max_ids"] > 1 for r in g),
                       run8=sum(r["longest"] >= 8 for r in g),
                       complete=sum(r["complete"] for r in g), boxes=sum(r["boxes"] for r in g),
                       distinct=sum(r["distinct"] for r in g), repeated=sum(r["repeated"] for r in g),
                       max_run=max((r["longest"] for r in g), default="-"))


def display(cases):
    from tum_frame_view import saved_images
    images = {}
    records = []
    for name in EXAMPLES:
        c = cases[name]
        clip = c["group"]
        if clip not in images:
            images[clip] = saved_images(td.where("Q", clip)/"compare.html")
        rgb, image = images[clip][name]
        records.append(dict(**c, rgb=rgb, image64=image))
    template = Path(__file__).with_name("node-copies.html.in").read_text(encoding="utf8")
    check(template.count("__CASES__") == 1, "wrong display template")
    data = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("__CASES__", data).encode("utf8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--through", type=int, choices=range(4,7), required=True)
    ap.add_argument("--validate", action="store_true", help="also repeat the original decoder")
    ap.add_argument("--view", action="store_true", help="verify the four examples using TUM thumbnails")
    ap.add_argument("--write", action="store_true", help="only create files that do not exist")
    args = ap.parse_args()
    rows, cases = inspect(args.through, args.validate)
    where = ROOT/f"through-{args.through}"
    write_or_verify(where, {"node-runs.tsv.gz":tsv(rows), "node-summary.tsv":tsv(list(summarize(rows)))}, args.write)
    if args.view:
        write_or_verify(ROOT, {"node-copies.html":display(cases)}, args.write)


if __name__ == "__main__":
    main()
