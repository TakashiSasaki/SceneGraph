"""Read-only A16 panels. Hold the frame schedule, response gates and matching fixed."""
from collections import Counter,defaultdict
from hashlib import sha256

from interventions import (ARMS,check,blob,bridge,history,alignment,auxiliary,project,alter,retrack,delta,
                           slots,literal,structured,Judge,availability)
from snapshot import CONDITIONS
from diagnose import scores

PANELS = {"original80":80,"aux900":40}


def decision(answer):
    """Ignore digest, parsed flags and the exact coordinates when comparing retrieval decisions."""
    best = (answer.get("ranked") or [{}])[0]
    return dict(state=answer["state"],unresolved=answer.get("scope_unresolved",False),
                ranked=[[l["event_id"] for l in c["links"]] for c in answer.get("ranked",[])],
                issues=best.get("issues",[]),before=[l["event_id"] for l in best.get("before",{}).get("links",[])],
                members=sorted(c["links"][0]["event_id"] for c in answer.get("members",[]) if c["links"]),
                absence=answer.get("scope_evidence",{}).get("event_id"))


def grade(index,assignment,fs,truth,qs,targets,gates,arm):
    judge = Judge(fs,truth,index,assignment)
    for q in qs:
        key = q["query_id"]
        query = structured(q) if arm=="parsed" else literal(q) if arm=="literal" else q
        check("scope" not in query,"reference ID in query")
        if gates[key]["gate"]=="ready":
            answer = bridge.answer(index,query,4)
            check(answer["at_ms"]==q["at_ms"],"clock changed")
            actual = decision(answer)
        else:
            answer = dict(query_id=key,at_ms=q["at_ms"],state="unscored",ranked=[])
            actual = None
        result = judge.evaluate(q,targets[key],answer,gates[key])
        result.update(decision=actual,slots=slots(query),slots_agree=slots(query)==slots(structured(q)))
        yield result


def panel(frames,selected,raw,truth,qs,targets):
    grouped = defaultdict(list)
    for q in qs:
        grouped[q["at_ms"]].append(q)
    output = defaultdict(list)
    patches = []
    for t,items in sorted(grouped.items()):
        # Build a true prefix. Even the tracker and the evaluation mapping cannot access later frames.
        fs = [dict(f,through_ms=t) for f in frames if f["t_ms"]<=t]
        subset = {f["frame_id"] for f in fs}&selected
        batch = {fid:raw[fid] for fid in subset if fid in raw}
        gates = {q["query_id"]:availability(q,targets[q["query_id"]],fs,subset,batch) for q in items}
        active = any(g["gate"]=="ready" for g in gates.values())
        if active:
            available = [f for f in fs if f["frame_id"] in subset]
            baseline,_,_ = bridge.convert(available,batch,"features")
            original = blob(baseline)
            mapping,_ = alignment(fs,truth,baseline,subset,batch)
            channels = project(baseline,mapping,truth)
        else:
            baseline,original,mapping,channels = [],blob([]),{},project([],{},truth)
        indexes = {}
        for arm in ARMS:
            if arm=="box_retrack" and active:
                events = retrack(available,batch,channels["box"])
                projected = alter(baseline,channels,"box",t)
                check([e["bbox"] for e in events]==[e["bbox"] for e in projected],"different corrected boxes")
            else:
                events = alter(baseline,channels,arm,t) if arm!="box_retrack" else []
            change = delta(baseline,events,arm)
            changed = bool(change["events"])
            if arm=="base" or changed:
                idx = history.index_frames(fs,events,"K3")
            else:
                idx = indexes["base"]
            if arm in ("parsed","literal"):
                check(idx["index_id"]==indexes["base"]["index_id"],"changed retrieval index")
            if arm=="base":
                indexes[arm] = idx
            if active:
                patches.append(dict(scene=fs[0]["scene_id"],at_ms=t,arm=arm,observations=len(events),
                            matched=len(mapping),index_id=idx["index_id"],**change))
            output[arm].extend(grade(idx,mapping,fs,truth,items,targets,gates,arm))
        check(blob(baseline)==original,"baseline was mutated")
    return output,patches


def paired(left,right):
    check(len(left)==len(right) and len({r["query_id"] for r in left})==len(left),"different panels")
    counts = Counter()
    transitions = Counter()
    cases = []
    for x,y in zip(left,right,strict=True):
        check(all(x[k]==y[k] for k in ("query_id","gate","at_ms","required","prefix")),"gates changed")
        counts["planned"] += 1
        if x["slots"]!=y["slots"]:
            counts["changed_slots"] += 1
        if x["gate"]!="ready":
            continue
        counts["ready"] += 1
        a,b = x["ok"],y["ok"]
        counts["both" if a and b else "gain" if b else "loss" if a else "neither"] += 1
        counts["changed_state"] += x["state"]!=y["state"]
        counts["changed_decision"] += x["decision"]!=y["decision"]
        counts["changed_diagnosis"] += x["diagnosis"]!=y["diagnosis"]
        transitions[x["diagnosis"]+"->"+y["diagnosis"]] += 1
        if x["decision"]!=y["decision"] or x["diagnosis"]!=y["diagnosis"] or a!=b:
            cases.append(dict(query_id=x["query_id"],at_ms=x["at_ms"],before=x["diagnosis"],
                              after=y["diagnosis"],from_state=x["state"],to_state=y["state"]))
    return dict(counts=counts,transitions=transitions,cases=cases)


def compact(results):
    item = scores(results)
    item.update(slots_agree=sum(r["slots_agree"] for r in results))
    return item


def summarize(tag,groups,patches):
    comparisons,summary = {},{}
    for arm,records in groups.items():
        check(len(records)==PANELS[tag],"question count drift")
        summary[arm] = compact(records)
        counts = Counter()
        for p in patches:
            if p["arm"]==arm:
                counts["prefixes"] += 1
                counts["observations"] += p["observations"]
                counts["matched"] += p["matched"]
                counts["changed_events"] += p["events"]
                counts.update(p["fields"])
        summary[arm]["edits_over_prefixes"] = counts
        if arm!="base":
            comparisons["base->"+arm] = paired(groups["base"],records)
    for a,b in (("box","box_retrack"),("window","history"),("coverage","history"),("literal","parsed")):
        comparisons[a+"->"+b] = paired(groups[a],groups[b])
    return dict(arms=summary,paired=comparisons)


def analyze(fs,selected,predictions,truth,questions,answers):
    check(set(predictions)==set(CONDITIONS),"unexpected conditions")
    spans = []
    for sid in sorted({f["scene_id"] for f in fs}):
        frames = sorted((f for f in fs if f["scene_id"]==sid),key=lambda x:x["t_ms"])
        qs = [q for q in questions if q["scene_id"]==sid]
        rows,targets = auxiliary(frames,truth,qs,answers)
        spans.append((frames,qs,rows,targets))
    data,counts,records,edits = {},[],[],[]
    for c,raw in predictions.items():
        data[c] = dict(selected=len(selected),received=len(raw),outcomes=Counter(r["outcome"] for r in raw.values()),
                       supported=not c.startswith("R0"))
        if c.startswith("R0"):
            continue
        entry = data[c]
        frozen = sha256(blob(raw)).digest()
        counters = Counter()
        for frames,_,_,_ in spans:
            available = [f for f in frames if f["frame_id"] in selected]
            events,_,_ = bridge.convert(available,raw,"features")
            _,stats = alignment(frames,truth,events,selected,raw)
            for r in stats:
                counters[r["gate"]] += 1
                if r["gate"]=="ready":
                    counters.update({k:v for k,v in r.items() if k not in ("frame_id","scene","t_ms","gate")})
                counts.append(dict(condition=c,**r))
        entry["observations"] = counters
        for tag in PANELS:
            aggregates = defaultdict(list)
            changes = []
            for frames,qs,aux,targets in spans:
                if tag=="original80":
                    result,corrections = panel(frames,selected,raw,truth,qs,answers)
                else:
                    result,corrections = panel([f for f in frames if f["t_ms"]==900],
                                               selected,raw,truth,aux,targets)
                for arm,rows in result.items():
                    aggregates[arm].extend(rows)
                    records.extend(dict(panel=tag,condition=c,arm=arm,**r) for r in rows)
                changes.extend(corrections)
            edits.extend(dict(panel=tag,condition=c,**p) for p in changes)
            entry[tag] = summarize(tag,aggregates,changes)
        check(sha256(blob(raw)).digest()==frozen,"modified source prediction")
    return data,counts,records,edits
