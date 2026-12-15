"""CPU-only fixtures for direction and identity diagnostics. No survey questions or model calls."""
from collections import defaultdict
import io
from pathlib import Path
import sys
from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP / "local_compare"))
from records import ROOT, Source, base, digest, lines, packed, read, require, sha, stream_rows, write
import bridge
from history import norm, PARENTS
from evaluate import iou

DEMO = EXP / ".local/demo-v2"
SYN_FILES = [EXP / "inputs/synthetic.jsonl", EXP / "inputs/synthetic_frames.jsonl", DEMO / "sources.json",
             DEMO / "scripted_events.jsonl", DEMO / "evaluation/detection.jsonl"]


def profile(image, bbox):
    """4 x 4 RGB patch. Location is in the observed frame, with no learned embedding."""
    w, h = image.size
    rect = tuple(round(z * v) for z, v in zip(bbox, (w, h, w, h)))
    x, y, r, b = rect
    rect = min(w-1, x), min(h-1, y), min(w, max(x+1, r)), min(h, max(y+1, b))
    return list(image.crop(rect).resize((4, 4), Image.Resampling.BOX).tobytes())


def frame(source, prediction, raw):
    require(source["sha256"] == digest(raw), "image hash mismatch")
    with Image.open(io.BytesIO(raw)) as im:
        rgb = im.convert("RGB")
    events, _, problems = bridge.convert([source], {source["frame_id"]: prediction}, "independent")
    require(not problems and len(events) == len(prediction["nodes"]), "bad frame")
    entries = {}
    for item, node in zip(events, prediction["nodes"], strict=True):
        key = str(node["id"])
        event_id = source["frame_id"] + "." + key
        require(item["event_id"] == event_id and key not in entries, "input order or ID collision")
        entries[key] = dict(key=key, uid=event_id, bbox=item["bbox"], label=norm(item["features"]["name"]),
            text=norm(item["features"].get("text", "")), kind=item["kind"], rgb=profile(rgb, item["bbox"]),
            t=source["t_ms"], frame=source["frame_id"], clip=source["clip_id"], parent=None)
    for edge in prediction["edges"]:
        if edge["predicate"] in PARENTS:
            n = entries[edge["subject_id"]]
            p = entries[edge["object_id"]]
            require(n["parent"] is None, "ambiguous source parent")
            n["parent"] = dict(uid=p["uid"], relation=edge["predicate"], label=p["label"],
                               text=p["text"], bbox=p["bbox"])
    return dict(**source, nodes=list(entries.values()), condition=prediction["condition"],
                source_task=prediction["task_id"], source_ref=prediction.get("source_ref"))


def real_inputs(name):
    archive = Source(name)
    track_file = archive.folder / "trajectory.json"
    cfg = read(track_file)
    sources = list(archive.sources.values())
    require(cfg["sampling"] == "K2" and cfg["inputs"] == digest(sources) and cfg["count"] == len(sources)
            and set(r["clip_id"] for r in sources) == {cfg["clip"]}, "not a complete K2 trajectory")
    master = EXP / "inputs" / (cfg["dataset"] + ".jsonl")
    require([s for s in stream_rows(master) if s["clip_id"] == cfg["clip"]] == sources, "incomplete K2 data")
    predictions, frames = {}, []
    for s in sources:
        raw = archive.raw(s["id"])
        det = archive.verify_parent("R2-D/" + s["id"], raw)
        geo = archive.row("R2-geo/" + s["id"])
        require(det["outcome"] == geo["outcome"] == "ok" and det["nodes"] == geo["nodes"]
                and not det["edges"] and base.geometry(det["nodes"]) == geo["edges"],
                "failed or inconsistent detector, stop instead of silently dropping frames")
        predictions[s["frame_id"]] = geo
        f = frame(s, geo, raw)
        f.update(detector_task=det["task_id"], detector_ref=det["source_ref"])
        frames.append(f)
    archive.check_pin()
    pins = dict(run=name, config=archive.fp, run_hashes=archive.pin, trajectory=sha(track_file),
                inputs=sha(master), clip=cfg["clip"], sampling=cfg["sampling"], dataset=cfg["dataset"])
    return frames, predictions, pins


def synthetic_inputs():
    """Oracle observation measurements. Physical IDs are used only for the evaluator and per-frame anonymization."""
    paths, frames, truth = SYN_FILES, [], {}
    sources = list(stream_rows(paths[0]))
    catalog = list(stream_rows(paths[1]))
    pins = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    events = defaultdict(list)
    seen = {}
    for e in stream_rows(paths[3]):
        events[e["frame_id"]].append(e)
    for entry in stream_rows(paths[4]):
        clip, piece = entry["unit_id"].split(".", 1)
        if piece == "flash":
            continue
        for fid, box in entry["boxes"].items():
            seen[(fid, clip.split("_")[0] + "." + piece)] = (box, entry["name"])
    require(len(sources) == len(catalog) == 288 and len(events) == 288, "wrong synthetic fixture")
    for s, record in zip(sources, catalog, strict=True):
        fid = s["frame_id"]
        require(record["frame_id"] == fid and record["clip_id"] == s["clip_id"]
                and record["t_ms"] == s["t_ms"] and record["photo_sha256"] == s["sha256"]
                and record["sources_sha256"] == pins[paths[2].relative_to(ROOT).as_posix()]
                and record["split"] == "synthetic" and "K3" in record["selected"], "wrong synthetic frame")
        ordered = sorted(events[fid], key=lambda e: tuple(e["bbox"]))
        require(len({tuple(e["bbox"]) for e in ordered}) == len(ordered), "ambiguous anonymization")
        ids = {e["entity_id"]: f"n{i}" for i, e in enumerate(ordered)}
        nodes, edges = [], []
        for e in ordered:
            original = e["entity_id"]
            key = ids[original]
            if e["kind"] == "item":
                require(seen.pop((fid, original)) == (e["bbox"], e["features"]["name"]), "fixture changed")
            # Coarse class only. Text is the scripted visible string, not an image-recognition result.
            nodes.append(dict(id=key, kind={"place": "area"}.get(e["kind"], e["kind"]), label=e["kind"],
                              bbox=e["bbox"], text=e["features"]["name"]))
            if e.get("parent_id"):
                edges.append(dict(subject_id=key, predicate=e["relation"], object_id=ids[e["parent_id"]]))
            truth[fid + "." + key] = original
        r = dict(task_id="fixture/" + fid, source_ref=None, condition="synthetic-oracle",
                 nodes=nodes, edges=edges, outcome="ok")
        raw = (ROOT / s["path"]).read_bytes()
        frames.append(frame(s, r, raw))
    require(not seen and len(truth) == sum(len(f["nodes"]) for f in frames), "unaccounted synthetic references")
    return frames, truth, pins
