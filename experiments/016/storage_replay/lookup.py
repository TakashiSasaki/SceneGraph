"""Counterfactual timestamp/containment rules on the existing unreviewed scenario only."""
from collections import Counter
from observations import require


def before(events,clip,cutoff):
    return sorted((e for e in events if e["clip"]==clip and e["known_ns"]<=cutoff),
                  key=lambda e:(e["known_ns"],e["event_id"]))


def point(e):
    if e is None:
        return None
    return dict(id=e["event_id"],ns=e["known_ns"],frame=e["evidence"][-1],
                action=e["action"],place=e["endpoint"],basis=e["observation"])


def lookup(events,clip,entity,cutoff):
    """Return evidence and a conditional search lead. Do not extend hidden inventory by default."""
    require(entity in ("x","y") and isinstance(cutoff,int),"target required")
    rows=before(events,clip,cutoff)
    children=[e for e in rows if e["entity"]==entity and e["observation"]=="direct"]
    parent=[e for e in rows if e["entity"]=="p"]
    def latest(records,test):
        return next((e for e in reversed(records) if test(e)),None)
    child=children[-1] if children else None
    inside=latest(children,lambda e:e["endpoint"]=="@p")
    removed=latest(children,lambda e:e["action"]=="removed")
    parent_seen=latest(parent,lambda e:e["observation"] in ("direct","sighting"))
    parent_place=latest(parent,lambda e:e["observation"]=="direct")
    lead=latest(parent,lambda e:e["observation"] in ("direct","inferred"))
    access=latest(parent,lambda e:e["action"] in ("open","cover","partial_cover","press","access","re_access"))
    closed=latest(parent,lambda e:e["action"] in ("cover","partial_cover"))
    status="no_observation"
    if child:
        status=("with_parent" if child["endpoint"]=="@p" else "detached" if removed else "outside")
    follows=bool(status=="with_parent" and lead and lead["known_ns"]>child["known_ns"])
    stamp_wrong=bool(status=="with_parent" and parent_seen and parent_seen["known_ns"]>child["known_ns"])
    stale=bool(status=="detached" and inside and removed and removed["known_ns"]>inside["known_ns"])
    return dict(clip=clip,role=entity,at_ns=cutoff,scope="AI_fixture_only",reviewed=False,
                last_direct=point(child),last_inside=point(inside),
                child_age_ns=cutoff-child["known_ns"] if child else None,
                last_parent_seen=point(parent_seen),last_parent_place=point(parent_place),
                last_parent_access=point(access),last_parent_event=point(parent[-1] if parent else None),
                last_parent_cover=point(closed),last_relation_record=status,
                possible_parent_based_update=point(lead) if follows else None,
                membership_is_current=None,current_contents=None,actual_destination=None,
                sealed=None,confirmed_swap=None,exact_removal_ns=None,
                removal_interval=removed["interval_ns"] if removed else None,
                removal_frames=removed["evidence"] if removed else None,
                child_history=[point(e) for e in children],
                control_parent_time_too_new=stamp_wrong,control_old_membership=stale)


def history_grid(frames,events):
    """One row per unique observed instant and provisional child. Preserve pre-observation cutoffs."""
    roles=sorted({(e["clip"],e["entity"]) for e in events if e["entity"]!="p"})
    results=[]
    for clip,role in roles:
        times={v["head_relative_ns"] for v in frames.values() if v["segment"]==clip}
        final=lookup(events,clip,role,max(times))
        for now in sorted(times):
            data=lookup(events,clip,role,now)
            allowed={f for f,x in frames.items() if x["segment"]==clip and x["head_relative_ns"]<=now}
            filtered=[e for e in events if set(e["evidence"])<=allowed]
            require(lookup(filtered,clip,role,now)==data, "late assignment in historical index")
            naive=final["last_direct"]
            late=bool(naive and naive["ns"]>now)
            results.append(dict(**data,audit_latest_uses_future=late,
                                audit_latest_late_ns=naive["ns"]-now if late else None))
    return results


def boundaries(events):
    """For each interval, cut one nanosecond before its endpoint and at the endpoint."""
    stats=Counter()
    for e in events:
        low,high=e["interval_ns"]
        require(low<=high==e["known_ns"] and e["exact_move_ns"] is None and not e["physical_ground_truth"],
                "event quality")
        visible=lambda t:e["event_id"] in {u["event_id"] for u in before(events,e["clip"],t)}
        require(not visible(high-1) and visible(high),"boundary")
        if low<high:
            require(not visible(low) and not visible((low+high)//2),"action before observation")
            stats["intervals"]+=1
        else:
            stats["points"]+=1
        stats["events"]+=1
        if e["action"]=="removed":
            src,dst=[lookup(events,e["clip"],e["entity"],t) for t in (high-1,high)]
            require(src["last_relation_record"]=="with_parent" and dst["last_relation_record"]=="detached"
                    and not dst["possible_parent_based_update"],"removal did not detach")
            stats["removals"]+=1
    return stats


def summarize(grid):
    return dict(rows=len(grid),roles=len({(x["clip"],x["role"]) for x in grid}),
                before_first=sum(not x["last_direct"] for x in grid),
                newer_parent=sum(x["control_parent_time_too_new"] for x in grid),
                detached=sum(x["control_old_membership"] for x in grid),
                future_from_final=sum(x["audit_latest_uses_future"] for x in grid),
                lead_after_last=sum(bool(x["possible_parent_based_update"]) for x in grid))
