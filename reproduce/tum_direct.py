"""Publish only complete TUM clip/model pairs and their 016 direct calls. Never write into a run."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from unittest.mock import patch

import direct_inventory as di
from direct_inventory import check, tsv, unique, write_or_verify, audit, ev

RUN = "tum-k2-v1"
BASE = di.HERE/"tum"
DETECTOR = di.BASE/"k2-detection/tum"
CLIPS = {"freiburg1_desk":89, "freiburg1_desk2":94, "freiburg2_desk":348,
         "freiburg3_long_office_household":368, "freiburg3_cabinet":156, "freiburg3_cabinet_validation":130}
ORDER = tuple(CLIPS)
FIRST = ORDER[0]


def conditions(model):
    check(model in ("Q","G"),"wrong model")
    return "R0-"+model, "R1-"+model


def indices(through):
    check(1<=through<=len(CLIPS),"expected 1..6 complete sequences")
    return ORDER[:through]


def where(model, clip):
    conditions(model)
    return BASE/model/clip


def rows(path):
    with gzip.open(path, "rt", encoding="utf8") as f:
        yield from csv.DictReader(f,delimiter="\t")


def inputs():
    header = audit.read(DETECTOR/"boundary.json")
    check(header["run"]==RUN and header["frames"]==1185 and header["classification"]=="detector_only",
          "different input boundary")
    items = list(audit.rows(audit.BASE/"inputs/tum.jsonl"))
    check(Counter(s["clip_id"] for s in items)==CLIPS and
          [s["clip_id"] for s in items]==[k for k in ORDER for _ in range(CLIPS[k])] and
          len({s["sha256"] for s in items})==len({s["id"] for s in items})==len(items),
          "different clip or image set")
    dino = unique((x for x in rows(DETECTOR/"frames.tsv.gz") if x["condition"]=="R2-D"),"frame")
    with gzip.open(DETECTOR/"predictions.jsonl.gz", "rb") as f:
        preds = unique((x for x in map(json.loads,f) if x["condition"]=="R2-D"),"id")
    check(len(preds)==len(dino)==len(items),"wrong detection count")
    for s in items:
        p = preds[s["id"],]
        d = dino[s["frame_id"],]
        check(d["task"]==p["task_id"]=="R2-D/"+s["id"] and int(d["objects"])==len(p["nodes"])
              and d["clip"]==s["clip_id"] and int(d["ms"])==s["t_ms"] and
              all(p[k]==s[k] for k in ("frame_id","sha256","clip_id","t_ms"))
              and p["outcome"]=="ok", "detector input mismatch")
    return items, header["config"], dino


def census(folder, model, items, pin):
    """Progress may change while reading. Count only complete, terminal selected tasks."""
    cfg = audit.read(folder/"manifest.json")
    check(cfg["config_sha256"]==pin==audit.digest(cfg["config"]) and
          cfg["config"]["sources"]==items and cfg["run_id"]==RUN, "wrong TUM manifest")
    selected = conditions(model)
    latest = {}
    for row in audit.rows(folder/"tasks.jsonl"):
        if row["condition_id"] in selected:
            check(row["config_sha256"]==pin and row["run_id"]==RUN and
                  row["condition_id"]+"/"+row["unit_id"]==row["task_id"],"unknown task")
            latest[row["task_id"]] = row
    check(set(latest)=={k+"/"+s["id"] for k in selected for s in items},"missing plan")
    info = []
    for clip in CLIPS:
        group = [s["id"] for s in items if s["clip_id"]==clip]
        line = dict(clip=clip,planned=len(group))
        ok = set(group)
        for k in selected:
            done = {uid for uid in group if latest[k+"/"+uid]["state"]=="finished"}
            line[k] = len(done)
            line[k+"_cut"] = sum(latest[k+"/"+uid]["outcome"]=="truncated" for uid in done)
            ok &= done
        info.append(dict(line,matched=len(ok)))
    return info


def check_complete(model, clips, selected, items):
    planned = {c+"/"+s["id"] for s in items if s["clip_id"] in clips for c in conditions(model)}
    check({t["task"] for t in selected}==planned and len(selected)==len(planned)>0 and
          all(t["run"]==RUN and t["state"]=="finished" and t["kind"]=="reply" and
              t["condition"]==t["task"].split("/")[0] for t in selected), "unfinished clip or wrong run")
    check(len({t["attempt"] for t in selected})==len(selected), "reused attempt")


def clock_steps(model):
    """Only local OS clock steps matched to a particular run, task and chosen attempt."""
    conditions(model)
    path = BASE/model/"clock-steps.tsv"
    if not path.exists():
        return {}
    with path.open(encoding="utf8", newline="") as f:
        steps = unique(csv.DictReader(f, delimiter="\t"), "attempt")
    check(all(r["task"].split("/")[0] in conditions(model) for r in steps.values()), "different clock stage")
    return steps


def verify_interval(steps, task, attempt, start, end, seconds):
    """Compare UTC ordering, retaining the original perf_counter duration for all statistics."""
    from datetime import datetime
    import math
    a, b = map(datetime.fromisoformat, (start,end))
    check(a.tzinfo and b.tzinfo and math.isfinite(seconds) and seconds >= 0, "invalid timestamp or duration")
    step = steps.get((attempt,))
    if step is None:
        check(a <= b and (b-a).total_seconds() >= seconds-0.15, "unexplained UTC interval "+attempt)
        return
    before, after = (datetime.fromisoformat(step[k]) for k in ("before", "after"))
    delta = (after-before).total_seconds()
    check(step["task"] == task and before.tzinfo and after.tzinfo and a <= before and after <= b
          and delta < -0.15 and abs(delta*1000-int(step["delta_ms"])) <= 1,
          "wrong clock step "+attempt)
    overhead = ((before-a)+(b-after)).total_seconds()-seconds
    check(-0.002 <= overhead <= 1, "unexplained duration after clock step "+attempt)


def capture(folder, model, clips, items, pin, save):
    """Verify payloads and selected artifacts before emitting any completed sequences."""
    import replay_recognition as replay
    state = census(folder,model,items,pin)
    check(all(x["matched"]==x["planned"] for x in state if x["clip"] in clips),
          "requested sequences have not finished")
    by = {s["id"]:s for s in items}
    selected = [ev.normalize(r) for r in audit.inspect(folder, "base")
                if r["condition"] in conditions(model) and by[r["task"].split("/")[1]]["clip_id"] in clips]
    check_complete(model, clips, selected, items)
    with patch.object(audit, "run_path", lambda name:folder):
        records = list(replay.collect(selected))
    replay.validate(records,selected)
    for r in records:
        audit.verify_pixels(by[r["task"].split("/")[1]],r["request"],r["payload"])
    starts = [e for e in audit.rows(folder/"checks.jsonl") if e["stage"]==model and e["event"]=="start"]
    check(starts and all(e["run_id"]==RUN for e in starts), "missing stage boundary")
    keys = {t["attempt"] for t in selected}
    log = [e for e in audit.rows(folder/"attempts.jsonl") if e["attempt_id"] in keys]
    timeline = unique(log, "attempt_id", "event")
    check(len(log)==2*len(selected),"wrong event count")
    steps = clock_steps(model)
    index = {(e["attempt_id"], e["event"]):pos for pos, e in enumerate(log)}
    export = {}
    for clip in clips:
        group = {s["id"] for s in items if s["clip_id"]==clip}
        tasks = [r for r in selected if r["task"].split("/")[1] in group]
        raw = [r for r in records if r["task"].split("/")[1] in group]
        clock = []
        for t in tasks:
            s = timeline[t["attempt"],"start"]
            e = timeline[t["attempt"],"end"]
            r = next(r for r in raw if r["attempt"]==t["attempt"])
            check(s["run_id"]==e["run_id"]==RUN and s["task_id"]==e["task_id"]==t["task"] and
                  s["request_sha256"]==e["request_sha256"]==audit.digest([pin,r["request"]]) and
                  s["attempt_no"]==e["attempt_no"] and e["outcome"]==t["outcome"] and
                  starts[0]["utc"]<=s["utc"] and index[t["attempt"],"start"] < index[t["attempt"],"end"],
                  "bad attempt order")
            verify_interval(steps,t["task"],t["attempt"],s["utc"],e["utc"],e["duration_s"])
            clock.append(dict(clip=clip, task=t["task"], attempt=t["attempt"], start=s["utc"], end=e["utc"],
                              config=pin, request=s["request_sha256"], seconds=e["duration_s"]))
        export[clip] = {"tasks.tsv":audit.tsv(tasks), "responses.jsonl.gz":ev.pack(raw),
                        "timing.tsv":tsv(clock)}
    for clip,data in export.items():
        write_or_verify(where(model,clip), data, save)


def prior():
    original = list(rows(di.HERE/"calls.tsv.gz"))
    check(len(original)==3088,"unverified reference")
    return unique((r for r in original if r["first"]=="1"),"source","condition")


def classify(calls, items, dino, history):
    sources = {s["id"]:s for s in items}
    extended = []
    for r in calls:
        s = sources[r["unit"]]
        d = dino[s["frame_id"],]
        check(r["source"]==s["sha256"] and r["group"]==s["clip_id"],"foreign picture")
        old = history.get((r["source"],r["condition"]))
        if old:
            check(old["run"]=="tum-pilot-v1" and old["attempt"]!=r["attempt"],"unexpected re-use")
        extended.append(dict(r, clip=s["clip_id"], frame=s["frame_id"], ms=s["t_ms"],
                             boxes=int(d["objects"]), dino_labels=int(d["labels"]),
                             dino_items=int(d["items"]), dino_task=d["task"],
                             old_attempt=old["attempt"] if old else "-",
                             same_body=int(old["body"]==r["body"]) if old else "-",
                             same_payload=int(old["payload"]==r["payload"]) if old else "-"))
    return extended


def check_times(folder, tasks, raw, pin, clip):
    steps = clock_steps(folder.parent.name)
    with (folder/"timing.tsv").open(encoding="utf8") as f:
        times = unique(csv.DictReader(f,delimiter="\t"),"attempt")
    check(len(times)==len(tasks)==len(raw),"missing duration")
    check(all(k in times for k,r in steps.items() if r["task"].split("/")[1].rsplit("_",1)[0]==clip),
          "absent attempt for a clock step")
    for r,t in zip(raw,tasks,strict=True):
        e = times[r["attempt"],]
        verify_interval(steps,t["task"],r["attempt"],e["start"],e["end"],float(e["seconds"]))
        check(e["task"]==r["task"]==t["task"] and e["clip"]==clip and
              e["config"]==pin and e["request"]==audit.digest([pin,r["request"]]) and
              round(float(e["seconds"]),6)==t["seconds"],
              "bad recorded clock or request")
    return times


def group_tables(calls, model, clips):
    methods = conditions(model)
    frames = di.pack_frames(calls, methods)
    repeats = [r for r in calls if r["old_attempt"]!="-"]
    fresh = [r for r in calls if r["old_attempt"]=="-"]
    check(Counter(r["clip"] for r in repeats)=={clip:2 for clip in clips} and
          len({r["source"] for r in repeats})==len(clips), "not one repeated photo per clip")
    groups = [("closed",calls), ("pilot",repeats), ("new",fresh),
              ("initial_new",[r for r in fresh if r["clip"]==FIRST]),
              ("other_new",[r for r in fresh if r["clip"]!=FIRST])]
    for clip in clips:
        groups.extend([(clip,[r for r in calls if r["clip"]==clip]),
                       (clip+"_new",[r for r in fresh if r["clip"]==clip])])
    results = di.summary(groups, methods)
    context = []
    for frame in frames:
        a,b = methods
        r = next(r for r in calls if r["attempt"]==frame[b+"_attempt"])
        context.append(dict(clip=r["clip"], frame=r["frame"], ms=r["ms"], source=r["source"],
                            boxes=r["boxes"], names=r["dino_labels"], items=r["dino_items"],
                            dino_task=r["dino_task"], caption=frame[a], graph=frame[b],
                            kept_nodes=r["nodes"] if r["nodes"]!="" else "-",
                            kept_edges=r["edges"] if r["edges"]!="" else "-",
                            graph_self_edges=r["self_edges"], graph_full_edges=r["complete_edges"],
                            old=int(r["old_attempt"]!="-"), graph_body=r["body"],
                            standard_at=r["standard_at"], eight_at=r["eight_at"],
                            caption_id=frame[a+"_attempt"], graph_id=frame[b+"_attempt"]))
    results.update({"calls.tsv.gz":tsv(calls), "frames.tsv":tsv(context)})
    same = list(di.matches(calls))
    if same:
        results["matches.tsv"] = tsv(same)
    return results


def verify(model, through, items, pin, dino, validate=False, pixels=False, save=False):
    clips = indices(through)
    history = prior()
    all_calls = []
    index = []
    src = {s["id"]:s for s in items}
    for clip in clips:
        folder = where(model,clip)
        tasks, records = ev.block(folder, False)
        check_complete(model,[clip],tasks,items)
        calls = list(di.material(tasks,records,clip,folder,validate))
        times = check_times(folder,tasks,records,pin,clip)
        if pixels:
            for r in records:
                audit.verify_pixels(src[r["task"].split("/")[1]],r["request"],r["payload"])
        group = classify(calls,items,dino,history)
        index.append(dict(model=model,clip=clip,closed=len(calls)//2,planned=CLIPS[clip],
                          start=min(e["start"] for e in times.values()),end=max(e["end"] for e in times.values()),
                          elapsed_s=round(sum(r["call_us"] for r in calls)/1e6,6),
                          total_boxes=sum(r["boxes"] for r in group if r["output"]=="graph")))
        all_calls.extend(group)
    results = group_tables(all_calls, model, clips)
    results["clips.tsv"] = tsv(index)
    write_or_verify(BASE/model/("through-"+str(through)),results,save)
    print("TUM",model,through,"complete sequences",len(all_calls),"replies,",1185-len(all_calls)//2,
          "images outside this snapshot")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("Q","G"))
    parser.add_argument("--through",type=int,choices=range(1,7))
    parser.add_argument("--status", action="store_true", help="read terminal counts from the active run")
    parser.add_argument("--capture", action="store_true", help="check the original local journal and call payloads")
    parser.add_argument("--write", action="store_true", help="create missing tables, compare existing files")
    parser.add_argument("--pixels", action="store_true", help="verify against restored images")
    parser.add_argument("--validate", action="store_true",help="decode replies and check prefix boundaries")
    parser.add_argument("--body", metavar="ATTEMPT")
    opt = parser.parse_args()
    model = opt.model
    if opt.body:
        check(opt.through,"specify the snapshot size")
        print(di.get_body(BASE/model/("through-"+str(opt.through)),opt.body))
        return
    items, pin, dino = inputs()
    if opt.status:
        print(tsv(census(audit.run_path(RUN),model,items,pin)).decode(),end="")
        return
    check(opt.through, "specify the number of complete sequences")
    if opt.capture:
        capture(audit.run_path(RUN),model,indices(opt.through),items,pin,opt.write)
    verify(model,opt.through,items,pin,dino,opt.validate,opt.pixels,opt.write)


if __name__=="__main__":
    main()
