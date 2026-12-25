"""Export scored predictions and sealed field-order records without model weights or images."""
from pathlib import Path
import csv
import gzip
import json
import sys
from build_evidence import C02, EXP, FORBIDDEN, ROOT, digest, grid, require, rows, sha

OUT = Path(__file__).resolve().parent / "graphs"


def save(name, data):
    path = OUT / (name + ".jsonl.gz")
    body = gzip.compress(b"".join(json.dumps(x, separators=(",",":"), ensure_ascii=False).encode() + b"\n"
                                 for x in data), compresslevel=9, mtime=0)
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(body)
    require(gzip.decompress(path.read_bytes()) == gzip.decompress(body), f"changed export {name}")
    print(name,len(data),len(body),flush=True)


def still(name):
    sys.path.insert(0, str(EXP/"015"))
    import evaluate_core as e
    snap = e.Snapshot(EXP/"015/runs"/name)
    methods = {c["condition_id"]:c for c in snap.config["conditions"] if c["scope"]=="core"}
    output = []
    for source in snap.config["sources"]:
        key = source["id"]
        # Reconstruct the nine candidate sets. No ground-truth positions enter the export.
        pools = {}
        for label in e.POOL_NAMES:
            tasks = e.source_ids(label,key)
            nodes = None
            if all(snap.status(t,False) == "ok" for t in tasks):
                if "+" in label:
                    nodes = e.merge(pools[label.split("+")[0]],pools["D"])[0]
                else:
                    nodes = [dict(n,uid=label+"/"+n["id"],origin=label)
                             for n in snap.result(tasks[0],False)["nodes"]]
            pools[label] = nodes
        answers = {}
        for cid,c in methods.items():
            task = "graph/"+cid+"/"+key
            graph = snap.result(task,False)
            nodes = pools[c["nodes"]]
            require(graph is None or graph["nodes"] == nodes, "wrong candidates "+task)
            answers[cid] = dict(pool=c["nodes"], status=snap.status(task,False),
                                artifact=snap.tasks[task].get("response_artifact_id"),
                                edges=(graph or {}).get("edges",[]))
        output.append(dict(id=key,run=name,sha256=source["sha256"],pools=pools,graphs=answers))
    save(name,output)


def order(phase):
    """Publish exact signed-off graph and trial indexes, including their original diagnostics."""
    report = json.loads((EXP/"015/field_order/reports"/phase/"summary.json").read_bytes())
    require(report["phase"] == phase, "unexpected order panel")
    for name, field in (("graphs.jsonl", "graph_sha256"), ("index.json", "index_sha256")):
        body = (ROOT/".local/field-order-v1"/phase/name).read_bytes()
        require(digest(body) == report[field] and not FORBIDDEN.search(body), "review "+phase+"/"+name)
        path = OUT.parent/"order"/phase/(name+".gz")
        if not path.exists():
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as f:
                f.write(gzip.compress(body, compresslevel=9, mtime=0))
        require(gzip.decompress(path.read_bytes()) == body, "changed export "+phase+"/"+name)
        print(phase, name, len(body), path.stat().st_size, flush=True)


def nested():
    sys.path.insert(0,str(C02))
    import score
    save("r22-reference", list(score.references().values()))
    for name in grid():
        pin = C02/"reports"/name/"receipt.json"
        if not pin.is_file():
            continue
        source = EXP/"016/runs"/name/"predictions.jsonl"
        require(sha(source)==json.loads(pin.read_bytes())["pin"]["predictions.jsonl"], "source changed "+name)
        save(name,list(rows(source)))


if __name__ == "__main__":
    for name in sys.argv[1:]:
        if name == "grid":
            nested()
        elif name in ("order-main", "order-dino", "order-relay"):
            order(name.split("-")[1])
        elif name in ("dev40-v1","test-v1"):
            still(name)
        else:
            raise ValueError(name)
