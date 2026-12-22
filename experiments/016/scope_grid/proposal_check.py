"""Compare sealed candidate pools in matching views. Read-only with respect to all trials."""
import argparse
import gzip
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from design import s, require, FRAME_IDS, REG, BY_ID, tsv, EXP
from grid import publish
sys.path.insert(0, str(EXP / "still_storage"))
import metric

ARCHIVE = HERE / "proposals"


def complete_rows(path):
    with path.open("rb") as f:
        for raw in f:
            if raw.endswith(b"\n"):
                yield json.loads(raw)


def samples(model, depth, stage, frames):
    name = f"scope-grid-{model}-t1-d{depth}-b20-v1"
    folder=BY_ID[name].folder
    manifest=s.read(folder/"manifest.json")
    key=s.read(REG/"settings.json")["configs"][name]
    require(name == manifest["run_id"] and s.digest(manifest["config"]) == key == manifest["config_sha256"],
            "unregistered source")
    images={r["id"]:r["sha256"] for r in manifest["config"]["sources"]}
    prefix = "r5-words/" if stage == "r5-words" else stage + "-pool/"
    records={t["task_id"]:t for t in complete_rows(folder/"tasks.jsonl")
             if t["task_id"].startswith(prefix) and t["state"]=="finished"
             and t["task_id"].split("/")[-1] in frames}
    artifacts={r["artifact_id"]:r for r in complete_rows(folder/"artifacts.jsonl")
               if r["task_id"] in records and r["kind"] == "response"}
    out={}
    for k,t in sorted(records.items()):
        frame=k.split("/")[1]
        require(t["config_sha256"]==key and t["outcome"]=="ok", "unknown pool")
        art=artifacts[t["response_artifact_id"]]
        aid=t["selected_attempt_id"]
        path=folder/"raw"/aid[:2]/aid/"output.json"
        require(path.resolve()==path and path.is_relative_to(folder) and
                path.relative_to(folder).as_posix()==art["path"] and art["task_id"]==k and
                art["attempt_id"]==aid and art["artifact_id"] in t["output_artifact_ids"] and
                path.stat().st_size==art["size"] and s.sha(path)==art["sha256"], "unsealed pool")
        row=s.read(path)
        require(row["outcome"]=="ok" and row["request_sha256"]==t["request_sha256"], "changed response")
        require(s.packed(row)+b"\n" == path.read_bytes(), "unexpected encoding")
        out[frame] = dict(frame=frame, image=images[frame], run=name, config=key, task=k,
                          attempt=aid, output=art["sha256"], record=row)
    return out


def evaluate(ref, pool):
    nodes=pool["nodes"]
    # Use exactly the two original assignments. Avoid loading the raw-image/OCR
    # replay stack when the caller only has the exported candidate snapshots.
    require(len({n["id"] for n in nodes}) == len(nodes), "duplicate node ID")
    targets = list(ref["nodes"].values())
    matched = {r["id"]: {} for r in targets}
    for key, assignment in (("box", metric.assignment), ("typed", metric.typed_assignment)):
        ids = {k: n["id"] for k, n in assignment(nodes, targets, .5).items()}
        for r in targets:
            k, parent = r["id"], r["parent"]
            matched[k][key] = ids.get(k)
            if parent:
                matched[k][key + "_both"] = k in ids and parent in ids
    items={k for k,r in ref["nodes"].items() if r["role"] == "item"}
    counts=dict(candidates=len(nodes),incomplete=len(pool["incomplete"]),visible=len(matched),items=len(items))
    for target,ids in [("",matched),("item_",items)]:
        for field in ["box","typed","typed_both"]:
            counts[target+field]=sum(bool(matched[k].get(field)) for k in ids)
    return counts, matched


def name(model, stage, frame):
    return ARCHIVE / (model + "-" + stage + "-" + frame + ".json.gz")


def cross_check(row, matches):
    path = HERE / "checkpoints" / row["run"]
    proof = s.read(path / "proof.json")
    file = path / "objects.jsonl.gz"
    require(proof["hashes"][file.name] == s.sha(file), "checkpoint changed")
    with gzip.open(file) as f:
        saved = [x for x in map(json.loads, f) if x["image"] == row["frame"] and x["pool_task"] == row["task"]]
    require(len(saved) == 2 and all(
        Path(x["pool_file"]).parent.name == row["attempt"] and
        {obj["id"]: obj["pool"] for obj in x["objects"]} == matches for x in saved),
        "disagreement with completed scoring")


def snapshot(model, stage, frames, export):
    inputs = {}
    if export:
        import checkpoint
        from checkpoint import score
        groups = {d: samples(model, d, stage, frames) for d in (0, 1, 2)}
        refs = score.references()
        ARCHIVE.mkdir(exist_ok=True)
    for frame in frames:
        path = name(model, stage, frame)
        if export:
            require(all(frame in g for g in groups.values()), "no sealed " + stage + " pool for " + frame)
            data = dict(reference=refs[frame], runs=[groups[d][frame] for d in (0, 1, 2)])
            for d, row in enumerate(data["runs"]):
                _, matches = evaluate(data["reference"], row["record"]["result"])
                full = checkpoint.match(row["record"]["result"]["nodes"], [], data["reference"])
                require(set(matches) == set(full) and all(
                    all(full[k][key] == v for key, v in partial.items()) for k, partial in matches.items()
                ), "different assignment from checkpoint")
                if d < 2 or model == "Q":
                    cross_check(row, full)
            if not path.exists():
                with path.open("xb") as f:
                    f.write(gzip.compress(s.packed(data), mtime=0))
            require(gzip.decompress(path.read_bytes()) == s.packed(data), "record drift")
        require(path.is_file(), "missing snapshot: " + path.name)
        inputs[frame] = json.loads(gzip.decompress(path.read_bytes()))
    return inputs


def compare(model, stage, inputs):
    configs = s.read(REG / "settings.json")["configs"]
    refs = s.read(ARCHIVE / "references.json")
    require(set(refs) == set(FRAME_IDS), "incomplete reference index")
    rows = []
    for i, data in inputs.items():
        ref = data["reference"]
        require(s.digest(ref) == refs[i], "changed reference")
        require(ref["id"] == i and ref["complete"] and len(data["runs"]) == 3, "wrong frame")
        for d, row in enumerate(data["runs"]):
            trial = f"scope-grid-{model}-t1-d{d}-b20-v1"
            require(row["run"] == trial and row["config"] == configs[trial] and
                    row["frame"] == i and row["image"] == ref["sha256"] and
                    row["task"] == stage + "-pool/" + i and row["record"]["outcome"] == "ok" and
                    s.digest(s.packed(row["record"]) + b"\n") == row["output"], "wrong evidence")
            counts, matched = evaluate(ref, row["record"]["result"])
            typed_items = [k for k, v in matched.items() if ref["nodes"][k]["role"] == "item"
                    and v["typed"]]
            rows.append(dict(model=model, stage=stage, frame=i, depth=d, **counts, typed_items=",".join(sorted(typed_items)) or "-",
                             attempt=row["attempt"], output=row["output"]))
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", choices=["G", "Q"])
    cli.add_argument("stage", choices=["r1", "r5"])
    cli.add_argument("frames", type=int, choices=range(1, 7))
    cli.add_argument("--export", action="store_true", help="check the completed pools in local runs and save snapshots")
    args = cli.parse_args()
    frames = FRAME_IDS[:args.frames]
    inputs = snapshot(args.model, args.stage, frames, args.export)
    rows = compare(args.model, args.stage, inputs)
    for i in frames:
        path = name(args.model, args.stage, i).with_suffix("").with_suffix(".tsv")
        publish(path, tsv([r for r in rows if r["frame"] == i]), args.export)
    cols = ("candidates incomplete visible box typed typed_both items item_box item_typed item_typed_both").split()
    print("depth", *cols)
    for d in (0, 1, 2):
        print(d, *(sum(r[k] for r in rows if r["depth"] == d) for k in cols))
    print("Candidate pools only. No final graph or relation outcome is inferred.")


if __name__ == "__main__":
    main()
