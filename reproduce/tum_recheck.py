"""Freeze terminal TUM rechecks by recording, then verify routes and generation boundaries.

The pilot uses already-published replies. Reading a live run is explicit; no model
is started, no pending task is counted as a failure and no existing table is replaced.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import json

from generation_limits import td, timing, audit, ev, check, tsv, unique, write_or_verify
import generation_limits as gl
import tum_eligibility as gate
from tum_text_periods import wider, inside_field

HOME = td.BASE/"rechecks"
PILOT = "tum-pilot-v1"


def methods(model):
    check(model in ("Q","G","both"),"unknown model")
    return [c for c in gate.REFINE if model=="both" or c.endswith("-"+model)]


def progress(model, items, pin):
    root = audit.run_path(td.RUN)
    cfg = audit.read(root/"manifest.json")
    check(cfg["config_sha256"]==pin==audit.digest(cfg["config"]) and
          cfg["config"]["sources"]==items and cfg["run_id"]==td.RUN, "wrong TUM manifest")
    conditions = methods(model)
    jobs = {}
    for t in audit.rows(root/"tasks.jsonl"):
        if t["condition_id"] in conditions:
            check(t["config_sha256"]==pin and t["run_id"]==td.RUN and
                  t["task_id"]==t["condition_id"]+"/"+t["unit_id"], "wrong run")
            jobs[t["task_id"]] = t["state"]
    check(set(jobs)=={c+"/"+r["id"] for r in items for c in conditions}, "unexpected task plan")
    for clip in td.ORDER:
        units = [x for x in items if x["clip_id"]==clip]
        counts = Counter(jobs[c+"/"+x["id"]] for x in units for c in conditions)
        done = sum(all(jobs[c+"/"+x["id"]] in ("finished","upstream_failed") for c in conditions) for x in units)
        yield dict(clip=clip,frames=len(units),matched=done,finished=counts["finished"],
                   upstream_failed=counts["upstream_failed"],running=counts["running"],planned=counts["planned"])


def rows_for(jobs, items, run, model):
    planned = {c+"/"+s["id"] for s in items for c in methods(model)}
    check(len(jobs)==len(planned)>0 and planned=={t["task"] for t in jobs}, "missing or duplicate recheck")
    for t in jobs:
        check(t["run"]==run and t["condition"]==t["task"].split("/",1)[0] and
              ((t["state"]=="upstream_failed" and t["kind"]=="upstream_failed" and not t["attempt"]) or
               (t["state"]=="finished" and t["kind"] in ("no_candidates","reply") and t["attempt"])),
              "open or inconsistent selected task")
    unique([t for t in jobs if t["attempt"]],"attempt")


def capture(dest, model, items, run, save, pixels):
    """Check local files against pinned hashes before packaging standard-library inputs."""
    import replay_recognition as replay
    root = audit.run_path(run)
    units = {x["id"] for x in items}
    jobs = [ev.normalize(t) for t in audit.inspect(root,"verify")
            if t["condition"] in methods(model) and t["task"].split("/")[1] in units]
    rows_for(jobs,items,run,model)
    records = list(replay.collect(jobs))
    replay.validate(records,jobs)
    meta = audit.read(root/"manifest.json")
    pin = meta["config_sha256"]
    images = unique(meta["config"]["sources"],"id")
    check(all(images[s["id"],]==s for s in items), "not the archived input")
    raw = unique(records,"attempt")
    events = unique((e for e in audit.rows(root/"attempts.jsonl") if (e["attempt_id"],) in raw),
                    "attempt_id","event")
    check(len(events)==2*len(records),"missing or extra attempt events")
    stamps = []
    for t in jobs:
        if t["kind"]!="reply":
            continue
        uid = t["attempt"]
        a,b = events[uid,"start"],events[uid,"end"]
        r = raw[uid,]
        image = images[t["task"].split("/")[1],]
        check(a["run_id"]==b["run_id"]==run and a["task_id"]==b["task_id"]==t["task"]
              and a["attempt_no"]==b["attempt_no"] and a["request_sha256"]==b["request_sha256"]==
              audit.digest([pin,r["request"]]) and b["outcome"]==t["outcome"]
              and r["request"]["image_sha256"]==image["sha256"], "different task or source")
        if pixels:
            audit.verify_pixels(image,r["request"],r["payload"])
        stamps.append(dict(task=t["task"],attempt=uid,start=a["utc"],end=b["utc"],config=pin,
                           request=a["request_sha256"],seconds=b["duration_s"]))
    if run==PILOT:
        # An independent comparison with the old snapshot. Never copy its raw text twice.
        public, samples = pilot_block()
        check(unique(jobs,"task")==unique(public,"task") and
              unique(records,"attempt")==unique(samples,"attempt"), "local pilot changed")
    else:
        write_or_verify(dest,{"tasks.tsv":audit.tsv(jobs),"responses.jsonl.gz":ev.pack(records),
                              "timing.tsv":tsv(stamps)},save)


def pilot_block():
    tasks,records = ev.block(ev.SOURCE/"reference",False)
    jobs = [t for t in tasks if t["run"]==PILOT and t["condition"] in gate.REFINE]
    raw = unique(records,"run","task")
    return jobs,[raw[ev.pair(t)] for t in jobs if t["kind"]=="reply"]


def parents_for(items, pilot, validate):
    ids = {s["id"] for s in items}
    dino = gate.read_predictions(td.DETECTOR,"R2-D")
    prior = {}
    if pilot:
        with gzip.open(timing.COST/"graphs.jsonl.gz","rb") as f:
            for p in map(json.loads,f):
                if p["run_id"]==PILOT and p["condition"] in ("R1-Q","R1-G","R2-D"):
                    prior[p["task_id"]] = p
    else:
        clip = items[0]["clip_id"]
        for m in "QG":
            jobs,records = ev.block(td.where(m,clip),validate)
            raw = unique(records,"attempt")
            for t in jobs:
                if t["condition"]!="R1-"+m:
                    continue
                key = t["task"].split("/")[1]
                rec = raw[t["attempt"],]
                check(key in ids, "wrong direct recording")
                p = dict(outcome=t["outcome"],sha256=rec["request"]["image_sha256"],nodes=[])
                if t["outcome"]=="ok":
                    text = json.loads(rec["raw"])["choices"][0]["message"]["content"]
                    nodes = json.loads(text)["nodes"]
                    check(len(nodes)==t["nodes"], "different number of nodes")
                    if validate:
                        import replay_recognition as replay
                        nodes = replay.r.decode(m,json.loads(text))["nodes"]
                    p["nodes"] = nodes
                prior[t["task"]] = p
        for s in items:
            prior["R2-D/"+s["id"]] = dino[s["frame_id"],]
    check(set(prior)=={c+"/"+uid for uid in ids for c in ("R2-D","R1-Q","R1-G")},"incorrect parent set")
    for s in items:
        group = {c:prior[c+"/"+s["id"]] for c in ("R2-D","R1-Q","R1-G")}
        check(all(p["sha256"]==s["sha256"] for p in group.values()) and
              group["R2-D"]["nodes"]==dino[s["frame_id"],]["nodes"], "different reference image or detector")
        yield s,group


def verify_input(cond, rec, group, source):
    """Recreate the exact list, order and box values using the original merger."""
    import replay_recognition as replay
    needs = replay.r.upstream(cond)
    check(needs==gate.parents(cond),"dependency order changed")
    inputs,trace = replay.r.merge([(k,group[k]["nodes"]) for k in needs])
    prompt = dict(replay.r.graph_request(cond[-1],None,inputs),image_sha256=source,
                  source_scope=needs,trace=trace)
    check(prompt==rec["request"],"wire request differs from reconstructed candidates")


def candidate_count(cond, rec, group):
    req = rec["request"]
    scope = gate.parents(cond)
    check(req["source_scope"]==scope and [t["origin"] for t in req["trace"]]==
          [c for c in scope for _ in group[c]["nodes"]],"trace not aligned with parents")
    given = json.loads(req["prompt"].split("Input boxes use xyxy at 0..1. ",1)[1])
    check([z["id"] for z in given] == [t["new_id"] for t in req["trace"] if t["kept"]]
          and len(given)>0, "trace not aligned with prompt")
    return len(given)

def examine(dest, folder, jobs, records, items, args, pin):
    if args.validate:
        import replay_recognition as replay
        replay.validate(records,jobs)
    group = [(None,folder,jobs,records,None)]
    props = gl.servers(group,args.capture,args.write,dest=dest)
    raw = unique(records,"attempt")
    tasks = unique(jobs,"task")
    timeline = {} if args.pilot else unique(gl.read_table(dest/"timing.tsv"),"attempt")
    if not args.pilot:
        check(set(timeline)==set(raw),"missing timestamp")
    out = []
    for s,parents in parents_for(items,args.pilot,args.validate):
        states = {k:(r["outcome"],len(r["nodes"])) for k,r in parents.items()}
        for method in methods(args.model):
            t = tasks[method+"/"+s["id"],]
            kind, reason, lone = gate.route(method, states)
            check(kind==t["kind"], "wrong second stage route")
            row = dict(clip=s["clip_id"],frame=s["frame_id"],source=s["sha256"],
                       model=method[-1],condition=method,task=t["task"],Q=states["R1-Q"][0],
                       G=states["R1-G"][0],q_nodes=states["R1-Q"][1],g_nodes=states["R1-G"][1],
                       d_nodes=states["R2-D"][1],kind=kind,reason=reason,dino_only=int(lone),
                       status=timing.category(t),nodes=int(t["nodes"] or 0),edges=int(t["edges"] or 0),
                       attempt=t["attempt"] or "-",server=t["server"] or "-")
            extra = dict(candidates="-",boundary="-",prompt="-",generated="-",cap="-",context="-",spare="-",
                         top_edge="-",edge_run="-",self_edges="-",span="-",width="-",copies="-",field="-",
                         end="-",call_us=0,payload="-",body="-",response="-",raw_file="-")
            if kind=="reply":
                r = raw[t["attempt"],]
                req = r["request"]
                check(req["image_sha256"]==s["sha256"],"photo mismatch")
                if args.validate:
                    verify_input(method,r,parents,s["sha256"])
                if args.pixels:
                    audit.verify_pixels(s,req,r["payload"])
                n = candidate_count(method,r,parents)
                d = gl.diagnostic(t,r,"recheck",folder,timeline,int(props[t["run"],t["server"]]["n_ctx"]),False)
                if timeline:
                    a = timeline[t["attempt"],]
                    check(a["task"]==t["task"] and a["config"]==pin and
                          a["request"]==audit.digest([pin,req]) and round(float(a["seconds"]),6)==t["seconds"],
                          "wrong request or clock")
                text = json.loads(r["raw"])["choices"][0]["message"]["content"]
                span,copies,width = wider(text)
                extra.update({k:d[k] for k in extra if k in d})
                extra.update(candidates=n,payload=r["payload"],span=span,copies=copies,width=width,
                             field=inside_field(text,span))
                check(row["nodes"]<=n==d["node_cap"],"impossible node count")
            out.append({**row,**extra})
    return out


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        base = r[r["model"]]
        groups["all",r["condition"]].append(r)
        if base in ("truncated","invalid"):
            groups[base,r["condition"]].append(r)
    for (direct,cond),group in sorted(groups.items()):
        calls = [r for r in group if r["kind"]=="reply"]
        kinds = Counter(r["kind"] for r in group)
        statuses = Counter(r["status"] for r in calls)
        ends = Counter(r["boundary"] for r in calls)
        check(len(calls)+kinds["no_candidates"]+kinds["upstream_failed"]==len(group) and
              ends["output"]+ends["context"]+ends["both"]==statuses["truncated"],"inconsistent totals")
        yield dict(direct=direct,condition=cond,frames=len(group),upstream_failed=kinds["upstream_failed"],
                   no_candidates=kinds["no_candidates"],calls=len(calls),cut=statuses["truncated"],
                   at_output=ends["output"],at_context=ends["context"],both=ends["both"],
                   invalid=statuses["invalid"],empty=statuses["empty"],
                   with_nodes=statuses["nodes"]+statuses["edges"],with_edges=statuses["edges"],
                   nodes=sum(r["nodes"] for r in calls),edges=sum(r["edges"] for r in calls),
                   prompt_max=max((r["prompt"] for r in calls),default="-"),
                   generated_max=max((r["generated"] for r in calls),default="-"),
                   call_us=sum(r["call_us"] for r in calls))


def duplicates(rows):
    by = unique(rows,"condition","frame")
    for a in rows:
        method = a["condition"]
        if method.startswith("R3-"):
            other = method.replace("R3-","R4-")
        elif method.startswith("R6-noD-"):
            other = method.replace("R6-noD-","R6-withD-")
        else:
            continue
        b = by[other,a["frame"]]
        joint = a["kind"]==b["kind"]=="reply"
        same = joint and a["payload"]==b["payload"]
        yield dict(clip=a["clip"],frame=a["frame"],left=method,right=other,
                   attempt_left=a["attempt"],attempt_right=b["attempt"],both_sent=int(joint),
                   same_payload=int(same),same_text=int(a["body"]==b["body"]) if joint else "-",
                   same_status=int(a["status"]==b["status"]) if joint else "-",
                   right_call_us=b["call_us"] if same else 0)


def common(rows):
    """Only include actually sent pairs in the conditional comparison, also reporting all frames."""
    idx = unique(rows,"condition","frame")
    groups = defaultdict(list)
    for r in duplicates(rows):
        groups[r["left"],r["right"]].append(r)
    for (left,right),pairs in sorted(groups.items()):
        a = [idx[left,p["frame"]] for p in pairs]
        b = [idx[right,p["frame"]] for p in pairs]
        joint = [i for i,p in enumerate(pairs) if p["both_sent"]]
        def stats(column):
            return (sum(bool(t[column]) for t in a), sum(bool(t[column]) for t in b),
                    sum(bool(a[i][column]) for i in joint),sum(bool(b[i][column]) for i in joint))
        nodes = stats("nodes")
        edges = stats("edges")
        yield dict(left=left,right=right,frames=len(pairs),joint=len(joint),
                   same_payload=sum(p["same_payload"] for p in pairs),
                   same_payload_same_body=sum(p["same_payload"] and p["same_text"]==1 for p in pairs),
                   left_nodes=nodes[0],right_nodes=nodes[1],joint_left_nodes=nodes[2],joint_right_nodes=nodes[3],
                   left_edges=edges[0],right_edges=edges[1],joint_left_edges=edges[2],joint_right_edges=edges[3],
                   same_payload_right_us=sum(p["right_call_us"] for p in pairs))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    select = p.add_mutually_exclusive_group(required=True)
    select.add_argument("--status",action="store_true")
    select.add_argument("--pilot",action="store_true")
    select.add_argument("--sequence",type=int,choices=range(1,7))
    p.add_argument("--model",choices=("Q","G","both"),default="both")
    p.add_argument("--validate",action="store_true",help="merge parents and replay requests and response decoding")
    p.add_argument("--pixels",action="store_true",help="verify transmitted payload against restored PNGs")
    p.add_argument("--capture",action="store_true",help="read the local terminal tasks and configuration")
    p.add_argument("--write",action="store_true",help="save only absent files")
    args = p.parse_args()
    items, pin, _ = td.inputs()
    if args.status:
        print(tsv(list(progress(args.model,items,pin))).decode().rstrip())
        return
    if args.pilot:
        check(args.model=="both","pilot includes both models")
        frames = {r["frame"] for r in gl.read_table(gate.BASE/"pilot/frames.tsv")}
        chosen = [s for s in items if s["frame_id"] in frames]
        check(len(chosen)==len(frames)==6,"pilot mismatch")
        dest, folder, run = HOME/"pilot", ev.SOURCE/"reference",PILOT
    else:
        check(args.model in ("Q","G"),"choose Q or G for a completed sequence")
        clip = td.ORDER[args.sequence-1]
        chosen = [s for s in items if s["clip_id"]==clip]
        dest = folder = HOME/args.model/clip
        run = td.RUN
    if args.capture:
        if not args.pilot:
            check((gate.BASE/"through-6/routes.tsv.gz").is_file(), "need the complete pre-run comparison")
            state = list(progress(args.model,items,pin))[args.sequence-1]
            check(state["matched"]==len(chosen),"requested rechecks are still incomplete")
        capture(dest,args.model,chosen,run,args.write,args.pixels)
    jobs,records = pilot_block() if args.pilot else ev.block(folder,False)
    rows_for(jobs,chosen,run,args.model)
    rows = examine(dest,folder,jobs,records,chosen,args,pin)
    if not args.pilot:
        expected = unique(td.rows(gate.BASE/"through-6/routes.tsv.gz"),"task")
        for r in rows:
            a = expected[r["task"],]
            check((a["image"],a["route"],a["reason"])==(r["source"],r["kind"],r["reason"]),
                  "changed pre-run route")
    tables = {"outcomes.tsv.gz":tsv(rows),"summary.tsv":tsv(list(summarize(rows))),
              "paired.tsv":tsv(list(common(rows))), "sent.tsv.gz":tsv(list(duplicates(rows)))}
    write_or_verify(dest,tables,args.write)
    print(len(chosen),"frames",len(records),"responses",dict(Counter(r["kind"] for r in rows)))


if __name__=="__main__":
    main()
