"""Association from observations only. No reference ID, questions, future DB or label inventory."""
from collections import Counter, defaultdict
from inputs import bridge, iou, require

MODES = ("independent", "position", "text", "appearance", "parent", "combined")
SENSITIVITY = "motion"
DIRECTIONS = ("forward", "reverse")
WINDOW = 1500
Params = dict(max_gap_ms=WINDOW, iou=.50, text_iou=.15, text_bonus=.30, appearance_iou=.25,
              appearance_min=.92, appearance_weight=.35, parent_weight=.20, cut_text_bonus=1.8,
              modes=list(MODES), directions=list(DIRECTIONS), extra=SENSITIVITY, motion_weight=.5)


def visual(a, b):
    return 1 - sum(abs(x - y) for x, y in zip(a["rgb"], b["rgb"], strict=True)) / (255 * 48)


def equal_text(a, b):
    return (1 if a["text"] == b["text"] else -1) if a["text"] and b["text"] else 0


def parent_evidence(a, b, masked=False):
    x, y = a["parent"], b["parent"]
    if not x or not y:
        return 0
    if x["relation"] != y["relation"] or x["label"] != y["label"]:
        return -1
    text = equal_text(x, y) if not masked else 0
    if text:
        return text
    return int(iou(x["bbox"], y["bbox"]) >= .5)


def features(a, b, mode, cut=False, masked=False):
    """Different class/kind and inter-clip pairs are excluded by the caller."""
    overlap = iou(a["bbox"], b["bbox"])
    text = equal_text(a, b) if mode != "position" and not masked else 0
    if text == -1:
        return "text_conflict", None
    rgb = mode in ("appearance", "combined")
    if not cut and overlap < (.15 if text == 1 else .25 if rgb else .50):
        return "low_overlap", None
    appearance = visual(a, b) if rgb else None
    parent = parent_evidence(a, b, masked) if mode in ("parent", "combined") else 0
    if (not cut and overlap < .50 and text != 1
            and not (appearance is not None and overlap >= .25 and appearance >= .92)):
        return "weak_appearance", None
    score = overlap + (.30 if not cut else 1.8) * text + .20 * parent
    if rgb:
        score += .35 * appearance
    return "candidate", dict(iou=overlap, text=text, rgb=appearance, parent=parent, score=score)


def ensure_batch(frames):
    require(frames and len({f["clip_id"] for f in frames}) == 1, "one clip only per direction")
    require(all(l["t_ms"] < r["t_ms"] for l, r in zip(frames, frames[1:])), "non-monotone time")
    keys = [n["uid"] for f in frames for n in f["nodes"]]
    require(len(keys) == len(set(keys)), "event reuse")
    for f in frames:
        require(len(set(n["key"] for n in f["nodes"])) == len(f["nodes"])
                and all(n["frame"] == f["frame_id"] and n["t"] == f["t_ms"] and n["clip"] == f["clip_id"]
                        for n in f["nodes"]), "wrong frame")


def forecast(old, prev, now):
    """Post-hoc motion probe. Predict at most one observed displacement, holding box dimensions fixed."""
    k = min(1., abs(now - prev["t"]) / abs(prev["t"] - old["t"]))
    x, y, r, b = prev["bbox"]
    a, c, d, e = old["bbox"]
    dx, dy = (x+r-a-d)*k/2, (y+b-c-e)*k/2
    return [x+dx, y+dy, r+dx, b+dy]


def associate(frames, mode, direction):
    ensure_batch(frames)
    require(mode in (*MODES, SENSITIVITY) and direction in DIRECTIONS, "unknown tracking policy")
    reverse = direction == "reverse"
    tracks, prior, links, rejected, choices = {}, {}, set(), Counter(), []
    older = {}
    for f in (reversed(frames) if reverse else frames):
        now = f["t_ms"]
        prior = {t: n for t, n in prior.items() if 0 < abs(now - n["t"]) <= WINDOW}
        possible = []
        for n in f["nodes"]:
            if mode == "independent":
                continue
            for track, prev in prior.items():
                if n["kind"] != prev["kind"] or n["label"] != prev["label"]:
                    rejected["class"] += 1
                    continue
                reason, scores = features(prev, n, "combined" if mode == SENSITIVITY else mode)
                if scores is None:
                    rejected[reason] += 1
                    continue
                if mode == SENSITIVITY and track in older:
                    projected = forecast(older[track], prev, now)
                    motion = iou(n["bbox"], projected)
                    scores.update(projected=projected, older=older[track]["uid"], motion_iou=motion)
                    scores["score"] += .5 * (motion - scores["iou"])
                possible.append((-scores["score"], n["key"], track, prev, n, scores))
        matched, used = {}, set()
        for _, key, track, prev, n, scores in sorted(possible, key=lambda row: row[:3]):
            accepted = key not in matched and track not in used
            if accepted:
                matched[key] = track
                used.add(track)
                links.add((n["uid"], prev["uid"]) if reverse else (prev["uid"], n["uid"]))
            else:
                rejected["one_to_one"] += 1
            choices.append(dict(current=n["uid"], prior=prev["uid"], accepted=accepted, track=track,
                                at_ms=now, previous_ms=prev["t"], **scores))
        for n in f["nodes"]:
            key = matched.get(n["key"], "track." + n["uid"])
            tracks[n["uid"]] = key
            if key in prior:
                older[key] = prior[key]
            prior[key] = n
    require(len(set(tracks.values())) == len(tracks) - len(links), "association cycle")
    return dict(tracks=tracks, links=links, choices=choices, rejected=dict(rejected))


def check_bridge(frames, preds, mode, direction, result):
    """Compare the exact assignments to the pre-existing 016 bridge, including its tie-break."""
    hi = frames[-1]["t_ms"]
    rows = [dict(f, t_ms=hi - f["t_ms"]) for f in frames] if direction == "reverse" else frames
    events, _, issues = bridge.convert(rows, preds, "features" if mode == "text" else mode)
    require(not issues and result["tracks"] == {e["event_id"]: e["entity_id"] for e in events},
            "baseline implementation mismatch")


def mutual(frames, fwd, rev):
    links = fwd["links"] & rev["links"]
    parent = {b: a for a, b in links}
    require(len(parent) == len(links), "ambiguous consensus")
    tracks = {}
    for f in frames:
        for n in f["nodes"]:
            k = n["uid"]
            tracks[k] = tracks[parent[k]] if k in parent else "track." + k
    return dict(tracks=tracks, links=links)


def compare(fwd, rev):
    a, b = fwd["links"], rev["links"]
    union = a | b
    left_a, left_b = dict(a), dict(b)
    right_a, right_b = {y: x for x, y in a}, {y: x for x, y in b}
    changed = lambda x, y: sorted(k for k in set(x) & set(y) if x[k] != y[k])
    disputed = dict(forward_only=sorted(a-b), reverse_only=sorted(b-a),
                    competing_next=changed(left_a, left_b), competing_previous=changed(right_a, right_b))
    metrics = dict(links_forward=len(a), links_reverse=len(b), mutual=len(a & b), union=len(union),
                   **{k: len(v) for k, v in disputed.items()})
    return metrics, disputed


def cut_hypotheses(before, after, mode, masked=False):
    """Offline rank list only. No forced cross-cut merge, even when a name is unique."""
    require(before["clip_id"] != after["clip_id"] and before["t_ms"] != after["t_ms"], "expected separate clips")
    left = Counter((n["kind"], n["text"]) for n in before["nodes"])
    right = Counter((n["kind"], n["text"]) for n in after["nodes"])
    for n in before["nodes"]:
        compatible, excluded = [], []
        for b in after["nodes"]:
            if b["kind"] != n["kind"] or b["label"] != n["label"]:
                continue
            reason, scores = features(n, b, mode, cut=True, masked=masked)
            if scores:
                compatible.append(dict(other=b["uid"], **scores))
            else:
                excluded.append(dict(other=b["uid"], reason=reason))
        compatible.sort(key=lambda e: (-e["score"], e["other"]))
        key = n["kind"], n["text"]
        sole = bool(compatible and not masked and compatible[0]["text"] == 1 and left[key] == right[key] == 1)
        yield dict(current=n["uid"], kind=n["kind"], at_ms=after["t_ms"], candidates=compatible,
                   excluded=excluded, tentative=compatible[0]["other"] if sole else None)
