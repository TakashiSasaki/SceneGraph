"""Versioned evidence index. Consume model observations only, never survey annotations."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

from frames import lines, load, save

PARENTS = {"on", "inside", "located_in", "part_of"}
FEATURES = {"name", "aliases", "text", "color", "shape", "purpose", "title",
            "author", "volume", "serial", "mark", "number"}
IDENTIFIERS = {"volume", "serial", "number", "mark"}
MODES = {"find", "last", "contents", "recursive", "move"}


def norm(value):
    return "".join(unicodedata.normalize("NFKC", str(value)).lower().split())


def fingerprint(obj):
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                             allow_nan=False).encode()).hexdigest()


def index_frames(frames, events, condition="K2", aliases=None):
    """Events carry prediction IDs. A prefix index requires prefix-only upstream inputs."""
    by_frame = {}
    for f in frames:
        if f["frame_id"] in by_frame:
            raise ValueError("Duplicate frame")
        by_frame[f["frame_id"]] = f
    def common(key):
        choices = {f[key] for f in by_frame.values()}
        if len(choices) != 1:
            raise ValueError(f"Missing or mixed frame attribute {key}")
        return choices.pop()
    limit = common("through_ms")
    if (any(f.get("time_scope","shared") != "shared" for f in by_frame.values())
            and len({f["clip_id"] for f in by_frame.values()}) > 1):
        raise ValueError("Independent clocks: build one index per clip")
    seen = set()
    output = defaultdict(list)
    for event in events:
        if set(event) - {"event_id","entity_id","frame_id","kind","features","parent_id",
                         "relation","knowledge_ms","valid_until_ms","bbox","status",
                         "coverage","evidence_ids","condition","adjacent","source_ref"}:
            raise ValueError(f"Unknown observation fields in {event.get('event_id')}")
        eid = event["event_id"]
        if not eid or eid in seen:
            raise ValueError("Duplicate or empty event ID")
        seen.add(eid)
        f = by_frame[event["frame_id"]]
        target, parent = event["entity_id"], event.get("parent_id")
        if not target or target == parent or event["kind"] not in {"place","container","item","text"}:
            raise ValueError(f"Bad entity type or self-parent in {eid}")
        if bool(parent) != (event.get("relation") in PARENTS):
            raise ValueError(f"Missing or unsupported relation in {eid}")
        if event.get("status","observed") not in {"observed","removed","unknown","inferred"}:
            raise ValueError(f"Unknown observation status in {eid}")
        if event.get("coverage") not in {None, "complete","partial","closed","unseen"}:
            raise ValueError(f"Bad coverage in {eid}")
        if not event["features"].get("name") or set(event["features"]) - FEATURES:
            raise ValueError(f"Invalid features in {eid}")
        if event.get("bbox") is not None:
            x,y,r,b = event["bbox"]
            if not (0 <= x < r <= 1 and 0 <= y < b <= 1):
                raise ValueError(f"Invalid box in {eid}")
        refs = list(dict.fromkeys([f["frame_id"]] + event.get("evidence_ids", [])))
        known = event.get("knowledge_ms", f["t_ms"])
        if any(condition not in by_frame[k]["selected"] or by_frame[k]["t_ms"] > known
               for k in refs) or (limit is not None and known > limit):
            raise ValueError(f"Unavailable evidence in {eid}")
        until = event.get("valid_until_ms")
        if until is not None and (until <= f["t_ms"] or limit is not None and until > limit+1):
            raise ValueError(f"Invalid or future endpoint in {eid}")
        output[target].append(dict(event, t_ms=f["t_ms"], knowledge_ms=known,
                                   evidence_ids=refs, scene_id=f["scene_id"]))
    for entity, history in output.items():
        history.sort(key=lambda e:(e["t_ms"],e["event_id"]))
        if len({e["kind"] for e in history}) != 1:
            raise ValueError(f"Entity type changed: {entity}")
    by_condition = {e.get("condition") for h in output.values() for e in h}
    if len(by_condition) > 1:
        raise ValueError("Do not mix predictions from multiple recognition conditions")
    result = dict(schema_version=1, split=common("split"), through_ms=limit,
                  sources_sha256=common("sources_sha256"), selection=condition,
                  aliases=aliases or {}, entities=dict(output))
    return dict(result, index_id=fingerprint(result))


def parsed(question):
    """Small deterministic Japanese baseline. Explicit structured slots are diagnostic."""
    text = norm(question["text"]).strip("？?。")
    mode = "find"
    if "最後" in text:
        mode = "last"
    elif "移動" in text or "変わ" in text:
        mode = "move"
    elif "全階層" in text or "再帰" in text or "中の全品" in text:
        mode = "recursive"
    elif any(x in text for x in ("直下","中身","何が","一覧")):
        mode = "contents"
    target = re.split(r"(?:を最後|の最後|の直下|の中身|の全階層|の中の全品|はどこ|がどこ|の移動|の場所|には何|に何|はいつ|を探|は最後)",text)[0]
    return dict(mode=question.get("mode",mode), target=norm(question.get("target",target)),
                structured=any(k in question for k in ("mode","target","filter")))


def evidence(event):
    return dict(event_id=event["event_id"], entity_id=event["entity_id"],
                frame_id=event["frame_id"], t_ms=event["t_ms"],
                bbox=event.get("bbox"), evidence_ids=event["evidence_ids"],
                relation=event.get("relation"), parent_id=event.get("parent_id"))


def simultaneous(records):
    signatures = {(e.get("parent_id"), e.get("relation"), e.get("status","observed"))
                  for e in records if e["t_ms"] == records[-1]["t_ms"]}
    return len(signatures) > 1


def route(view, start, t):
    """Walk direct parents as they were at t. Container moves do not refresh child evidence."""
    visited, path, links, issues = set(), [], [], []
    node = start
    while node:
        if node in visited:
            issues.append("cycle")
            break
        visited.add(node)
        history = [r for r in view.get(node,[]) if r["t_ms"] <= t]
        if not history:
            issues.append("missing_parent")
            break
        event = history[-1]
        if simultaneous(history):
            issues.append("conflict")
            break
        if event.get("status","observed") != "observed":
            issues.append(event["status"])
        if event.get("valid_until_ms") is not None and event["valid_until_ms"] <= t:
            issues.append("expired")
        if node != start:
            path.append((node, event["features"]["name"]))
            if event.get("coverage") in {"closed","unseen"}:
                issues.append("hidden")
            if event["t_ms"] > links[0]["t_ms"] and event["kind"] == "container":
                issues.append("assumed_continuity")
        links.append(evidence(event))
        node = event.get("parent_id")
        if not node and event["kind"] != "place":
            issues.append("unlocated")
    return dict(path=[name for _,name in reversed(path)], path_ids=[k for k,_ in reversed(path)],
                links=links, issues=sorted(set(issues)))


def rank(event, target, filters, level, aliases):
    info = event["features"]
    if level == 0:
        words = [norm(info.get("text",""))]
    else:
        names = [info["name"], *info.get("aliases", [])]
        names.extend(aliases.get(norm(info["name"]),[]))
        words = list(map(norm,names))
    if level >= 2:
        for k,v in filters.items():
            if k in IDENTIFIERS and k in info and norm(info[k]) != norm(v):
                return None
        attrs = [norm(v) for k,v in info.items() if k not in {"name","aliases"}]
        words += attrs
    exact = int(target in words)
    # A single kanji inside another word (e.g. 袋 in 手袋) is weak evidence.
    partial = sum(1 for w in set(words) if w == target or
                  min(len(w),len(target)) >= 2 and (w in target or target in w))
    if not target or not partial:
        return None
    attribute = 0 if level < 2 else sum(norm(info.get(k,""))==norm(v) for k,v in filters.items())
    return (exact, attribute, partial)


def query(index, q, level=4):
    """All returned routes are relative to the requested time, even for retrospective use."""
    t = q["at_ms"]
    if level not in range(5) or index["through_ms"] is not None and t > index["through_ms"]:
        raise ValueError("Unsupported level or question outside index prefix")
    slots = parsed(q)
    mode = slots["mode"]
    if mode not in MODES:
        raise ValueError(mode)
    result = dict(query_id=q["query_id"], index_id=index["index_id"], level=level,
                  at_ms=t, parsed=slots, state="unknown", ranked=[])
    if level < 3 and mode in {"contents","recursive"} or level < 4 and mode in {"last","move"}:
        return dict(result,state="unsupported")
    if level < 3 and q.get("scope"):
        return dict(result,state="unsupported")
    view = {k:[e for e in history if e["t_ms"] <= t]
            for k,history in index["entities"].items()}
    view = {k:v for k,v in view.items() if v}
    allowed = set()
    for k,history in view.items():
        latest = history[-1]
        if (latest.get("coverage") == "complete" and latest["t_ms"] == t
                and latest.get("status","observed") == "observed" and not simultaneous(history)
                and (not q.get("scene_id") or q["scene_id"] == latest["scene_id"])):
            allowed.add(k)
        if q.get("scene_id") and latest["scene_id"] != q["scene_id"]:
            continue
        visible = [x for x in history if x.get("status","observed") == "observed"]
        if not visible:
            continue
        record = visible[-1]
        score = rank(record, slots["target"], q.get("filter",{}), level, index["aliases"])
        if score is None:
            continue
        at = record["t_ms"] if mode == "last" else t
        details = route(view,k,at) if level >= 3 else dict(links=[evidence(record)],issues=[])
        if q.get("scope") and q["scope"] not in details["path_ids"]:
            continue
        if mode == "move":
            before = q["from_ms"]
            if before > t:
                raise ValueError("Reversed time range")
            old = route(view,k,before)
            details.update(before=old)
            if old["issues"]:
                details["issues"].append("unverified_origin")
        entry = dict(entity_id=k, name=record["features"]["name"], last_seen_ms=record["t_ms"],
                     score=[*score,int(record.get("bbox") is not None),record["t_ms"]], **details)
        result["ranked"].append(entry)
    result["ranked"].sort(key=lambda e:([-x for x in e["score"]],e["entity_id"]))
    if not result["ranked"]:
        if q.get("scope") in allowed and mode=="find":
            result["state"]="absent"
            result["scope_evidence"]=evidence(view[q["scope"]][-1])
        return result
    best = result["ranked"][0]
    tie = len(result["ranked"]) > 1 and result["ranked"][1]["score"] == best["score"]
    if tie:
        return dict(result,state="ambiguous")
    if best["issues"]:
        return result
    if mode in {"contents","recursive"}:
        parent = best["entity_id"]
        unresolved = []
        members = []
        if parent not in allowed:
            unresolved.append(parent)
        for entity, history in view.items():
            if entity == parent:
                continue
            current = history[-1]
            path = route(view,entity,t)
            if parent not in path["path_ids"]:
                continue
            if mode == "contents" and current.get("parent_id") != parent:
                continue
            if path["issues"]:
                unresolved.append(entity)
                continue
            if mode == "recursive" and current["kind"] != "item":
                if entity not in allowed:
                    unresolved.append(entity)
                continue
            members.append(dict(entity_id=entity, name=current["features"]["name"], **path))
        result.update(members=members,count=len(members),unverified=sorted(unresolved))
        if unresolved:
            return result
    result["state"]="confirmed"
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(required=True,dest="cmd")
    build = sub.add_parser("build")
    build.add_argument("frames", type=Path)
    build.add_argument("events", type=Path)
    build.add_argument("index", type=Path)
    build.add_argument("--condition", default="K2")
    build.add_argument("--clip")
    build.add_argument("--aliases",type=Path)
    ask = sub.add_parser("ask")
    ask.add_argument("index",type=Path)
    ask.add_argument("questions",type=Path)
    ask.add_argument("answers",type=Path)
    ask.add_argument("--level",type=int,default=4)
    args = parser.parse_args()
    if args.cmd=="build":
        frame_rows=(f for f in lines(args.frames) if not args.clip or f["clip_id"]==args.clip)
        save(args.index, index_frames(frame_rows,lines(args.events),args.condition,
                                      load(args.aliases) if args.aliases else {}))
    else:
        idx = load(args.index)
        if idx["index_id"] != fingerprint({k:v for k,v in idx.items() if k!="index_id"}):
            raise ValueError("Modified index")
        save(args.answers,(query(idx,q,args.level) for q in lines(args.questions)),many=True)
