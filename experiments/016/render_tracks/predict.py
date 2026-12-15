"""CPU association. Only archived detector outputs, RGB, time and clip keys enter this stage."""
from collections import defaultdict
from pathlib import Path
import argparse
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP / "track_compare"))
import inputs
import tracking
from records import Source, ROOT, base, digest, packed, read, require, sha

SCOPES = {"pilot": ("render-pilot-v1",), "rest": ("render-v1",),
          "all": ("render-pilot-v1", "render-v1")}
CONDITIONS = ("R2-D", "R2-low")
MODES = ("independent", "position", "appearance", "long_position", "long_rgb", "long_reid")
SCRIPTS = [Path(p) for p in (Path(__file__).resolve(), inputs.__file__, tracking.__file__,
           EXP / "local_compare/records.py", EXP / "bridge.py", EXP / "history.py",
           EXP / "evaluate.py", EXP / "recognition.py")]


def folder(name):
    require(re.fullmatch("[a-zA-Z0-9_-]{1,64}", name), "invalid report name")
    path = HERE / "reports" / name
    require(path.resolve().is_relative_to(HERE), "report path outside render_tracks")
    return path


def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def observations(archive, src, condition):
    ident = src["id"]
    raw = archive.raw(ident)
    base_row = archive.verify_parent("R2-D/" + ident, raw)
    row = base_row
    if condition == "R2-low":
        row = archive.row(condition + "/" + ident)
        if row["outcome"] == "ok":
            parents = archive.tasks[base_row["task_id"]]["parent_task_ids"]
            require(base_row["outcome"] == "ok" and
                    archive.tasks[row["task_id"]]["parent_task_ids"] == parents, "different DINO sources")
            values = [archive.evidence(t)[1] for t in parents]
            require(base.detector_nodes(values, threshold=.20, cap=None)[0] == row["nodes"], "changed low cutoff")
    require(not row["edges"] and not row["text"], "expected detector-only row")
    ok = row["outcome"] == "ok"
    require(not row["nodes"] or ok, "nonempty failed detection")
    observed = {k:src[k] for k in ("id","frame_id","clip_id","t_ms","sha256")}
    if ok:
        # Never pass a caption, OCR text, external parent, score or other run metadata to the associator.
        nodes = [{k:n[k] for k in ("id","bbox","kind","label")} for n in row["nodes"]]
        selected = dict(nodes=nodes, condition=condition, task_id=row["task_id"],
                        outcome="ok", text="", edges=[])
        observed["nodes"] = inputs.frame(observed, selected, raw)["nodes"]
    else:
        observed["nodes"] = []
    evidence = dict(run=archive.name, task_id=row["task_id"], raw=row["source_ref"], outcome=row["outcome"],
                    row_sha256=digest(row), parent_sha256=digest(base_row))
    return observed, evidence


def join(frames, initial, policy):
    """Offline joins between tracklets only. Never overwrite a within-window assignment."""
    tracking.ensure_batch(frames)
    end = {}
    for f in frames:
        for n in f["nodes"]:
            key = initial["tracks"][n["uid"]]
            end[key] = n
    roots, tails, links, selected = {}, {}, set(initial["links"]), []
    for f in frames:
        starts = [(initial["tracks"][n["uid"]], n) for n in f["nodes"]
                  if initial["tracks"][n["uid"]] not in roots]
        options = []
        for key,n in starts:
            for track,prev in tails.items():
                gap = n["t"] - prev["t"]
                if gap <= tracking.WINDOW or (n["label"],n["kind"]) != (prev["label"],prev["kind"]):
                    continue
                rgb = tracking.visual(prev, n)
                overlap = inputs.iou(prev["bbox"], n["bbox"])
                if policy == "long_reid":
                    if rgb < .92:
                        continue
                    score = rgb + .05*overlap
                else:
                    _, values = tracking.features(prev, n, "position" if policy == "long_position" else "appearance")
                    if not values:
                        continue
                    score = values["score"]
                options.append((-score, n["uid"], track, key, prev["uid"], gap, rgb, overlap))
        used = set()
        for neg, uid, track, key, before, gap, rgb, overlap in sorted(options):
            if key in roots or track in used:
                continue
            roots[key] = track
            used.add(track)
            links.add((before,uid))
            selected.append(dict(before=before, after=uid, elapsed_ms=gap, similarity=rgb, iou=overlap, score=-neg))
        for key,_ in starts:
            root = roots.setdefault(key, key)
            tails[root] = end[key]
    tracks = {uid:roots[t] for uid,t in initial["tracks"].items()}
    require(len(tracks) - len(set(tracks.values())) == len(links), "cycle or duplicate reassociation")
    return dict(tracks=tracks, links=links, joins=selected)


def predict(frames):
    # Only these values, never the external source keys, enter the association code.
    slim = [{k:f[k] for k in ("frame_id","clip_id","t_ms","nodes")} for f in frames]
    require(all(not n["text"] and n["parent"] is None for f in slim for n in f["nodes"]), "unsupported hints")
    solutions = {mode:tracking.associate(slim, mode, "forward") for mode in MODES[:3]}
    for mode in MODES[3:]:
        source = solutions["position" if mode == "long_position" else "appearance"]
        solutions[mode] = join(slim, source, mode)
    return {k:dict(tracks=s["tracks"], links=[list(x) for x in sorted(s["links"])],
                   joins=s.get("joins", [])) for k,s in solutions.items()}


def build(scope, condition):
    require(condition in CONDITIONS, "invalid detector scope")
    groups, evidence, runs = defaultdict(list), {}, {}
    recipe = None
    for name in SCOPES[scope]:
        arc = Source(name)
        spec = digest([arc.cfg[k] for k in ("assets","conditions","queries","code")])
        require(arc.cfg["dataset"] == "render3d" and (recipe is None or recipe == spec), "incompatible runs")
        recipe = spec
        runs[name] = arc.fp
        todo = [k for k in arc.sources if condition+"/"+k not in arc.pred or "R2-D/"+k not in arc.pred]
        require(not todo, f"{name} has {len(todo)} unpublished detector frames, no partial track sequence")
        for src in arc.sources.values():
            f, ev = observations(arc, src, condition)
            require(f["id"] not in evidence, "duplicate frame")
            groups[f["clip_id"]].append(f)
            evidence[f["id"]] = ev
    clips = {}
    for cid, frames in sorted(groups.items()):
        frames.sort(key=lambda f:f["t_ms"])
        clips[cid] = dict(frames=frames, solutions=predict(frames))
    return dict(scope=scope, condition=condition, evidence=evidence, clips=clips,
                runs=runs, scripts={p.relative_to(ROOT).as_posix():sha(p) for p in SCRIPTS})


def verify(name):
    path = folder(name)/"blind.json"
    data = read(path)
    require(packed(build(data["scope"], data["condition"])) + b"\n" == path.read_bytes(),
            "detector source, script or association changed")
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--save")
    action.add_argument("--check")
    cli.add_argument("--scope", choices=SCOPES, default="pilot")
    cli.add_argument("--condition", choices=CONDITIONS, default="R2-D")
    args = cli.parse_args()
    if args.save:
        data = build(args.scope, args.condition)
        path = folder(args.save)
        path.mkdir(parents=True, exist_ok=False)
        save(path/"blind.json", packed(data) + b"\n")
    else:
        data = verify(args.check)
    print(data["scope"], data["condition"], len(data["clips"]), len(data["evidence"]), digest(data))


if __name__ == "__main__":
    main()
