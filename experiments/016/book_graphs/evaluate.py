"""CPU evaluation. Publish or verify the ranked predictions before reading any references."""
import argparse
from collections import Counter, defaultdict
from statistics import median

from book_search import (BASE, METHODS, EPS, HERE, MEDIA, area, digest, includes, intersection,
                         lines, normalize, ocr_predictions, packed, prepare, read, require, retrieve, rows, sha, valid)


def references(plan):
    images = {r["id"]:r["size"] for r in rows(MEDIA/"inputs.jsonl")}
    mapping = {r["openimages_id"]:r["id"] for r in rows(MEDIA/"credits.jsonl")}
    labels = {}
    for w in rows(MEDIA/"words.jsonl"):
        if w["utf8_string"] == ".":
            continue
        photo = mapping[w["image_id"]]
        width,height = images[photo]
        x,y,dx,dy = w["bbox"]
        require(w["id"] not in labels and dx > 0 and dy > 0, "word extent")
        labels[w["id"]] = dict(image=photo, ann_id=w["id"], token=normalize(w["utf8_string"]),
                               bbox=[x/width,y/height,(x+dx)/width,(y+dy)/height])
    refs = {}
    for ref in rows(MEDIA/"truth.jsonl"):
        q = ref["id"]
        label = labels[ref["ann_id"]]
        require(q not in refs and label["image"] == ref["image"] and label["bbox"] == ref["bbox"]
                and valid(ref["bbox"]) and label["token"] == normalize(ref["text"]) == plan["questions"][q],
                "reference mismatch " + q)
        refs[q] = ref
    require(len(labels) == 567 and set(refs) == set(plan["questions"])
            and len({r["ann_id"] for r in refs.values()}) == 24, "reference count")
    return refs, labels


def compare_box(box, word):
    a, b = area(box), area(word)
    inter = intersection(box, word)
    return dict(cover=inter/b, purity=inter/a, ratio=a/b, reciprocal=b/a,
                iou=inter/(a+b-inter), hit=includes(box, word), broad=a/b >= 25 - EPS)


def tie_bounds(photos, target):
    # top-k must count distinct photos. Empty/nonmatching photos never fill vacant ranks.
    at = next((i for i,p in enumerate(photos,1) if p["image"] == target), None)
    same = ([i for i,p in enumerate(photos,1) if p["score"] == photos[at-1]["score"]]
            if at else [])
    counts = Counter(tuple(p["score"]) for p in photos)
    result = dict(photo_rank=at, best=min(same, default=None), worst=max(same, default=None),
                  target_tie=len(same)>1, tied_first=bool(photos) and counts[tuple(photos[0]["score"])]>1,
                  tie_groups=[n for n in counts.values() if n>1])
    for k in (1,3):
        result["photo"+str(k)] = bool(at and at <= k)
        result["possible"+str(k)] = bool(at and min(same) <= k)
        result["certain"+str(k)] = bool(at and max(same) <= k)
        result["tie_cut"+str(k)] = len(photos)>k and photos[k-1]["score"] == photos[k]["score"]
    return result


def grade(row, refs, labels):
    ref = refs[row["id"]]
    expected = ref["image"]
    photos = row["photos"]
    require(len(photos) == len({p["image"] for p in photos})
            and row["term"] == normalize(ref["text"]), "duplicate photo or wrong query")
    same_term = [w for w in labels.values() if w["token"] == row["term"]]
    aliases = [w for w in same_term if w["ann_id"] != ref["ann_id"]]
    numbers = ([w for w in labels.values() if w["token"].isdigit() and w["token"] != row["term"]]
               if row["term"].isdigit() else [])
    outcome = dict(method=row["method"], id=row["id"], term=row["term"], kind=ref["kind"],
                   annotation=ref["ann_id"], image=expected, target_area=area(ref["bbox"]),
                   target_status=row["non_ok"].get(expected, "ok"), type=row["region_type"],
                   alternatives=[w["ann_id"] for w in aliases], same_word_elsewhere=bool(aliases),
                   returned=bool(photos), candidates=len(photos), label_only=bool(row["label_only"]),
                   top_photo=photos[0]["image"] if photos else None,
                   **tie_bounds(photos, expected))
    if not row["region_type"]:
        return outcome
    regions = []
    for rank, photo in enumerate(photos, 1):
        image = photo["image"]
        for candidate in photo["regions"]:
            box = candidate["bbox"]
            other = [w["ann_id"] for w in aliases if w["image"] == image and includes(box, w["bbox"])]
            near = [q for q,t in refs.items() if q != row["id"] and t["image"] == image
                    and includes(box, t["bbox"])]
            other_numbers = {w["ann_id"]:w["token"] for w in numbers if w["image"] == image
                             and includes(box, w["bbox"])}
            region = dict(photo_rank=rank, image=image, node=candidate["id"], source=candidate["source"],
                          origin=candidate.get("origin"), other_numbers=other_numbers,
                          box_area=area(box), large=area(box)>=.5-EPS, full=area(box)>=.9-EPS,
                          other_same_word=other, other_queries=near, target_photo=image==expected,
                          hit=False)
            if image == expected:
                region.update(compare_box(box, ref["bbox"]))
            regions.append(region)
    # Primary region is the first in the top photo. Never silently substitute a lower photo.
    top = regions[0] if regions and regions[0]["photo_rank"] == 1 else None
    hits = [r for r in regions if r["hit"]]
    is_hit = bool(top and top["hit"])
    outcome.update(regions=regions, region_returned=top is not None,
                   cover1=is_hit, cover3=any(r["hit"] for r in regions[:3]),
                   cover_any=bool(hits), cover_top3photos=any(r["photo_rank"]<=3 for r in hits),
                   exact_iou1=bool(top and top.get("iou",0)>=.5-EPS),
                   large1=bool(top and top["large"]), full1=bool(top and top["full"]),
                   large_hit1=is_hit and top["large"], broad_hit1=is_hit and top["broad"],
                   small_hit1=is_hit and not top["large"] and not top["broad"],
                   alternate1=bool(top and top["other_same_word"]),
                   alternate_only1=bool(top and top["other_same_word"] and not is_hit),
                   more_targets1=bool(top and top["other_queries"]),
                   other_number1=bool(top and top["other_numbers"]),
                   direct_hit1=is_hit and top["source"] in ("both","graph"),
                   ocr_link_only1=is_hit and top["source"] == "ocr_link",
                   region1=top)
    return outcome


def stats(values):
    if not values:
        return dict(n=0)
    return dict(n=len(values), median=median(values), mean=sum(values)/len(values),
                minimum=min(values), maximum=max(values))


def summarize(cases):
    keys = ("returned","label_only","photo1","photo3","possible1","certain1","possible3","certain3",
            "tie_cut1","tie_cut3","tied_first","target_tie","same_word_elsewhere")
    local = cases[0]["type"]
    result = dict(n=len(cases), type=local, target_status=dict(Counter(c["target_status"] for c in cases)))
    if local:
        keys += ("region_returned","cover1","cover3","cover_any","cover_top3photos","exact_iou1",
                 "large1","full1","large_hit1","broad_hit1","small_hit1","alternate1","alternate_only1",
                 "more_targets1","other_number1","direct_hit1","ocr_link_only1")
        top = [c["region1"] for c in cases if c["region1"] is not None]
        if local == "graph":
            result["origin1"] = dict(Counter(t["origin"] for t in top))
            result["origin_hit1"] = dict(Counter(t["origin"] for t in top if t["hit"]))
        result["area"] = dict(top_box_fraction=stats([t["box_area"] for t in top]))
        for group, selected in (("right_photo", [t for t in top if t["target_photo"]]),
                                ("hits", [t for t in top if t["hit"]])):
            result["area"][group] = {name:stats([t[name] for t in selected]) for name in
                                     ("ratio","reciprocal","cover","purity","iou","box_area")}
    result.update({k:sum(int(c[k]) for c in cases) for k in keys})
    return result


def comparisons(groups):
    pairs = [(c, c+"+OCR") for c in BASE] + [("OCR", c+"+OCR") for c in BASE]
    for m in "QG":
        for a,b in (("R0","R1"),("R1","R3"),("R1","R4"),("R3","R4"),
                    ("R1","R6-noD"),("R1","R6-withD"),("R6-noD","R6-withD")):
            pairs.append((a+"-"+m, b+"-"+m))
    changes = []
    for a,b in pairs:
        left,right = groups[a],groups[b]
        same_local = left[0]["type"] == right[0]["type"] == "graph"
        for k in (("photo1","photo3","cover1","small_hit1") if same_local else ("photo1","photo3")):
            x,y = [{c["id"] for c in g if c[k]} for g in (left,right)]
            changes.append(dict(before=a, after=b, metric=k, gain=sorted(y-x), loss=sorted(x-y)))
    return changes


def table(summary):
    keys = ("method","n","returned","photo1","certain1","possible1","photo3","certain3","possible3",
            "tied_first","tie_cut3","cover1","cover3","cover_any","large_hit1","broad_hit1",
            "small_hit1","alternate_only1","more_targets1","other_number1","ocr_link_only1","median_ratio_hits")
    out = ["\t".join(keys)]
    for m, result in summary.items():
        record = dict(method=m, **result)
        if result["type"]:
            record["median_ratio_hits"] = result["area"]["hits"]["ratio"].get("median","-")
        out.append("\t".join(str(record.get(k,"-")) for k in keys))
    return ("\n".join(out)+"\n").encode()


def score(plan, directory):
    lock = read(directory/"rank-lock.json")
    require(lock["plan"] == digest(plan) and lock["rows"] == plan["rankings"], "different plan")
    for f in ("rankings.jsonl","evidence.jsonl"):
        require(sha(directory/f) == lock["files"][f], "changed ranked output " + f)
    ranked = rows(directory/"rankings.jsonl")
    require([(r["method"],r["id"]) for r in ranked] ==
            [(m,q) for m in METHODS for q in plan["questions"]], "missing or reordered rankings")
    refs, labels = references(plan)
    cases = [grade(r, refs, labels) for r in ranked]
    groups = defaultdict(list)
    for case in cases:
        groups[case["method"]].append(case)
    summary = {m:summarize(g) for m,g in groups.items()}
    by_kind = {m:{kind:summarize([c for c in g if c["kind"] == kind])
                  for kind in sorted({c["kind"] for c in g})} for m,g in groups.items()}
    report = dict(run=plan["run"], references={n:sha(MEDIA/n) for n in ("truth.jsonl","words.jsonl","credits.jsonl")},
                  rank_lock=sha(directory/"rank-lock.json"), statuses=lock["statuses"], methods=summary,
                  by_kind=by_kind, changes=comparisons(groups))
    return {"queries.jsonl":lines(cases), "summary.tsv":table(summary), "summary.json":packed(report)+b"\n"}


def store(directory, files, save):
    for name, data in files.items():
        path = directory/name
        if save and not path.exists():
            directory.mkdir(exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
        require(path.is_file() and path.read_bytes() == data, "missing or changed file " + str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare","rank","score","all"))
    parser.add_argument("--save", action="store_true", help="create missing files, never overwrite")
    args = parser.parse_args()
    plan = prepare()
    store(HERE, {"plan.json":packed(plan)+b"\n"}, args.save and args.stage == "prepare")
    print(plan["run"], "expected tasks", plan["tasks"], "rankings", plan["rankings"])
    if args.stage == "prepare":
        ocr = ocr_predictions(plan)
        print(len(ocr), "OCR rankings checked; no model archive or references opened")
        return
    directory = HERE / "reports"
    # score also replays the archive. Reference files are opened only after the persisted ranks agree.
    store(directory, retrieve(plan), args.save and args.stage in ("rank","all"))
    if args.stage in ("score","all"):
        files = score(plan, directory)
        store(directory, files, args.save)
        print(files["summary.tsv"].decode(), end="")


if __name__ == "__main__":
    main()
