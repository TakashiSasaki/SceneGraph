"""AI-authored test fixture, isolated from actual prediction replay."""
from __future__ import annotations

from collections import Counter,defaultdict
import csv

from replay import HERE,MEDIA,NS,log,permitted

NOTICE = dict(source_type="AI_provisional_scenario",physical_ground_truth=False,requires_review=True)
TARGETS = {
    "u01":("x","x","x"),"u02":("x","x","x"),"u03":("x","x","x"),
    "u04":("x","y","y"),"u05":("y","y","x")
}
LABELS = {
    "u01":dict(x="黄褐色の小片",p="青緑の容器"),
    "u02":dict(x="白い中身",p="丸い容器"),
    "u03":dict(x="黄緑の細切り",p="青緑の容器"),
    "u04":dict(x="透明な持ち手付き容器",y="赤いキャップの白いボトル",p="壁際の段ボール"),
    "u05":dict(x="小瓶候補A",y="小瓶候補B",p="青い縁の袋")
}


def fixtures(frames):
    path = MEDIA/"observations.jsonl"
    if log.sha(path)!="01fce6632bead7d48acfb0f1ea671620c68dc8656aace97f79fb562e163cd41f":
        raise ValueError("annotation drift")
    ids = {}
    for x in log.stream_rows(path):
        f = frames[x["frame_id"]]
        if (x["physical_ground_truth"] is not False or f["head_relative_ns"]!=x["head_relative_ns"]
                or f["segment"]!=x["segment"] or f["camera_id"]!=x["camera_id"]):
            raise ValueError("unknown note")
        ids[x["segment"],x["camera_id"][0].upper()+str(x["ordinal"])] = f
    events = []
    with (HERE/"annotations.tsv").open(encoding="utf8") as stream:
        for i,row in enumerate(csv.DictReader(stream,delimiter="\t"),1):
            clip,entity = row["clip"],row["entity"]
            a,b = [ids[clip,row[k]] for k in ("from","to")]
            lo,hi = a["head_relative_ns"],b["head_relative_ns"]
            if (lo>hi or entity not in LABELS[clip] or row["observation"] not in
                    ("direct","sighting","inferred","unknown") or row["endpoint"]=="@"+entity):
                raise ValueError("invalid annotation")
            refs = list(dict.fromkeys([a["frame_id"],b["frame_id"]]))
            events.append(dict(**NOTICE,**row,event_id=f"test-{i:02d}",evidence=refs,known_ns=hi,
                         interval_ns=[lo,hi],exact_move_ns=None))
    return sorted(events,key=lambda e:(e["known_ns"],e["event_id"]))


def stamp(e):
    if not e:
        return None
    return dict(event_id=e["event_id"],at_ns=e["known_ns"],frame=e["evidence"][-1],
                endpoint=e["endpoint"],action=e["action"])


def state(events):
    by_entity = defaultdict(dict)
    for e in events:
        current = by_entity[e["entity"]]
        obs = e["observation"]
        if obs in ("direct","sighting"):
            current["last_sight"] = e
        if obs=="direct":
            current["direct_location"] = e
            current["candidate_location"] = e
        elif obs=="inferred":
            current["candidate_location"] = e
        current["last_event"] = e
    return by_entity


def point_in_time(q,events):
    segment = q["segment"]
    target = TARGETS[segment][int(q["query_id"][-1])-1]
    if any(e["known_ns"]>q["at_ms"]*NS or e["clip"]!=segment for e in events):
        raise ValueError("future fixture")
    current = state(events)
    snapshot = {k:{field:stamp(e) for field,e in row.items()} for k,row in current.items()}
    child = current[target]
    parent = current["p"]
    direct = child.get("direct_location")
    dst = parent.get("candidate_location")
    path,derived,assumptions = [],None,[]
    if direct:
        endpoint = direct["endpoint"]
        path = [endpoint]
        if endpoint=="@p" and dst:
            path.append(dst["endpoint"])
            if dst["known_ns"]>direct["known_ns"] or dst["observation"]=="inferred":
                derived = stamp(dst)
                assumptions.append("continuity_of_contents")
            if parent["last_event"]["observation"]=="unknown":
                assumptions.append("parent_obscured")
            if dst["action"] in ("passage","held") or "手元" in dst["endpoint"]:
                assumptions.append("placement_unconfirmed")
        if endpoint!="@p" and any(e["entity"]==target and e["action"]=="removed" for e in events):
            assumptions.append("former_container_detached")
    return dict(**NOTICE,query_id=q["query_id"],at_ms=q["at_ms"],scenario_target=target,
                label=LABELS[segment][target],snapshot=snapshot,last_sight=stamp(child.get("last_sight")),
                last_direct_location=stamp(direct),container_sight=stamp(parent.get("last_sight")),
                inferred_from_parent=derived,search_path=path,flags=assumptions,
                past_events=[e["event_id"] for e in events],current_physical_location=None)


def run(frames,prompts):
    events = fixtures(frames)
    snapshots = []
    for q in prompts.values():
        full = [e for e in events if e["clip"]==q["segment"]]
        end = q["at_ms"]*NS
        retrospect = point_in_time(q,[e for e in full if e["known_ns"]<=end])
        allow = permitted(frames,q)
        # Do not reveal endpoints of an unfinished interval or its eventual outcome.
        rebuilt = point_in_time(q,[e for e in full if set(e["evidence"])<=set(allow)])
        if retrospect!=rebuilt:
            raise ValueError("different as-of fixture state")
        withheld = [e["event_id"] for e in full if e["interval_ns"][0]<=end<e["known_ns"]]
        snapshots.append(dict(**rebuilt,retrospective_state_sha256=log.digest(retrospect),
                              rebuilt_state_sha256=log.digest(rebuilt),audit_only_open_intervals=withheld))
    counts = dict(**NOTICE,events=len(events),actions=Counter(e["action"] for e in events),
                  questions=len(snapshots),identical=len(snapshots),
                  withheld_intervals=sum(len(r["audit_only_open_intervals"]) for r in snapshots),
                  continuity=sum(bool(r["inferred_from_parent"]) for r in snapshots),
                  detached=sum("former_container_detached" in r["flags"] for r in snapshots))
    return counts,events,snapshots
