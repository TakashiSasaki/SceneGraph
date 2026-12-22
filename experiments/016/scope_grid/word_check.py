"""Count scheduled single-phrase DINO queries and eligible categories before detection."""
import argparse
import gzip
import json

from proposal_check import (ARCHIVE, REG, FRAME_IDS, compare, metric, publish, require, s,
                            samples, snapshot, tsv)


def assess(ref, result):
    names, regions = result["names"], result["rects"]
    require(all(isinstance(w, str) and w for w in names) and len(names) == len(set(names)),
            "invalid or duplicated name")
    require(regions and len(set(map(tuple, regions))) == len(regions), "missing or repeated region")
    nodes = ref["nodes"]
    needed = {r["category"] for r in nodes.values()}
    mapped = [metric.category({"label": w}) for w in names]
    types = set(mapped) - {None}
    items = [r for r in nodes.values() if r["role"] == "item"]
    available = [r for r in items if r["category"] in types]
    both = [r for r in available if r["parent"] and nodes[r["parent"]]["category"] in types]
    return dict(names=len(names), regions=len(regions), initial=len(names)*len(regions),
                incomplete=len(result["incomplete"]), recognized=sum(k is not None for k in mapped),
                relevant=sum(k in needed for k in mapped), items=len(items),
                eligible=len(available), with_parent=len(both),
                matching_words=",".join(w for w,k in zip(names,mapped) if k in needed) or "-")


def examine(model, n, export=False):
    frames = FRAME_IDS[:n]
    controls = snapshot(model, "r1", frames, False)
    compare(model, "r1", controls)
    settings = s.read(REG/"settings.json")["configs"]
    if export:
        by_depth = {d: samples(model, d, "r5-words", frames) for d in range(3)}
    results = []
    for frame in frames:
        stem = ARCHIVE / f"{model}-words-{frame}"
        path = stem.with_suffix(".json.gz")
        ref = controls[frame]["reference"]
        if export:
            require(all(frame in data for data in by_depth.values()), "words still pending")
            data = s.packed([by_depth[d][frame] for d in range(3)])
            if not path.exists():
                with path.open("xb") as out:
                    out.write(gzip.compress(data,mtime=0))
            require(gzip.decompress(path.read_bytes()) == data, "changed word source")
        evidence = json.loads(gzip.decompress(path.read_bytes()))
        require(len(evidence) == 3, "missing depth")
        for d, item in enumerate(evidence):
            trial = f"scope-grid-{model}-t1-d{d}-b20-v1"
            require(item["run"] == trial and item["config"] == settings[trial] and
                    item["image"] == ref["sha256"] and item["frame"] == frame and
                    item["task"] == "r5-words/" + frame and item["record"]["outcome"] == "ok"
                    and s.digest(s.packed(item["record"])+b"\n") == item["output"], "wrong vocabulary")
            values = assess(ref, item["record"]["result"])
            results.append(dict(model=model,frame=frame,depth=d,**values,
                                attempt=item["attempt"],output=item["output"]))
        publish(stem.with_suffix(".tsv"),tsv(results[-3:]),export)
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",choices=["G","Q"])
    cli.add_argument("frames",type=int,choices=range(1,7))
    cli.add_argument("--export",action="store_true",help="export from sealed local vocabulary tasks")
    args=cli.parse_args()
    records=examine(args.model,args.frames,args.export)
    fields="names regions initial incomplete recognized relevant items eligible with_parent".split()
    print("depth", *fields)
    for d in range(3):
        print(d, *(sum(r[k] for r in records if r["depth"]==d) for k in fields))
    print("Before detection. Eligible counts are category limits, not matched objects or relations.")
