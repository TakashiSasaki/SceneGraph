"""A11/A12 replay on stored predictions. This module never imports AI annotations."""
from __future__ import annotations

from collections import Counter,defaultdict
from copy import deepcopy
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
MEDIA = BASE/"storage_media"
sys.path[:0] = [str(BASE),str(BASE.parent/"015")]
import bridge
import sg_log as log

R2 = ("R2-D","R2-cap12","R2-geo","R2-low")
NS = 1_000_000
FIXED = {
    "sample_frames.jsonl":"b4b3fb80bd7f79e770e851e0b24a47e68771ee760f3f841de1cd9f84b6ca3821",
    "queries.jsonl":"75e8ba5decbdde2581a777aad31fe3ac3cbcc642718cf16cb9a92d28aed890a5",
}
STUDIES = {
    "storage-qa-v1":"e03216caf7b44ccf81214bc8bf1cfc13ab5d12a7b0520924946c0c85f713d728",
    "storage-qa-v2":"063bca8541b8379956ac355a2b96e2a24e755f759a59eeca9488af8a7a6619ea",
}


def indexed(rows,key):
    out = {}
    for row in rows:
        if row[key] in out:
            raise ValueError("duplicate "+key)
        out[row[key]] = row
    return out


def load():
    if any(log.sha(MEDIA/name)!=expected for name,expected in FIXED.items()):
        raise ValueError("time or query drift")
    frames = indexed(log.stream_rows(MEDIA/"sample_frames.jsonl"),"frame_id")
    prompts = indexed(log.stream_rows(MEDIA/"queries.jsonl"),"query_id")
    for f in frames.values():
        f["segment"] = f["clip_id"].split("_")[0]
        if log.sha(log.ROOT/f["path"])!=f["sha256"]:
            raise ValueError("image drift")
    if len(frames)!=59 or len(prompts)!=15:
        raise ValueError("wrong scope")
    return frames,prompts


def permitted(frames,q,head_only=False):
    return {fid:f for fid,f in frames.items() if f["segment"]==q["segment"]
            and 0<=f["head_relative_ns"]<=q["at_ms"]*NS and (not head_only or f["camera_id"]=="head")}


def response(folder,task,artifacts):
    a = artifacts[task["response_artifact_id"]]
    path = folder/a["path"]
    if log.sha(path)!=a["sha256"] or a["attempt_id"]!=task["selected_attempt_id"]:
        raise ValueError("response checksum")
    record = log.read(path)
    if record["outcome"]!=task["outcome"] or record["request_sha256"]!=task["request_sha256"]:
        raise ValueError("response provenance")
    return record["result"],path


def dino_source(frames):
    folder = BASE/"runs/storage-v1"
    # Only use the four complete groups, even if the parent adds new conditions.
    rows = [r for r in log.stream_rows(folder/"predictions.jsonl") if r["condition"] in R2]
    tasks = {r["task_id"]:r for r in log.stream_rows(folder/"tasks.jsonl")}
    artifacts = {r["artifact_id"]:r for r in log.stream_rows(folder/"artifacts.jsonl")}
    groups = {c:{} for c in R2}
    sources = set()
    for r in rows:
        fid,c = r["frame_id"],r["condition"]
        if fid in groups[c] or r["run_id"]!="storage-v1" or r["outcome"]!="ok":
            raise ValueError("bad R2 record")
        f = frames[fid]
        if any(f[k]!=r[k] for k in ("sha256","id","time_s","t_ms","clip_id")):
            raise ValueError("wrong pixels or clock")
        t = tasks[r["task_id"]]
        raw,path = response(folder,t,artifacts)
        if (path!=folder/r["source_ref"] or t["unit_id"]!=f["id"]
                or r["nodes"]!=raw["nodes"] or r["edges"]!=raw.get("edges",[])):
            raise ValueError("changed graph")
        stack = [t]
        while stack:
            upstream = stack.pop()
            if upstream["unit_id"]!=f["id"] or upstream["outcome"]!="ok":
                raise ValueError("different frame in the detection chain")
            if upstream["task_id"] in sources:
                continue
            response(folder,upstream,artifacts)
            if not upstream["parent_task_ids"] and upstream["input_artifact_ids"]!=[f["sha256"]]:
                raise ValueError("detector source")
            sources.add(upstream["task_id"])
            stack.extend(tasks[x] for x in upstream["parent_task_ids"])
        groups[c][fid] = r
    ids = {r["frame_id"] for n in ("inputs","wrist_inputs")
           for r in log.stream_rows(MEDIA/(n+".jsonl"))}
    if len(ids)!=54 or any(set(g)!=ids for g in groups.values()):
        raise ValueError("incomplete R2 groups")
    return groups,dict(conditions=list(R2),predictions=len(rows),upstream_and_graph_tasks=len(sources),
                       input_sha256=log.digest(sorted(rows,key=lambda a:a["task_id"])))


def track(frames,predictions,reverse=False):
    # bridge.convert uses a 1,500 ms within-camera window. Keep that baseline;
    # eligibility and final event evidence always use the original nanoseconds.
    batch = {k:p for k,p in predictions.items() if k in frames}
    selected = [dict(frames[k],t_ms=(-1 if reverse else 1)*frames[k]["t_ms"]) for k in batch]
    events,_,issues = bridge.convert(selected,batch,"features")
    out = []
    previous = {}
    for e in events:
        fid = e["frame_id"]
        when = frames[fid]["head_relative_ns"]
        item = dict(event=e["event_id"],track=e["entity_id"],frame=fid,seen_ns=when,
                    kind=e["kind"],label=e["features"]["name"],bbox=e["bbox"],
                    read_text=e["features"].get("text"),parent=e.get("parent_id"),edge=e.get("relation"))
        old = previous.get(item["track"])
        if old:
            item["previous"] = old["event"]
            # Screen movement is not evidence of a physical relocation.
            dist = max(abs(sum(item["bbox"][i::2])-sum(old["bbox"][i::2]))/2 for i in range(2))
            item["box_center_linf"] = round(dist,6)
            item["interval_ns"] = sorted([old["seen_ns"],when])
            if old["parent"] and item["parent"] and old["parent"]!=item["parent"]:
                item["parent_conflict"] = True
        previous[item["track"]] = item
        out.append(item)
    return sorted(out,key=lambda e:(e["seen_ns"],e["event"])),issues


def retrospective_ids(backward,limit):
    # Proposed identity only. Never promote a later label, parent, or bounding box.
    groups = defaultdict(list)
    for e in backward:
        groups[e["track"]].append(e)
    return [dict(review_alias=k,prior=[r["event"] for r in group if r["seen_ns"]<=limit],
                 later_support=[r["event"] for r in group if r["seen_ns"]>limit],
                 known_ns=group[-1]["seen_ns"])
            for k,group in groups.items() if group[0]["seen_ns"]<=limit<group[-1]["seen_ns"]]


def current_records(events):
    """Retain the clocks of actual detections and geometry proposals separately."""
    tracks = defaultdict(list)
    for item in events:
        tracks[item["track"]].append(item)
    records = []
    for key,series in sorted(tracks.items()):
        last = series[-1]
        related = [e for e in series if e["parent"]]
        edge = related[-1] if related else None
        container = tracks[edge["parent"]][-1] if edge else None
        records.append(dict(track_id=key,last_detection_ns=last["seen_ns"],last_detection=last["event"],
                       last_geometry_ns=edge["seen_ns"] if edge else None,
                       last_geometry_event=edge["event"] if edge else None,
                       proposed_parent=edge["parent"] if edge else None,
                       parent_last_detection_ns=container["seen_ns"] if container else None,
                       parent_later_than_geometry=bool(edge and container["seen_ns"]>edge["seen_ns"]),
                       last_box_pair_ns=last.get("interval_ns"),physical_location_time_ns=None,
                       confirmed_removal_time_ns=None))
    return records


def dino_comparison(frames,prompts):
    predictions,meta = dino_source(frames)
    stats,comparisons,records = {},[],[]
    for condition,batch in predictions.items():
        c = Counter()
        for clip in sorted({q["segment"] for q in prompts.values()}):
            selected = {fid:f for fid,f in frames.items() if f["segment"]==clip}
            fwd,issues = track(selected,batch)
            rev,_ = track(selected,batch,True)
            if {e["event"] for e in fwd}!={e["event"] for e in rev}:
                raise ValueError("two different event sets")
            records += [dict(condition=condition,segment=clip,**e) for e in fwd]
            c.update(dict(nodes=len(fwd),tracks=len({e["track"] for e in fwd}),
                          links=sum("previous" in e for e in fwd),
                          container_links=sum(e["kind"]=="container" and "previous" in e for e in fwd),
                          parent_changes=sum(bool(e.get("parent_conflict")) for e in fwd),
                          inside=sum(e["edge"]=="inside" for e in fwd),ocr=sum(bool(e["read_text"]) for e in fwd),
                          container_shift=sum(e["kind"]=="container" and e.get("box_center_linf",0)>=0.05
                                              for e in fwd),bridge_warnings=sum(issues.values())))
            for q in prompts.values():
                if q["segment"]!=clip:
                    continue
                limit = q["at_ms"]*NS
                cutoff = permitted(selected,q)
                # Independently rebuild the association state before the limit.
                rebuilt,_ = track(cutoff,{fid:batch[fid] for fid in cutoff if fid in batch})
                past = [r for r in fwd if r["seen_ns"]<=limit]
                late = retrospective_ids(rev,limit)
                snapshots = current_records(rebuilt)
                if past!=rebuilt or current_records(past)!=snapshots or any(e["frame"] not in cutoff for e in rebuilt):
                    raise ValueError("future changes early R2 observations")
                comparisons.append(dict(query_id=q["query_id"],at_ms=q["at_ms"],condition=condition,
                    prior_nodes=len(past),excluded_nodes=len(fwd)-len(past),late_identity_candidates=late,
                    track_snapshots=len(snapshots),track_state_sha256=log.digest(snapshots),
                    linked_parent_later=sum(e["parent_later_than_geometry"] for e in snapshots),
                    retrospective_location_sha256=log.digest(past),rebuilt_sha256=log.digest(rebuilt)))
                c.update(dict(queries=1,matching=1,later_nodes=len(fwd)-len(past),
                              queries_with_later_nodes=int(len(fwd)>len(past)),late_ids=len(late),
                              queries_with_late_id=int(bool(late))))
        stats[condition] = c
    return dict(**meta,stats=stats),comparisons,records


# A "known" time denotes the latest evidence consumed, in the recording's clock.
# All models were run offline. The separate journal event sequence is audited too.
def guard(packet,q,frames,expected_request,expected_panel):
    limit = q["at_ms"]*NS
    if packet["request"]!=expected_request or packet["panel"]!=expected_panel:
        raise ValueError("cache key")
    if packet["query_id"]!=q["query_id"] or packet["segment"]!=q["segment"]:
        raise ValueError("scope")
    if packet["known"]!=limit or packet["camera_set"] not in ("head","both"):
        raise ValueError("clock or camera scope")
    allowed = permitted(frames,q,packet["camera_set"]=="head")
    if set(packet["input_ids"])!=set(allowed):
        raise ValueError("frame set")
    for key,fact in packet["dependencies"].items():
        if key not in {"text","alias","position","summary","cache","parent","identity","evidence"}:
            raise ValueError("unaccounted input")
        if not 0<=fact["seen"]<=fact["known"]<=limit:
            raise ValueError("future "+key)
        for fid in fact["refs"]:
            if fid not in allowed or allowed[fid]["head_relative_ns"]>fact["known"]:
                raise ValueError("future evidence")
    if packet["cache_key"]!=expected_request:
        raise ValueError("wrong cache origin")


def poisoned_controls(packet,q,frames):
    """Inject only into disposable copies. Include a clock boundary of one ns."""
    tests = {}
    for k in ("text","alias","identity","position","summary","cache"):
        r = deepcopy(packet)
        r["dependencies"][k] = dict(seen=0,known=q["at_ms"]*NS+1,refs=[])
        tests["late_"+k] = r
    tests["wrong_request"] = dict(packet,cache_key="other")
    tests["wrong_panel"] = dict(packet,panel="other")
    other = next(fid for fid,f in frames.items() if f["segment"]!=q["segment"])
    tests["foreign_clip"] = dict(packet,input_ids=packet["input_ids"]+[other])
    future = next((fid for fid,f in frames.items() if f["segment"]==q["segment"]
                   and f["head_relative_ns"]>q["at_ms"]*NS and f["camera_id"]=="head"),None)
    if future:
        r = deepcopy(packet)
        r["dependencies"]["evidence"]["refs"].append(future)
        tests["real_future_frame"] = r
    result = {}
    for kind,test in tests.items():
        try:
            guard(test,q,frames,packet["request"],packet["panel"])
        except ValueError as err:
            result[kind] = str(err)
        else:
            raise ValueError("accepted injected data "+kind)
    return result


VERBS = {"held":"手に|手で持|手元|手のひら","pass":"通過|通り過ぎ|通り抜け",
         "temporary":"一時|戻し|戻す|戻って|戻され","removed":"取り出|取出|引き出して|取り上げ",
         "stored":"収納|入れら|棚に置|収めら|しまわ","displaced":"移動|運ん|運ば|持ち上げ",
         "uncertain":"不明|分かりません|わかりません|断定でき|確認できません|特定でき"}


def mentions(content,codes,frames):
    """Surface possible actions in the model output. Never write inventory facts."""
    found = []
    for i,clause in enumerate(re.split(r"[。！？\n]",content)):
        verbs = [k for k,pattern in VERBS.items() if re.search(pattern,clause)]
        if not verbs:
            continue
        names = re.findall(r"F[0-9]+",clause)
        valid = [codes[k]["frame_id"] for k in dict.fromkeys(names) if k in codes]
        times = [frames[k]["head_relative_ns"] for k in valid]
        found.append(dict(fragment=i,fragment_sha256=log.digest(clause.encode()),words=verbs,
                          refs=valid,unknown_codes=sorted(set(names)-set(codes)),
                          citation_interval_ns=[min(times),max(times)] if times else None,
                          physical_event_time_ns=None))
    return found


def qa_tables(frames,prompts):
    # Individual model replies, without the AI answers in cases.jsonl or the QA comparisons.
    sys.path.insert(0,str(MEDIA))
    import sequence_qa,sequence_followup
    qa_frames = list(log.stream_rows(MEDIA/"sample_frames.jsonl"))
    all_rows,controls,counts = [],[],Counter()
    for run,frozen in STUDIES.items():
        folder = MEDIA/".local/runs"/run
        if log.sha(folder/"tasks.jsonl")!=frozen:
            raise ValueError("different QA run")
        tasks = {t["task_id"]:t for t in log.stream_rows(folder/"tasks.jsonl")}
        arts = {r["artifact_id"]:r for r in log.stream_rows(folder/"artifacts.jsonl")}
        cfg = log.digest(log.read(folder/"config.json"))
        done = {}
        for t in sorted(tasks.values(),key=lambda t:t["event_seq"]):
            stage,model,view = t["condition_id"].split("-")
            q = prompts[t["unit_id"]]
            if t["meta"]["at_ms"]!=q["at_ms"] or t["config_sha256"]!=cfg:
                raise ValueError("wrong time or settings")
            limit = q["at_ms"]*NS
            allowed = permitted(frames,q,view=="head")
            # Regenerate the panel from the time-bounded pixels, not from recorded IDs.
            selected = [f for f in qa_frames if f["frame_id"] in allowed]
            raw,codes = sequence_qa.panel(sequence_qa.select(q,selected,view))
            if codes!=t["meta"]["codes"] or log.digest(raw)!=t["meta"]["panel_sha256"]:
                raise ValueError("wrong panel")
            answer,path = response(folder,t,arts)
            spec = log.read(path.parent/"input.json")
            req = t["request_sha256"]
            if (req!=log.digest([cfg,spec]) or log.sha(path.parent/"panel.jpg")!=log.digest(raw)
                    or log.sha(path.parent/"response.bin")!=answer["response_sha256"]):
                raise ValueError("different server input or output")
            parent = None
            if stage=="SEQ":
                expected = sequence_qa.make_request(model,q,raw,codes)
            elif stage=="FIRST":
                expected = sequence_followup.request_a(model,q,raw)
            elif stage=="CHECK":
                parent, = t["parent_task_ids"]
                if parent!=t["task_id"].replace("CHECK-","FIRST-",1) or parent not in done:
                    raise ValueError("wrong answer for review")
                text = done[parent]["text"]
                expected = sequence_followup.request_b(model,q,raw,codes,text)
            else:
                raise ValueError("unknown QA stage")
            if expected!=spec:
                raise ValueError("input from outside the prefix")
            reused = t.get("reused_from")
            origin = tasks[reused] if reused else t
            if (reused and reused not in done or origin["selected_attempt_id"]!=t["selected_attempt_id"]
                    or origin["unit_id"]!=q["query_id"] or origin["meta"]["codes"]!=codes):
                raise ValueError("wrong cache lineage")
            actual = answer.get("data",{})
            cited = [codes[k]["frame_id"] for k in actual.get("evidence_frames",[])]
            position = actual.get("position")
            text = answer["text"] if stage=="FIRST" else actual.get("answer","")
            # V2 event words come only from its answer pass, never the post-hoc label.
            content = text if stage=="FIRST" else " ".join([position or "",text])
            labels = [k for k,pattern in VERBS.items() if re.search(pattern,content)] if stage!="CHECK" else []
            deps = {}
            for kind in (["summary","text"] if stage=="FIRST" else ["position","identity","evidence"]):
                refs = cited[:] if kind=="evidence" else list(allowed)
                deps[kind] = dict(seen=max((frames[k]["head_relative_ns"] for k in refs),default=0),
                                  known=limit,refs=refs)
            for k,tid in (("cache",reused),("parent",parent)):
                if tid:
                    prior = done[tid]["packet"]
                    deps[k] = dict(seen=prior["known"],known=prior["known"],refs=prior["input_ids"])
            packet = dict(request=req,cache_key=origin["request_sha256"],panel=spec["image_sha256"],
                          segment=q["segment"],query_id=q["query_id"],camera_set=view,known=limit,
                          dependencies=deps,input_ids=list(allowed))
            guard(packet,q,frames,req,log.digest(raw))
            counts.update(tasks=1,cache_hits=int(bool(reused)),parent_reviews=int(bool(parent)),
                          invalid=int(t["outcome"]!="ok"),panels_equal=1,requests_equal=1)
            done[t["task_id"]] = dict(packet=packet,text=text)
            if stage=="SEQ" and model=="Q" and view=="both":
                controls.append(dict(query_id=q["query_id"],rejected=poisoned_controls(packet,q,frames)))
            all_rows.append(dict(run=run,task=t["task_id"],model=model,mode=view,stage=stage,
                q=q["query_id"],segment=q["segment"],known_ns=limit,issued=t["utc"],state=t["state"],
                outcome=t["outcome"],attempt=t["selected_attempt_id"],cached_from=reused,parent=parent,
                presented=sorted(allowed),cited=cited,last_citation_ns=max(
                    (frames[k]["head_relative_ns"] for k in cited),default=None),
                mentions=mentions(content,codes,frames) if stage!="CHECK" else [],
                position=position,category=actual.get("category"),text_sha256=log.digest(text.encode()),
                words=labels,panel=spec["image_sha256"],request=req))
    return all_rows,controls,counts


def qa_replay(frames,prompts):
    rows,controls,counts = qa_tables(frames,prompts)
    comparisons = []
    for stage in ("SEQ","FIRST","CHECK"):
        for m in "QG":
            for view in ("head","both"):
                for q in prompts.values():
                    whole = [r for r in rows if r["segment"]==q["segment"] and r["model"]==m
                             and r["mode"]==view and r["stage"]==stage]
                    limit = q["at_ms"]*NS
                    cutoff = permitted(frames,q,view=="head")
                    # Full-period search by occurrence must still respect availability.
                    history = {r["q"]:r for r in whole}
                    full = [v for v in history.values() if v["known_ns"]<=limit]
                    # Prefix rebuild checks every recorded input and earlier request dependency.
                    prefix = {}
                    for r in sorted(whole,key=lambda r:r["known_ns"]):
                        if r["known_ns"]>limit:
                            break
                        if not set(r["presented"])<=set(cutoff):
                            raise ValueError("outside cutoff")
                        prefix[r["q"]] = r
                    if {r["q"]:r for r in full}!=prefix:
                        raise ValueError("retrospective chronology drift")
                    current = prefix[q["query_id"]]
                    later = [r for r in whole if r["known_ns"]>limit]
                    # Negative control: what a cache keyed only on study/model/view/clip returns.
                    unsafe = max(whole,key=lambda r:r["known_ns"])
                    overlaps = [r["task"] for r in later if set(r["cited"])&set(cutoff)]
                    comparisons.append(dict(task=current["task"],equal=True,blocked_later=len(later),
                         current_valid=current["outcome"]=="ok",weak_cache_target=unsafe["task"],
                         later_claims_citing_past=overlaps,
                         weak_cache_returns_future=unsafe["known_ns"]>limit,
                         wrong_cache_same_pixels=unsafe["known_ns"]>limit and unsafe["panel"]==current["panel"],
                         truncated_input_hash=log.digest(prefix)))
    stats = dict(counts,comparisons=len(comparisons),naive_future=sum(
        r["weak_cache_returns_future"] for r in comparisons),naive_same_pixels=sum(
        r["wrong_cache_same_pixels"] for r in comparisons),later_cites_past=sum(
        bool(r["later_claims_citing_past"]) for r in comparisons),
        controls=Counter(k for r in controls for k in r["rejected"]),
        fragments={s:dict(total=sum(len(r["mentions"]) for r in rows if r["stage"]==s),
                     cites_id=sum(bool(x["refs"]) for r in rows if r["stage"]==s for x in r["mentions"]),
                     unknown_ids=sum(bool(x["unknown_codes"]) for r in rows if r["stage"]==s for x in r["mentions"]))
                   for s in ("SEQ","FIRST")},
        lexical={s:Counter(k for r in rows if r["stage"]==s for k in r["words"]) for s in ("SEQ","FIRST")})
    return stats,rows,comparisons,controls
