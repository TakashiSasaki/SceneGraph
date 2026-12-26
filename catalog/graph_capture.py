"""Extract selected graphs for 015's 36 primary methods from four public records archives."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

from condition_proof import Package, SRC, check, table

FIXTURE = SRC / "graph_selected.jsonl.gz"


def extract(folder, links, specs):
    groups = defaultdict(list)
    for row in links:
        if row["target_hit"] != "" and row["attempt"]:
            check(row["stage"] == "graph", row["key"])
            groups[row["package"]].append(row)
    check(set(groups) == {phase+"-v1-records" for phase in ("smoke","dev8","dev40","test")}, "archives")
    results = {}
    counts = Counter()
    for name, rows in sorted(groups.items()):
        pkg = Package(folder, name, specs)
        try:
            for x in rows:
                aid = x["attempt"]
                path = x["output_path"]
                check(aid not in results and pkg.idx[path][0] == x["output_sha256"] and
                      path.endswith(f"/raw/{aid[:2]}/{aid}/output.json"), "graph " + aid)
                data = json.loads(pkg.read(path))
                result = data["result"]
                check(data["outcome"] == x["outcome"] == "ok", "status " + aid)
                nodes = [[n["uid"],n["label"],n["bbox"],n.get("score")] for n in result["nodes"]]
                check(all(n["uid"] == n["origin"]+"/"+n["id"] for n in result["nodes"]), "node ID " + aid)
                edges = [[e["subject_id"],e["predicate"],e["object_id"],e["task_id"],
                          e.get("verification_task_id","")] for e in result["edges"]]
                check(len(nodes) == int(x["nodes"]) and len(edges) == int(x["edges"]), "size " + aid)
                results[aid] = [aid, nodes, edges]
                counts.update(nodes=len(nodes), edges=len(edges))
        finally:
            pkg.zip.close()
        print(name, len(rows))
    check(len(results)==3913 and counts == {"nodes":35249,"edges":14297}, "changed selection")
    print("Graphs", len(results), counts)
    return b"".join((json.dumps(results[k], ensure_ascii=False, separators=(",",":"))+"\n").encode()
                     for k in sorted(results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    specs = {r["package"]:{k:int(r[k]) if k != "sha256" else r[k] for k in ("sha256","bytes","files")}
             for r in table((SRC.parent/"packages.tsv").read_bytes())}
    links = table(gzip.decompress((SRC.parent/"condition-images.tsv.gz").read_bytes()))
    result = extract(args.archives, links, specs)
    if args.write:
        with FIXTURE.open("wb") as f, gzip.GzipFile("", mode="wb", fileobj=f, mtime=0) as z:
            z.write(result)
    check(gzip.decompress(FIXTURE.read_bytes()) == result, "different projections")


if __name__ == "__main__":
    main()
