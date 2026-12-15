"""Compare tracking outputs. This is the only stage after fixture preparation that sees physical IDs."""
from collections import Counter, defaultdict
from inputs import require
from tracking import MODES, DIRECTIONS, SENSITIVITY, associate, check_bridge, compare, mutual, cut_hypotheses


def identity(frames, result, truth):
    """One transition per consecutive observation of the same object in one clip."""
    owners, fragments = defaultdict(set), defaultdict(set)
    previous = {}
    n = Counter(events=0, true_entities=0, fragmented=0, mixed_tracks=0, substitutions=0,
                transitions=0, switches=0, track_count=0, correct_links=0, wrong_links=0)
    for f in frames:
        for obs in f["nodes"]:
            key = obs["uid"]
            track = result["tracks"][key]
            physical = truth[key]
            fragments[physical].add(track)
            owners[track].add(physical)
            n["events"] += 1
            if physical in previous:
                n["transitions"] += 1
                n["switches"] += int(previous[physical] != track)
            previous[physical] = track
    n.update(true_entities=len(fragments), fragmented=sum(len(z)>1 for z in fragments.values()),
             mixed_tracks=sum(len(z)>1 for z in owners.values()), track_count=len(owners))
    for a, b in result["links"]:
        n["correct_links" if truth[a] == truth[b] else "wrong_links"] += 1
    grouped = defaultdict(list)
    for f in frames:
        for obs in f["nodes"]:
            key = obs["uid"]
            grouped[result["tracks"][key]].append(truth[key])
    n["substitutions"] = sum(a != b for seq in grouped.values() for a, b in zip(seq, seq[1:]))
    require(n["wrong_links"] == n["substitutions"], "inconsistent owner changes")
    return n


def within(frames, preds=None, truth=None, motion=False):
    batches = defaultdict(list)
    for f in frames:
        batches[f["clip_id"]].append(f)
    totals, records = {}, []
    for mode in ((*MODES, SENSITIVITY) if motion else MODES):
        total = Counter()
        for cid, batch in batches.items():
            by_dir = {d: associate(batch, mode, d) for d in DIRECTIONS}
            if preds is not None and mode in ("independent", "position", "text"):
                for direction, result in by_dir.items():
                    check_bridge(batch, preds, mode, direction, result)
            common = mutual(batch, *by_dir.values())
            scores, disputes = compare(*by_dir.values())
            by_dir["mutual"] = common
            for d, r in by_dir.items():
                scores[d + "_tracks"] = len(set(r["tracks"].values()))
                if truth is not None:
                    scores.update({d + "_" + k: v for k, v in identity(batch, r, truth).items()})
            total.update(scores)
            record = dict(mode=mode, clip_id=cid, start_ms=batch[0]["t_ms"], end_ms=batch[-1]["t_ms"],
                          scores=scores, disputes=disputes, solutions={})
            for d, sol in by_dir.items():
                record["solutions"][d] = dict(sol, links=sorted(sol["links"]))
            records.append(record)
        totals[mode] = dict(total)
    return totals, records


def cut_metrics(rows, truth):
    n = Counter(visible=0, hit1=0, hit3=0, tie_first=0, unknown=0, proposed=0,
                correct_proposal=0, wrong_proposal=0, multiple=0, lost=0)
    for row in rows:
        ids = [truth[c["other"]] for c in row["candidates"]]
        key = truth[row["current"]]
        n["visible"] += 1
        n["multiple"] += int(len(ids) > 1)
        if row["tentative"]:
            n["proposed"] += 1
            n["correct_proposal" if truth[row["tentative"]] == key else "wrong_proposal"] += 1
        else:
            n["unknown"] += 1
        if key not in ids:
            n["lost"] += 1
            continue
        n["hit1"] += int(ids[0] == key)
        n["hit3"] += int(key in ids[:3])
        n["tie_first"] += int(len(ids) > 1 and row["candidates"][0]["score"] == row["candidates"][1]["score"])
    return n


def cuts(frames, truth):
    """T0 final and T2 initial observations. T1 cover prevents within-clip continuity."""
    by_clip = defaultdict(list)
    for f in frames:
        by_clip[f["clip_id"]].append(f)
    totals, records = defaultdict(Counter), []
    for j in range(1, 9):
        sid = f"s{j:02d}"
        t0 = by_clip[sid + "_t0"][-1]
        t1 = by_clip[sid + "_t1"]
        t2 = by_clip[sid + "_t2"][0]
        require(t1 and all(all(n["kind"] == "place" for n in f["nodes"]) for f in t1),
                "not a covered interval")
        ids0 = {truth[n["uid"]] for n in t0["nodes"]}
        ids2 = {truth[n["uid"]] for n in t2["nodes"]}
        require(ids0 == ids2, "cut endpoint sets differ")
        for state in ("readable", "no_text"):
            for mode in MODES[1:]:
                paired = {}
                for d, a, b in (("forward", t0, t2), ("reverse", t2, t0)):
                    rows = list(cut_hypotheses(a, b, mode, masked=state == "no_text"))
                    paired[d] = {(r["current"], r["candidates"][0]["other"]) if d == "forward" else
                                 (r["candidates"][0]["other"], r["current"]) for r in rows if r["candidates"]}
                    by_class = {}
                    for kind in ("item", "container", "place"):
                        items = [r for r in rows if r["kind"] == kind]
                        by_class[kind] = cut_metrics(items, truth)
                        totals["/".join([state, mode, d, kind])].update(by_class[kind])
                    records.append(dict(scene=sid, state=state, mode=mode, direction=d, frame_a=a["frame_id"],
                        frame_b=b["frame_id"], counts=by_class, hypotheses=rows))
                common = paired["forward"] & paired["reverse"]
                totals["/".join([state, mode, "mutual"])].update(
                    agreed_first=len(common), wrong_agreed_first=sum(truth[x] != truth[y] for x, y in common),
                    forward_only=len(paired["forward"] - common), reverse_only=len(paired["reverse"] - common))
    return {k: dict(v) for k, v in totals.items()}, records


def splice(frames, masked):
    """Counterexample only. Pretend the T0/T2 endpoint cut was missed, retaining the actual source IDs."""
    by_clip = defaultdict(list)
    for f in frames:
        by_clip[f["clip_id"]].append(f)
    out = []
    for j in range(1, 9):
        sid = f"s{j:02d}"
        cid = sid + "_artificial_cut"
        sampled = by_clip[sid + "_t0"][-2:] + by_clip[sid + "_t2"][:2]
        for k, f in enumerate(sampled):
            time = 333 * k
            nodes = []
            for n in f["nodes"]:
                obs = dict(n, clip=cid, t=time)
                if masked:
                    obs["text"] = ""
                    if n["parent"]:
                        obs["parent"] = dict(n["parent"], text="")
                nodes.append(obs)
            out.append(dict(frame_id=f["frame_id"], clip_id=cid, t_ms=time, nodes=nodes,
                            true_clip=f["clip_id"], true_time=f["t_ms"]))
    return out
