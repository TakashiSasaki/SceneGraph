"""Recompute photo-level contrasts from the published location TSV using only the standard library."""
import argparse
import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
BASE = "D/1/geometry"
ARMS = [f"{m}/{n}/{f}" for m in ("G", "Q", "GQ", "GD", "QD", "GQD")
        for n in (1, 3) for f in ("labels", "ids")]


def check(ok, key):
    if not ok:
        raise ValueError(f"inconsistent location table at {key}")


def load(path):
    groups = {m: {} for m in [BASE, *ARMS]}
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            name, photo = row["key"].rsplit("/", 1)
            check(name in groups and photo not in groups[name], row["key"])
            groups[name][photo] = row
    ref = groups[BASE]
    photos = {f"p{i:02}" for i in range(1, 25)}
    for name, by_photo in groups.items():
        check(set(by_photo) == photos, name)
        for medium, n in (("real", 16), ("synthetic", 8)):
            check(sum(v["medium"] == medium for v in by_photo.values()) == n, name)
        model, suffix = name.split("/", 1)
        for photo, row in by_photo.items():
            check(all(row[k] == ref[photo][k] for k in ("target", "medium", "scene")), row["key"])
            link = row["link"]
            answered = link != "-"
            hit = answered and link == row["target"]
            for field, flag in (("answered", answered), ("hit", hit), ("other", answered and not hit)):
                check(row[field] == str(int(flag)), row["key"] + " " + field)
            check(not hit or row["offered_both"] == "1", row["key"])
            if len(model) > 1:
                votes = {groups[BASE if m == "D" else m+"/"+suffix][photo]["link"] for m in model}
                check(link == (next(iter(votes)) if len(votes) == 1 else "-"), row["key"] + " votes")
    return groups


def counts(rows, medium):
    subset = {k: v for k, v in rows.items() if v["medium"] == medium}
    hit = {k for k, v in subset.items() if v["hit"] == "1"}
    missing = invalid = hold = other = 0
    for photo, row in subset.items():
        if photo in hit:
            continue
        if row["answered"] == "1":
            other += 1
        elif row["outcome"] == "no_candidate":
            missing += 1
        elif row["outcome"] in ("invalid_vote", "failed", "invalid", "interrupted", "truncated", "http_error"):
            invalid += 1
        else:
            check(row["outcome"] in ("ok", "baseline", "no_agreement"), row["key"])
            hold += 1
    return hit, other, hold, invalid, missing


def change(before, after):
    return [",".join(sorted(v)) or "-" for v in (after - before, before - after)]


def lines(groups):
    yield ["medium", "method", "n", "hit", "other", "hold", "invalid", "missing",
           "vs_D_gain", "vs_D_loss", "vs_labels_gain", "vs_labels_loss", "vs_1_gain", "vs_1_loss"]
    for medium in ("real", "synthetic"):
        stats = {key: counts(rows, medium) for key, rows in groups.items()}
        for name, (hit, *remaining) in stats.items():
            m, width, form = name.split("/")
            labels = change(stats[m+"/"+width+"/labels"][0], hit) if form == "ids" else ["-", "-"]
            first = change(stats[m+"/1/"+form][0], hit) if width == "3" else ["-", "-"]
            yield [medium, name, len(hit)+sum(remaining), len(hit), *remaining,
                   *change(stats[BASE][0], hit), *labels, *first]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path, nargs="?", default=HERE/"cases/location/trials.tsv")
    for row in lines(load(cli.parse_args().path)):
        print("\t".join(map(str, row)))
