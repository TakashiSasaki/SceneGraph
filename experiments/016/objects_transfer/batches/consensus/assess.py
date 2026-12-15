"""Restore the prediction lock before reading the public references."""
import argparse
from collections import Counter
import csv
import gzip
import io
from pathlib import Path
from unittest.mock import patch

from consensus import (REPORTS, PREV, SOURCE, USED, candidates, freeze, upstream, g, m,
                       check, digest, sha, packed, store)

COUNT = dict(S=10, B=5, F=2, T=1)


def load_refs(original):
    lock = upstream()
    check(sha(g.re.TRUTH) == lock["truth"], "wrong reference cohort")
    refs = {r["id"]: r for r in g.stream_rows(g.re.TRUTH)}
    check(all(Counter(k for group in ["present","absent","unknown"] for k in ref[group])
              == Counter(m.LABELS) for ref in refs.values()), "wrong annotation partition")
    check([sum(len(r[k]) for r in refs.values()) for k in ("boxes","absent","unknown")] == [127,42,446],
          "wrong denominators")
    with patch.object(m, "comparisons", g.comparisons):
        tables = m.tables(original, refs)
    for name, raw in tables.items():
        p = PREV/name
        check(sha(p) == lock["files"][name], "official report changed")
        decode = gzip.decompress if name.endswith(".gz") else lambda v: v
        check(decode(p.read_bytes()) == decode(raw), "prior metric drift " + name)
    return refs


def pairs(arms):
    check(set(arms) == USED.keys(), "condition mismatch")
    return [("single", "S", k) for k in USED if k != "S"] + [
        ("addition", base, k) for base, k in [("B", "B+S"), ("T", "T+S"),
                                              ("B", "B+S-FT"), ("T", "T+S-BF"), ("S+T", "guard+T")]]


def parsed(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf8")), delimiter="\t"))


def result(uid_list, bank, ref):
    nodes = [bank[k] for k in uid_list]
    linked, _ = m.matches(ref["boxes"], nodes)
    return m.Result(ref["id"], "ok", dict(m.grouped(ref["boxes"])), dict(m.grouped(nodes)),
                    set(linked[.5]), set(ref["absent"]))


def details(archive, predictions, refs, tables):
    summaries = {(r["condition"], r["iou"]): r for r in parsed(tables["summary.tsv"]) if r["scope"] == "all"}
    prior = {r["condition"]: r for r in parsed((PREV/"summary.tsv").read_bytes())
             if r["scope"] == "all" and r["iou"] == "0.50"}
    changes = {r["test"]: r for r in parsed(tables["pairs.tsv"])
               if r["scope"] == "all" and r["iou"] == "0.50" and r["comparison"] == "single"}
    out, trace = [], []
    for k, used in USED.items():
        primary = summaries[k, "0.50"]
        if k in SOURCE:
            check({a: b for a, b in primary.items() if a != "condition"} ==
                  {a: b for a, b in prior["bare-"+SOURCE[k]].items() if a != "condition"}, "prior totals")
        unknown, dropped, added, duplicate, at_cap, veto, confirmed = [0]*7
        for i, ref in refs.items():
            row = archive[i]
            proposals = predictions[i][k]["nodes"]
            unknown += len({n["label"] for n in proposals} & set(ref["unknown"]))
            if k == "guard+T":
                veto += len(row["guarded_out"])
            if k.startswith("S-") or k == "guard+T":
                dropped += len(set(row["selected"]["S"])-set(row["selected"][k]))
            stages = Counter(z["action"] for z in row["additions"].get(k, {}).values())
            added += stages["admit"]
            duplicate += stages["duplicate"]
            at_cap += stages["at_cap"]
            confirmed += sum(bool(row["links"][n["uid"]]) for n in proposals if n["origin"] == "S")
            if k == "guard+T":
                raw, midway, last = [result(ids, row["bank"], ref) for ids in
                                     (row["selected"]["S"], row["before_add"], row["selected"][k])]
                for stage, a, b in (("veto", raw, midway), ("addition", midway, last)):
                    trace.append(dict(stage=stage, **m.paired(a, b)))
        out.append(dict(method=k, requests_per_image=sum(COUNT[t] for t in used),
                        predictions=primary["predictions"], matched30=summaries[k,"0.30"]["matched"],
                        matched=primary["matched"], matched70=summaries[k,"0.70"]["matched"],
                        complete=primary["complete"], absent_emitted=primary["absent_emitted"],
                        absent_boxes=primary["absent_boxes"], unknown_emitted=unknown,
                        **{a: changes.get(k, {}).get(a, 0) for a in ("gain","loss","new_absent","cleared_absent")},
                        excluded_single=dropped, added=added, skipped_duplicate=duplicate, at_cap=at_cap,
                        guard_rejections=veto, single_nodes_supported_in_any_batch=confirmed))
    return out, trace


def paired_evidence(predictions, refs):
    for i in sorted(refs):
        ref = refs[i]
        selected = {}
        for k in USED:
            nodes = predictions[i][k]["nodes"]
            links, _ = m.matches(ref["boxes"], nodes)
            selected[k] = {j: (nodes[n], v) for j, (n, v) in links[.5].items()}
        for k in USED:
            if k == "S":
                continue
            for j in sorted(set(selected["S"]) ^ set(selected[k])):
                gained = j in selected[k]
                n, v = selected[k if gained else "S"][j]
                yield dict(method=k, id=i, gt=j+1, label=ref["boxes"][j]["label"],
                           change="new" if gained else "lost", uid=n["uid"], gold=m.rectangle(ref["boxes"][j]),
                           bbox=m.rectangle(n), iou=v, request=n["request"], raw_index=n["raw_index"])


def process(save):
    original, frozen = freeze(False)
    refs = load_refs(original)
    archive = {x["id"]: x for x in frozen}
    predictions = {i: {k: candidates(x, k) for k in USED} for i, x in archive.items()}
    with patch.object(m, "comparisons", pairs):
        tables = m.tables(predictions, refs)
    summary, guard = details(archive, predictions, refs, tables)
    changes = list(paired_evidence(predictions, refs))
    check(len(changes) == sum(int(x["gain"])+int(x["loss"]) for x in summary), "instance delta error")
    for row in summary:
        check(int(row["matched"]) == 68+int(row["gain"])-int(row["loss"])
              and int(row["absent_emitted"]) == 37+int(row["new_absent"])-int(row["cleared_absent"]),
              "unexpected paired totals")
    files = {k if k.endswith(".gz") else k+".gz": gzip.decompress(v) if k.endswith(".gz") else v
             for k, v in tables.items() if k not in ("strata.tsv",)}
    files.update({"main.tsv": m.encode(summary), "changes.tsv": m.encode(changes), "guard.tsv": m.encode(guard)})
    receipt = dict(script=sha(Path(__file__)), frozen=sha(REPORTS/"predictions/lock.json"), truth=upstream()["truth"],
                   hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    store(REPORTS/"scores", files, save)
    print("verified previous scores, 4 references, 10 combinations", digest(files["receipt.json"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    process(cli.parse_args().save)
