"""Reproduce the cost tables from a frozen snapshot, without live runs, inference or source images."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import json
import math
from pathlib import Path

from capture import core, digest, require, sha, span, stage_for, stamp, static, target


def sum_time(rows):
    return math.fsum(a["duration_s"] for a in rows if a["duration_s"] is not None)


def server_cost(servers, names):
    logs = [servers.get(k,{}) for k in sorted(names)]
    times = [s.get("ready",{}).get("seconds") for s in logs]
    return dict(server_count=len(names),startup_known_s=sum(x for x in times if x is not None),
                missing_ready=times.count(None),missing_start=sum("start" not in s for s in logs),
                missing_stop=sum("stop" not in s for s in logs))


class Frozen(core.Snapshot):
    """Reuse 015's dependency closure, retry/selection accounting and unique producer charging."""
    def __init__(self,run):
        self.run = run
        self.tasks = run["tasks"]
        self.parents = {k:t["parent_task_ids"] for k,t in self.tasks.items()}
        self.history,self.bytes,self.by_id = {},Counter(),{}
        for tid,series in run["history"].items():
            require(series and self.tasks[tid]["state"]=="finished"
                    and series[-1]["attempt_id"]==self.tasks[tid]["selected_attempt_id"]
                    and series[-1]["outcome"]==self.tasks[tid]["outcome"], "selected attempt")
            self.history[tid] = []
            for i,a in enumerate(series):
                aid = a["attempt_id"]
                require(aid not in self.by_id and a["attempt_no"]==i+1
                        and a["retry_of"]==(series[i-1]["attempt_id"] if i else None)
                        and a["parent_attempt_ids"]==[self.tasks[k]["selected_attempt_id"] for k in self.parents[tid]]
                        and (a["duration_s"] is None or a["duration_s"]>=0), "attempt order or parent")
                entry = dict(a,task_id=tid)
                self.history[tid].append(entry)
                self.by_id[aid] = entry
                self.bytes[tid] += sum(f["bytes"] for f in a["files"].values())
        for tid,t in self.tasks.items():
            require(set(self.parents[tid])<=self.tasks.keys(), "unresolved dependency")
            if t["state"]=="reused":
                producer = self.tasks[t["reused_from"]]
                require(producer["state"]=="finished" and producer["outcome"]==t["outcome"]=="ok" and
                        all(producer[k]==t[k] for k in ("selected_attempt_id","request_sha256","response_artifact_id"))
                        and tid not in self.history, "cache mismatch")
            elif t["state"]=="upstream_failed":
                require(tid not in self.history and any(self.tasks[k].get("outcome")!="ok"
                        for k in self.parents[tid]),"skip mismatch")
            else:
                require(tid in self.history,"not terminal")

    def metric(self, roots, parents):
        ids = self.closure(roots) if parents else set(roots)
        cost = self.cost(ids)
        producers = {self.tasks[k].get("reused_from",k) for k in ids if self.tasks[k]["state"]!="upstream_failed"}
        attempts = [a for tid in sorted(producers) for a in self.history[tid]]
        failed = [a for a in attempts if a["outcome"]!="ok"]
        files = [f for a in attempts for f in a["files"].values()]
        require(cost["artifact_bytes"]==sum(f["bytes"] for f in files) and cost["attempts"]==len(attempts)
                and len(files)==len({f["id"] for f in files}),"duplicate charge")
        counts = Counter(self.tasks[k].get("outcome",self.tasks[k]["state"]) for k in roots)
        starts = server_cost(self.run["servers"],{a["server"] for a in attempts if a["server"]})
        names = ("logical_tasks","committed","reused","attempts","retries","missing_duration",
                 "first_s","selected_s","all_s","artifact_bytes")
        return dict(roots=len(roots),ok=counts["ok"],invalid=counts["invalid"],truncated=counts["truncated"],
                    skipped=counts["upstream_failed"],other_failure=sum(n for k,n in counts.items()
                        if k not in ("ok","invalid","truncated","upstream_failed")),
                    **{k:cost[k] for k in names},attempted_inference=sum(a["model"] in ("Q","G","D") for a in attempts),
                    empty_pool=sum(a["model"]=="empty" for a in attempts),failed_attempts=len(failed),
                    failed_s=sum_time(failed),failed_bytes=sum(f["bytes"] for a in failed for f in a["files"].values()),
                    evidence_files=len(files),root_export_bytes=sum(self.tasks[k].get("export_bytes",0) for k in roots),
                    server_unknown_attempts=sum(a["model"] in ("Q","G") and not a["server"] for a in attempts),
                    **starts,with_known_start_s=cost["all_s"]+starts["startup_known_s"])


def stage_table(view):
    run = view.run
    windows = run["windows"]
    by_stage,server_names,loads = defaultdict(list),defaultdict(set),defaultdict(list)
    for a in view.by_id.values():
        i = a["stage"]
        require(i==stage_for(windows,a["start"]), "attempt outside stage")
        expected = "D" if a["model"] in ("D","post") else (("verify" if a["task_id"].startswith(("R3-","R4-","R6-"))
                    else "")+a["task_id"].split("/")[0][-1])
        require(windows[i]["stage"]==expected, "different stage")
        by_stage[i].append(a)
        if a["server"]:
            server_names[i].add(a["server"])
    for name,s in run["servers"].items():
        loc = {stage_for(windows,s[k]["utc"]) for k in ("start","ready","stop") if k in s}
        require(len(loc)<=1 and None not in loc,"cross-stage server")
        if loc:
            server_names[loc.pop()].add(name)
    for m in run["models"]:
        i = stage_for(windows,m["utc"])
        require(i is not None and windows[i]["stage"]=="D","misplaced detector start")
        matches = [a for a in by_stage[i] if a["model"]=="D"
                   and stamp(a["start"])<=stamp(m["utc"])<=stamp(a["end"])]
        require(len(matches)==1, "detector load not in query")
        loads[i].append(m)
    table = []
    for i,w in enumerate(windows):
        rows = sorted(by_stage[i],key=lambda a:a["start"])
        elapsed = span(w["end"],w["start"])
        known = sum_time(rows)
        starts = server_cost(run["servers"],server_names[i])
        startup = starts["startup_known_s"]
        failed = [a for a in rows if a["outcome"]!="ok"]
        missing_ref = sum(a["model"] in ("Q","G") and not a["server"] for a in rows)
        load = [m["seconds"] for m in loads[i]]
        d_expected = any(a["model"]=="D" for a in rows)
        unknown = sum(a["duration_s"] is None for a in rows)
        info = dict(group=run["group"],**w,elapsed_s=elapsed,attempts=len(rows),
                    attempted_inference=sum(a["model"] in ("D","Q","G") for a in rows),
                    attempt_s=known,missing_duration=unknown,failed=len(failed),failed_s=sum_time(failed),
                    **starts,server_unknown_attempts=missing_ref,
                    d_load_s_included=sum(v for v in load if v is not None) if load and None not in load else None,
                    d_load_missing=int(d_expected and (not load or None in load)),
                    residual_s=elapsed-known-startup,
                    artifact_bytes=sum(f["bytes"] for a in rows for f in a["files"].values()),
                    first_attempt=rows[0]["start"] if rows else None,last_end=rows[-1]["end"] if rows else None)
        table.append(info)
    require(sum(r["server_count"] for r in table)==len(set().union(*server_names.values())), "shared server stage")
    return table


def switches(stages,servers):
    transitions = []
    for prev,nxt in zip(stages,stages[1:]):
        if prev["pid"]!=nxt["pid"] or prev["stage"][-1] not in "QG" or nxt["stage"][-1] not in "QG":
            continue
        if prev["stage"][-1]==nxt["stage"][-1] or not (prev["last_end"] and nxt["first_attempt"]):
            continue
        def at(stage,key):
            matches = [s[key]["utc"] for s in servers.values() if key in s and
                       stamp(stage["start"])<=stamp(s[key]["utc"])<=stamp(stage["end"])]
            return matches[0] if len(matches)==1 else None
        stop,start,ready = at(prev,"stop"),at(nxt,"start"),at(nxt,"ready")
        def delta(b,a):
            return span(b,a) if a and b else None
        transitions.append(dict(group=prev["group"],pid=prev["pid"],previous=prev["stage"],following=nxt["stage"],
                                previous_end=prev["last_end"],stop=stop,start=start,ready=ready,
                                next_attempt=nxt["first_attempt"],end_to_stop_s=delta(stop,prev["last_end"]),
                                stop_to_start_s=delta(start,stop),start_to_ready_s=delta(ready,start),
                                stop_to_ready_s=delta(ready,stop),ready_to_attempt_s=delta(nxt["first_attempt"],ready),
                                between_attempts_s=delta(nxt["first_attempt"],prev["last_end"]),
                                between_stages_s=delta(nxt["start"],prev["end"])))
    return transitions


def csv_table(rows):
    buf = io.StringIO(newline="")
    if rows:
        fields = list(dict.fromkeys(k for d in rows for k in d))
        w = csv.DictWriter(buf,fields,lineterminator="\n")
        w.writeheader()
        for d in rows:
            w.writerow({k:round(v,9) if isinstance(v,float) else v for k,v in d.items()})
    return buf.getvalue().encode("utf-8-sig")


def ledger(view):
    group = view.run["group"]
    outcomes = defaultdict(list)
    for a in view.by_id.values():
        outcomes[a["task_id"].split("/")[0],a["outcome"]].append(a)
    costs = [dict(group=group,step=stage,outcome=state,attempts=len(data),known_s=sum_time(data),
                  missing_duration=sum(a["duration_s"] is None for a in data),
                  bytes=sum(f["bytes"] for a in data for f in a["files"].values()))
             for (stage,state),data in sorted(outcomes.items())]
    tasks = []
    for tid,t in sorted(view.tasks.items()):
        producer = t.get("reused_from",tid)
        rows = view.history.get(producer,[])
        own = view.history.get(tid,[])
        selected = rows[-1] if rows else {}
        aid = t.get("selected_attempt_id")
        tasks.append(dict(group=group,task=tid,state=t["state"],parents=" ".join(view.parents[tid]),
                          event=t["event_seq"],outcome=t.get("outcome"),producer=producer if rows else None,
                          selected=aid,source=f"raw/{aid[:2]}/{aid}/output.json" if aid else None,
                          exported_sha256=t.get("export_sha256"),selected_stage=selected.get("stage"),
                          selected_server=selected.get("server"),selected_response=t.get("response_artifact_id"),
                          own_attempts=len(own),own_known_s=sum_time(own),own_bytes=view.bytes[tid]))
    return tasks,costs


def reduce_all(data):
    metrics,runs,all_stages,changes,storage,links,by_outcome = [],[],[],[],[],[],[]
    for group,r in sorted(data["runs"].items()):
        view = Frozen(r)
        stages = stage_table(view)
        all_stages.extend(stages)
        changes.extend(switches(stages,r["servers"]))
        tasks,outcomes = ledger(view)
        links.extend(tasks)
        by_outcome.extend(outcomes)
        roots = r["roots"]
        for name,ids in sorted(roots.items()):
            for use_parents in (False,True):
                values = view.metric(ids,use_parents)
                metrics.append(dict(group=group,condition=name,scope="closure" if use_parents else "direct",**values))
        drows = [k for k in view.tasks if k.startswith("D/")]
        metrics.append(dict(group=group,condition="D",scope="queries",**view.metric(drows,False)))
        all_ids = [t for rows in roots.values() for t in rows]
        union = view.metric(all_ids,True)
        require(view.closure(all_ids)==view.tasks.keys() and
                all(math.isclose(union[k],v,rel_tol=1e-10) for k,v in r["joined"].items())
                and union["attempts"]==sum(w["attempts"] for w in stages)
                and union["artifact_bytes"]==sum(w["artifact_bytes"] for w in stages)==r["physical"]["bytes"]["selected_raw"]
                and math.isclose(union["all_s"],sum(w["attempt_s"] for w in stages))
                and union["artifact_bytes"]==sum(t["own_bytes"] for t in tasks)
                and union["attempts"]==sum(t["own_attempts"] for t in tasks), "union cost drift")
        overlap = [m for m in metrics if m["group"]==group and m["scope"]=="closure"]
        runs.append(dict(group=group,run=r["run"],queries_per_frame=r["num_queries"],**union,
                         stage_elapsed_s=sum(w["elapsed_s"] for w in stages),
                         sum_conditions_s=sum(m["all_s"] for m in overlap),
                         sum_conditions_with_start_s=sum(m["with_known_start_s"] for m in overlap),
                         sum_conditions_bytes=sum(m["artifact_bytes"] for m in overlap)))
        size = r["physical"]
        require(sum(size["bytes"].values())==size["total"] and
                size["bytes"].get("selected_servers",0)==sum(f["bytes"] for v in r["servers"].values()
                                                            for f in v["files"].values()),"directory size drift")
        storage.append(dict(group=group,files=sum(size["counts"].values()),snapshot_bytes=size["total"],
                            **{k:size["bytes"].get(k,0) for k in ("selected_raw","selected_servers","all_predictions",
                                                                "run_metadata","other_raw","other_servers")}))
    tables = {name+".csv":csv_table(rows) for name,rows in
              (("conditions",metrics),("runs",runs),("stages",all_stages),("switches",changes),
               ("storage",storage),("ledger",links),("outcomes",by_outcome))}
    total = {k:sum(run[k] for run in runs) for k in runs[0] if k not in ("group","run","queries_per_frame")}
    total.update(observed_stage_startup_s=sum(w["startup_known_s"] for w in all_stages),
                 stages_missing_d_load=sum(w["d_load_missing"] for w in all_stages),
                 d_load_within_attempt_s=sum(w["d_load_s_included"] or 0 for w in all_stages),
                 observed_directory_bytes=sum(x["snapshot_bytes"] for x in storage))
    report = dict(scope="Fixed household development records. Overlapping methods are not independent executions.",
                  verify=data["verify"],facts=digest(data),scripts={"reduce.py":sha(Path(__file__)),
                  "evaluate_core.py":sha(Path(core.__file__))},totals=total,runs=runs,
                  tables={k:digest(v) for k,v in tables.items()})
    tables["summary.json"] = (json.dumps(report,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+"\n").encode()
    return report,tables


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    report,tables = reduce_all(static(args.name))
    for name,content in tables.items():
        path = target(args.name)/name
        if args.save and not path.exists():
            with path.open("xb") as f:
                f.write(content)
        require(path.is_file() and path.read_bytes()==content,"missing or changed "+str(path))
    print(report["totals"])
