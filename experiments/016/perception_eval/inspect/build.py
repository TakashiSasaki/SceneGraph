"""Read-only CPU replay of Perception Test DINO evidence for a local viewer."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
import os
from pathlib import Path
import sys

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  CUDA_VISIBLE_DEVICES="")
HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path[:0] = [str(EVAL), str(EVAL.parents[1]/"015")]
from sg_log import ROOT, digest, packed, read, sha, stream_rows
import scoring as sc
from scoring import MEDIA, CONDITIONS, require

OUT = HERE/".local"
REFERENCE = MEDIA/".local/reference.jsonl"
PREFIX = b"globalThis.perceptionEvidence="


def href(path, expected):
    require(path.resolve() == path and path.is_relative_to(ROOT) and sha(path) == expected,
            "changed or redirected media file " + str(path))
    return Path(os.path.relpath(path, HERE)).as_posix()


def media():
    refs = list(stream_rows(REFERENCE))
    times = sc.official_timeline(refs)
    require(sha(REFERENCE) == read(MEDIA/"sampling.json")["reference"], "annotation hash")
    clips = {}
    for video in read(MEDIA/"fetch_receipt.json")["videos"]:
        cid = video["id"]
        require(video["path"] == f".local/data/perception016/videos/{cid}.mp4", "video location")
        clips[cid] = dict(src=href(ROOT/video["path"], video["sha256"]), sha=video["sha256"],
                          times=list(times[cid].values()), images={})
    samples = list(stream_rows(MEDIA/"inputs.jsonl"))
    for row in samples:
        cid, f = row["clip"], row["frame"]
        require(row["path"] == f'.local/frames/{row["id"]}.jpg', "frame path")
        clips[cid]["images"][f] = dict(src=href(MEDIA/row["path"], row["sha256"]),
            w=row["width"], h=row["height"], sampled=row["detection"], sha=row["sha256"],
            pts=row["pts"], base=row["time_base"])
    require(len(samples) == 1204 and len(clips) == 25, "wrong media set")
    return refs, times, clips, [x for x in samples if x["detection"]]


def predictions(inputs):
    folder = EVAL/"predictions"
    cfg = read(EVAL/"registration/config.json")
    report = read(folder/"receipt.json")
    require(cfg["run"] == "uniform-v1" and cfg["source"] == sha(MEDIA/"inputs.jsonl")
            and cfg["sources"] == inputs and report["job"] == digest(cfg), "different detector study")
    checks = report["hashes"]
    require(set(checks) == {"attempts.jsonl.gz", "candidates.jsonl.gz"}
            and all(sha(folder/key) == checks[key] for key in checks), "changed detector output")
    with gzip.open(folder/"candidates.jsonl.gz") as f:
        pred = list(map(json.loads, f))
    ids = [dict(id=r["id"], condition=r["condition"]) for r in pred]
    require(digest(ids) == cfg["units"] and len(ids) == 2480 and
            Counter(x["status"] for x in pred) == report["outputs"], "wrong units")
    return pred, report


def compare_assessment(pred, refs, report):
    """If a saved location.py assessment exists, verify the entire recorded snapshot."""
    folder = EVAL/"assessment/detector"
    if not folder.exists():
        return False
    receipt = read(folder/"receipt.json")
    code = {name: sha(EVAL/name) for name in ("scoring.py", "location.py", "assess.py")}
    require(receipt["study"] == report["job"] and receipt["sources"] == report["hashes"]
            and receipt["reference"] == sha(REFERENCE) and receipt["code"] == code, "assessment scope")
    tables = sc.tables(pred, refs)
    require(set(tables) == set(receipt["hashes"]) and
            all(digest(data) == receipt["hashes"][name] == sha(folder/name)
                for name, data in tables.items()), "different assessment")
    return True


def status(row, points):
    """A single-side result requires the same joint annotation opportunity as both."""
    eligible = [p for p in points if p["joint_ok"]]
    side_a = any(p["left_node"] is not None for p in eligible)
    side_b = any(p["right_node"] is not None for p in eligible)
    if not row["sampled"]:
        return "unsampled"
    if not row["joint"]:
        return "unlabelled"
    if not eligible:
        return "failed"
    if row["both"]:
        return "both"
    return ("split" if side_b else "left") if side_a else ("right" if side_b else "none")


def project(pred, refs, times, clips):
    """Reuse the very same one-to-one assignments throughout every overlapping event."""
    data = sc.evaluate(pred, refs, times)
    for ref in refs:
        video = clips[ref["video"]]
        annotations, _, _ = sc.references(ref)
        for f, image in video["images"].items():
            image["gt"] = annotations.get(f, {})
            image["arms"] = {}
    for row in pred:
        image = clips[row["clip"]]["images"][row["frame"]]
        require(image["sampled"], "not a detector input")
        nodes = [{k:n[k] for k in ("id", "label", "bbox", "score", "raw_index") if k in n}
                 for n in row["nodes"]]
        image["arms"][row["condition"]] = dict(status=row["status"], nodes=nodes,
            inside=[[e["subject_id"], e["object_id"]] for e in row["edges"]], matches={})
    for row in data["boxes"]:
        if row["sampled"]:
            image = clips[row["clip"]]["images"][row["frame"]]
            arm = image["arms"][row["condition"]]
            arm["matches"][row["track"]] = {k:row[k] for k in
                ("node", "assigned_iou", "best_iou", "competed")}
    by_event = defaultdict(list)
    for p in data["event_frames"]:
        by_event[p["clip"], p["action"], p["condition"]].append(p)
    events = {}
    for row in data["events"]:
        key = row["clip"], row["action"]
        event = events.setdefault(key, dict(arms={}, **{k:row[k] for k in
            ("clip","action","verb","pair","start","end","left","right","swapped","same_class")}))
        points = by_event[*key, row["condition"]]
        event["arms"][row["condition"]] = dict(state=status(row, points),
            **{k:[p["frame"] for p in points if p[k]] for k in sc.EVENT_FIELDS})
    ordered = sorted(events.values(), key=lambda e:(e["clip"], e["start"], e["end"], e["action"]))
    summary = {s["condition"]:s for s in data["summary"]}
    return dict(conditions=list(CONDITIONS), clips=clips, events=ordered, summary=summary)


def validate(view):
    events = view["events"]
    require(Counter(e["verb"] for e in events) == dict(put=47, take=15, pretend=8), "wrong action set")
    for key in CONDITIONS:
        summary = view["summary"][key]
        actions = [e["arms"][key] for e in events]
        require([summary[k] for k in ("frames","boxes","events","joint_events","sampled_frames","joint_frames")]
                == [620,2246,70,68,160,153], "different evaluation scope")
        for flag in sc.EVENT_FIELDS:
            require(sum(len(a[flag]) for a in actions) == summary[flag+"_frames"]
                    and sum(bool(a[flag]) for a in actions) == summary[flag+"_events"], "event count mismatch")
        require(sum(a["state"] == "both" for a in actions) == summary["both_events"], "wrong hit count")
    return {k: s["both_events"] for k, s in view["summary"].items()}


def outputs(view, report):
    payload = PREFIX + packed(view).replace(b"<", b"\\u003c") + b";\n"
    audit = dict(code={name:sha(HERE/name) for name in ("index.html","review.js","style.css","build.py")},
                 scorer=sha(EVAL/"scoring.py"), study=report["job"], sources=report["hashes"],
                 reference=sha(REFERENCE), inputs=sha(MEDIA/"inputs.jsonl"),
                 evidence=digest(payload), summary=view["summary"])
    return {"evidence.js":payload, "proof.json":packed(audit)+b"\n"}


def main(save):
    refs, times, clips, inputs = media()
    pred, report = predictions(inputs)
    assessed = compare_assessment(pred, refs, report)
    view = project(pred, refs, times, clips)
    counts = validate(view)
    files = outputs(view, report)
    require(OUT.resolve() == OUT, "redirected output")
    if save:
        OUT.mkdir(exist_ok=True)
    for name, raw in files.items():
        path = OUT/name
        require(path.resolve() == path, "redirected file")
        if save and not path.exists():
            with path.open("xb") as fh:
                fh.write(raw)
        require(path.read_bytes() == raw, "changed " + name)
    print("verified", len(clips), "videos,", len(view["events"]), "events, location tables:", assessed)
    print("both", counts, "data SHA-256", digest(files["evidence.js"]))
    print(HERE/"index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="create absent private files only")
    main(parser.parse_args().save)
