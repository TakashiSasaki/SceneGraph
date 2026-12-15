"""Strict per-question scoring against the event *at each cited frame*, never a global majority ID."""
from collections import Counter,defaultdict

from snapshot import check
from alignment import sample_state
import bridge
from history import norm,parsed

LIMITS = {"q02":"alias_not_drawn","q03":"mark_not_drawn","q05":"coverage_not_attested",
          "q06":"coverage_not_attested","q09":"occluded","q10":"absence_needs_coverage"}


def availability(q,g,frames,selected,predictions,caption=False):
    required = {q["at_ms"]}
    for option in g.get("acceptable",[]):
        for group in option["evidence"]:
            check(group["start_ms"]==group["end_ms"], "expected exact-time evidence")
            required.add(group["start_ms"])
    by_time = {f["t_ms"]:sample_state(f["frame_id"],selected,predictions) for f in frames
               if f["t_ms"]<=q["at_ms"]}
    check(required<=set(by_time),"unknown fixture time")
    needed = {str(t):by_time[t] for t in sorted(required)}
    prefix = Counter(by_time.values())
    status = "ready"
    if "not_sampled" in needed.values():
        status = "not_sampled"
    elif "pending" in needed.values():
        status = "pending"
    elif "failed" in needed.values():
        status = "failed"
    elif prefix["pending"]:
        status = "incomplete_prefix"
    elif caption:
        status = "caption_only"
    return dict(gate=status,required=needed,prefix=dict(prefix))


class Judge:
    def __init__(self,frames,truth,index,assignment):
        self.fids = {f["t_ms"]:f["frame_id"] for f in frames}
        self.truth = truth
        self.index = index
        self.assignment = assignment
        self.events = {r["event_id"]:r for group in index["entities"].values() for r in group}
        self.found = {(e["frame_id"],assignment[k]):e for k,e in self.events.items() if k in assignment}
        check(len(self.found)==len(assignment), "invalid event alignment")

    def world(self,time):
        return self.truth[self.fids[time]]

    def route(self,identity,time):
        ordered = []
        while identity:
            check(identity not in ordered,"cycle in fixture")
            ordered.append(identity)
            identity = self.world(time)[identity].get("parent_id")
        return ordered

    def resolve(self,link):
        return self.assignment.get(link.get("event_id"))

    def linked(self,link,now):
        event = self.events.get(link.get("event_id"))
        return bool(event and all(link.get(k)==event.get(k) for k in
                   ("frame_id","entity_id","t_ms","bbox","parent_id","relation","evidence_ids"))
                    and event["t_ms"]<=now and event.get("knowledge_ms",event["t_ms"])<=now
                    and event["evidence_ids"]==[event["frame_id"]] and event.get("bbox")
                    and self.fids.get(event["t_ms"])==event["frame_id"])

    def mixed(self,track,now):
        ids = {self.assignment[e["event_id"]] for e in self.index["entities"].get(track,[])
               if e["t_ms"]<=now and e["event_id"] in self.assignment}
        return len(ids)>1

    def audit_path(self,choice,identity,time):
        """links are child-to-root. Advertised paths are root-to-parent."""
        links = choice.get("links",[])
        route = self.route(identity,time)
        actual = [self.resolve(z) for z in links]
        names = [norm(self.world(time)[k]["features"]["name"]) for k in reversed(route[1:])]
        truth_rel = [self.world(time)[k]["relation"] for k in route]
        same_time = bool(links) and all(z["t_ms"]==time for z in links)
        linked = bool(links) and all(self.linked(z,time) for z in links)
        valid = linked and all(self.events[z["event_id"]].get("status","observed")=="observed"
                  and self.events[z["event_id"]].get("valid_until_ms",time+1)>time for z in links)
        ids = [z["entity_id"] for z in links]
        chain = bool(links) and all(z.get("parent_id")==parent for z,parent in
                    zip(links,ids[1:]+[None])) and choice.get("path_ids")==ids[:0:-1]
        own = bool(links) and (choice.get("entity_id",ids[0])==ids[0])
        checks = dict(identity=bool(actual) and actual[0]==identity and own,
                      path_ids=actual[1:]==route[1:] and chain,
                      path_names=list(map(norm,choice.get("path",[])))==names,
                      relations=[z.get("relation") for z in links]==truth_rel,
                      unmixed=bool(ids) and not any(self.mixed(k,time) for k in ids),
                      time=same_time,evidence=valid and actual==route,
                      no_issue=not choice.get("issues"))
        return dict(**checks,strict=all(checks.values()),expected=route,assigned=actual,
                    issues=choice.get("issues",[]),links=links)

    def scope(self,q):
        target = norm(q.get("scope_name",parsed(q)["target"]))
        candidates = [k for k,g in self.world(q["at_ms"]).items()
                      if norm(g["features"]["name"])==target]
        check(len(candidates)==1,"non-unique scripted scope")
        return candidates[0]

    def location(self,answer,q,g,result):
        option, = g["acceptable"]
        identity, = option["ids"]
        time,finish = option["seen"]
        check(time==finish,"inexact answer time")
        need = self.route(identity,time)
        expected = {(time,k) for k in need}
        if "before" in option:
            expected.update((q["from_ms"],k) for k in self.route(identity,q["from_ms"]))
        check(expected=={(e["start_ms"],e["ids"][0]) for e in option["evidence"]},
              "fixture path and evidence disagree")
        for t,names in [(time,option["path"])]+(
                [(q["from_ms"],option["before"])] if "before" in option else []):
            check([self.world(t)[k]["features"]["name"] for k in reversed(self.route(identity,t)[1:])]==names,
                  "fixture names differ")
        observed = self.found.get((self.fids[time],identity))
        result.update(target_matched=bool(observed),
                      all_required_matched=all((self.fids[t],k) in self.found for t,k in expected))
        if "before" in option:
            old = self.found.get((self.fids[q["from_ms"]],identity))
            result.update(origin_matched=bool(old),same_track=bool(old and observed and
                          old["entity_id"]==observed["entity_id"]))
        checks = []
        for choice in answer["ranked"][:3]:
            row = self.audit_path(choice,identity,time)
            row["time"] &= choice["last_seen_ms"]==time
            row["last_seen_ms"] = choice["last_seen_ms"]
            found = self.events.get(choice["links"][0]["event_id"],{}) if choice["links"] else {}
            features = found.get("features",{})
            row["attributes"] = all(norm(features.get(k,""))==norm(v) for k,v in q.get("filter",{}).items())
            if q["query_id"].endswith("q02"):
                names = [features.get("name",""),*features.get("aliases",[])]
                row["attributes"] &= parsed(q)["target"] in set(map(norm,names))
            row["strict"] &= row["time"] and row["attributes"]
            if "before" in option:
                before = self.audit_path(choice.get("before",{}),identity,q["from_ms"])
                row["before"] = before
                row["strict"] &= bool(before["strict"] and before["links"][0]["entity_id"]==choice["entity_id"])
            checks.append(row)
        result["top"] = checks
        result["top3"] = answer["state"]=="confirmed" and any(c["strict"] for c in checks)
        result["ok"] = bool(checks and answer["state"]=="confirmed" and checks[0]["strict"])

    def contents(self,answer,q,g,result):
        scope,t = self.scope(q),q["at_ms"]
        target = self.found.get((self.fids[t],scope))
        scope_check = self.audit_path(answer["ranked"][0],scope,t) if answer["ranked"] else {}
        expected = set(g["members"])
        mapped,strict = set(),set()
        members = []
        for item in answer.get("members",[]):
            first = item["links"][0] if item.get("links") else {}
            ident = self.resolve(first)
            evidence = {}
            if ident in expected:
                mapped.add(ident)
                evidence = self.audit_path(item,ident,t)
                if evidence["strict"]:
                    strict.add(ident)
            members.append(dict(track=item["entity_id"],assigned=ident,check=evidence))
        n = len(members)
        tp = len(strict)
        count = len(expected)
        result.update(list_type=g["list_type"],scope=scope_check,scope_id=scope,
                      target_matched=bool(target),scope_complete=bool(target and target.get("coverage")=="complete"),
                      members=members,expected_members=sorted(expected),actual=n,
                      id_tp=len(mapped),tp=tp,fp=n-tp,fn=count-tp,
                      count_error=abs(n-count),f1=2*tp/(n+count) if n+count else None)
        result["ok"] = bool(answer["state"]=="confirmed" and result["scope_complete"]
                            and scope_check.get("strict") and strict==expected and n==count)

    def reject(self,answer,q,g,result):
        t = q["at_ms"]
        if g["state"]=="absent":
            key = self.scope(q)
            evidence = answer.get("scope_evidence",{})
            found = self.found.get((self.fids[t],key))
            result.update(scope_id=key,target_matched=bool(found),scope_evidence=evidence,
                          scope_complete=bool(found and found.get("coverage")=="complete"))
            result["ok"] = bool(answer["state"]=="absent" and result["scope_complete"] and
                    self.linked(evidence,t) and self.resolve(evidence)==key and evidence["t_ms"]==t
                    and not self.mixed(evidence["entity_id"],t))
        else:
            check(g["state"]=="unknown","unrecognized state")
            closure = self.found.get((self.fids[t],q["scene_id"]+".room"))
            choice = answer["ranked"][0] if answer["ranked"] else {}
            last = choice["links"][0] if choice.get("links") else {}
            result.update(cover_observed=bool(closure and closure.get("coverage")=="closed"),
                          cover_event=closure["event_id"] if closure else None,
                          old_target=bool(self.linked(last,t) and last["t_ms"]<t and
                                          self.resolve(last)==q["scene_id"]+".piece0"),
                          issues=choice.get("issues",[]))
            result["ok"] = bool(answer["state"]=="unknown" and result["cover_observed"] and
                                result["old_target"] and {"hidden","expired"}&set(result["issues"]))

    def evaluate(self,q,g,answer,gate):
        check(answer["at_ms"]==q["at_ms"]==g["at_ms"] and
              answer["query_id"]==q["query_id"]==g["query_id"],"answer/time mismatch")
        family = q["query_id"].split("-")[1]
        item = dict(query_id=q["query_id"],scene=q["scene_id"],family=family,
                    limitation=LIMITS.get(family),at_ms=q["at_ms"],expected=g["state"],
                    state=answer["state"],state_match=answer["state"]==g["state"],
                    candidates=len(answer["ranked"]),ok=False,**gate)
        if item["gate"]=="ready":
            if "acceptable" in g:
                self.location(answer,q,g,item)
            elif "members" in g:
                self.contents(answer,q,g,item)
            else:
                self.reject(answer,q,g,item)
        else:
            item["state_match"] = None
        item["diagnosis"] = diagnose(item)
        return item


def diagnose(item):
    if item["gate"]!="ready":
        return item["gate"]
    if item["ok"]:
        return "strict_match"
    if item["expected"]=="unknown":
        return "unknown_without_support" if item["state"]=="unknown" else "occluded_state_mismatch"
    best = (item.get("top") or [item.get("scope",{})])[0]
    if best.get("assigned") and best["assigned"][0] and not best.get("identity"):
        return "different_entity"
    if item.get("target_matched") is False:
        return "target_not_aligned"
    if item.get("origin_matched") is False:
        return "origin_not_aligned"
    if item.get("same_track") is False:
        return "session_split"
    if item["expected"]=="absent":
        return "absence_unverified" if not item["scope_complete"] else "absence_mismatch"
    if not item["candidates"]:
        return "no_search_result"
    if item["state"]=="ambiguous":
        return "ambiguous"
    if best.get("identity") is False:
        return "unassigned_result"
    if best.get("unmixed") is False:
        return "mixed_track"
    if best.get("time") is False:
        return "wrong_time"
    if best.get("attributes") is False:
        return "attribute_unverified"
    if item.get("all_required_matched") is False:
        return "missing_route_box"
    if not best.get("path_ids") or not best.get("path_names") or not best.get("relations"):
        return "path_or_relation"
    if "list_type" in item:
        return "scope_unverified" if not item["scope_complete"] else "contents_mismatch"
    if not best.get("evidence"):
        return "evidence_missing"
    return "unconfirmed_or_origin"
