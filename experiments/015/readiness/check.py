"""015 registration audit, non-mutating execution snapshot and queue reconciliation."""
import argparse
from collections import Counter,defaultdict
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

from register import (HERE, EXP, ROOT, FROZEN, audit, ledger, budget, proposal,
                      require, digest, sha, read, tsv)

QUEUE = EXP.parent / "development-01.txt"
spec = importlib.util.spec_from_file_location("project_dispatch",EXP.parent/"dispatch.py")
dispatcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dispatcher)
EXPECTED = {
    "smoke-v1": ["prepare","Q","G","D","linksQ","linksG","assemble"],
    "dev8-v1": ["prepare","Q","G","DX","linksQ","linksG","assemble"],
    "dev40-v1": ["prepare","Q","G","DX","linksQ","linksG","assemble",
                 "localD","soloQ","soloG","soloAssemble","combineQ","combineG","combineAssemble"]}
BUDGET = "budget-dev8-v1"
CLOSED = {"finished","reused","upstream_failed"}
# These are alternatives for reviewing the source commands, never additions to the active queue.
DEPEND = dict(linksQ=["Q","G"],linksG=["Q","G"],assemble=["linksQ","linksG"],
              localD=["assemble","DX"],soloQ=["assemble"],soloG=["assemble"],
              soloAssemble=["soloQ","soloG"],combineQ=["assemble","DX","localD"],
              combineG=["assemble","DX","localD"],combineAssemble=["combineQ","combineG"])


def ordinal(jobs,history):
    """Reproduce the dispatcher's cache key exactly; a command text alone does not imply success."""
    keys = {}
    historical = defaultdict(list)
    for e in history:
        if "job" in e:
            keys[e["key"]]=e
            historical[tuple(e["job"])].append(e["key"])
    result = []
    for job in jobs:
        program = dispatcher.target(job[0])
        if not program.resolve().is_relative_to(EXP):
            continue
        key = digest([job,sha(program)])
        last = keys.get(key)
        require(not last or last["job"]==job, "wrong dispatch key")
        state = (last["event"] if last else "code_changed" if historical.get(tuple(job)) else "queued")
        if any(h["event"]=="done" and h["key"]==key for h in history):
            state = "done"
        result.append(dict(command=" ".join(job),program=program.name,dispatch_key=key,event=state))
    return result


def stages(queue,finished):
    known = {k:set(finished.get(k,[])) for k in EXPECTED}
    issues = ["dispatch key changed "+r["command"] for r in queue if r["event"]=="code_changed"]
    issues += ["failed queue entry "+r["command"] for r in queue if r["event"]=="error"]
    budget_methods = []
    for row in queue:
        args = row["command"].split()[1:]
        program = row["program"]
        if program=="run_budget.py" and len(args)>=3 and args[1]==BUDGET:
            methods = args[3:] or ["primary"]
            group = {"core":list(budget.CONDITIONS),"primary":budget.PRIMARY,"solo":budget.SOLO}
            budget_methods = group.get(methods[0],methods) if len(methods)==1 else methods
            if args[0]!="dev8-v1" or args[2]!="dev8" or "assemble" not in known["dev8-v1"]:
                issues.append("budget before dev8 assembly or wrong campaign")
            continue
        if program not in ("run_core.py","run_extra.py") or not args or args[0] not in EXPECTED:
            continue
        name,scope,*steps = args
        if scope!=name.removesuffix("-v1"):
            issues.append("wrong phase "+name)
        if set(steps[:-1]) & {"D","DX","localD"}:
            issues.append("detector must be last "+name)
        for stage in steps:
            if row["event"]=="done" and stage not in finished.get(name,()):
                issues.append("dispatch done, missing stage receipt "+name+" "+stage)
            if stage not in known[name]:
                missing = set(DEPEND.get(stage,()))-known[name]
                if stage in ("linksQ","linksG") and not ({"D","DX"}&known[name]):
                    missing.add("D00")
                if missing:
                    issues.append(name+" "+stage+" before "+",".join(sorted(missing)))
            known[name].add(stage)
    for name,steps in EXPECTED.items():
        if set(steps)-known[name]:
            issues.append(name+" missing "+",".join(sorted(set(steps)-known[name])))
    if sorted(budget_methods)!=sorted(budget.CONDITIONS):
        issues.append("queued timing differs from core 36")
    return issues


def journal(folder):
    """Lightweight completion evidence only. Raw files are checked separately by audit/replay."""
    if not (folder/"manifest.json").is_file():
        return dict(run=folder.name,state="no_manifest"), []
    m = read(folder/"manifest.json")
    require(m["run_id"]==folder.name and digest(m["config"])==m["config_sha256"],"wrong manifest")
    latest = {}
    for seq,t in enumerate(audit.taken(folder/"tasks.jsonl"),1):
        require(t["event_seq"]==seq and t["run_id"]==folder.name and t["config_sha256"]==m["config_sha256"],
                "journal drift")
        latest[t["task_id"]] = t
    ends = {e["attempt_id"]:e for e in audit.taken(folder/"attempts.jsonl") if e["event"]=="end"}
    for t in latest.values():
        if t["state"] in ("finished","reused"):
            end = ends[t["selected_attempt_id"]]
            require(end["outcome"]==t["outcome"] and end["task_id"]==t.get("reused_from",t["task_id"])
                    and t["request_sha256"]==end["request_sha256"],"attempt mismatch")
    stage_state = {e["stage"]:e["event"] for e in audit.taken(folder/"checks.jsonl") if e.get("stage")}
    done = sorted(k for k,v in stage_state.items() if v=="end")
    core = set(budget.CONDITIONS)
    states = Counter(t["state"] for t in latest.values())
    done_graphs = [t for t in latest.values() if t["task_id"].startswith("graph/")
                   and t["condition_id"] in core and t["state"] in CLOSED]
    return dict(run=folder.name,config=m["config_sha256"],tasks=len(latest),closed_attempts=len(ends),
                states=dict(states),core_terminal=len(done_graphs),
                core_ok=sum(t.get("outcome")=="ok" for t in done_graphs),
                outcome=dict(Counter(t.get("outcome",t["state"]) for t in latest.values())),
                stages=stage_state),done


def validate_child(folder):
    if not (folder/"manifest.json").is_file():
        return "no_manifest"
    cmd = [sys.executable,"-B",str(EXP/"test_extensions/score.py"),folder.name,"--audit-only"]
    result = subprocess.run(cmd,capture_output=True,check=True,timeout=240,cwd=ROOT)
    return json.loads(result.stdout)


def live(scopes):
    receipts,done = {},{}
    for phase,run in ledger.RUNS.items():
        if not phase.startswith("time"):
            receipts[phase],done[run] = journal(audit.run_dir(phase,run))
    receipts["direction"],_ = journal(EXP/"diagnostics/direction/direction-v1")
    role = EXP/"measurements/direction-v1.json"
    if role.exists():
        data = read(role)
        require(data["trial"]==receipts["direction"]["config"] and data["replay"]==sha(EXP/"role_replay.py"),
                "role replay not bound to the run")
        receipts["direction"]["replay_report"] = sha(role)
    events = list(audit.taken(ROOT/".local/scenegraph-jobs"/QUEUE.stem/"events.jsonl"))
    q = ordinal(dispatcher.read_plan(QUEUE),events)
    timing = {}
    eligible = None
    for phase in ("time8","time_test"):
        root = audit.run_dir(phase,ledger.RUNS[phase])
        if (root/"summary.json").exists():
            _,proof,eligible = audit.audit_timing(root,phase,scopes[phase],eligible)
            timing[phase] = dict(conditions=proof["conditions"],eligible=eligible,finished=proof["finished"])
        else:
            timing[phase] = "in_progress" if (root/"manifest.json").is_file() else "no_manifest"
    return q,dict(queue_issues=stages(q,done),receipts=receipts,timing=timing,
                  child=validate_child(EXP/"runs/test-extra-v1"),
                  freeze_present=FROZEN.is_file(),independent_execution_authorized=False)


def verify_decision(path,rows,scopes):
    """Optional validation of a *proposed* scope. A decision file is never created here."""
    decision = read(path)
    require(isinstance(decision,dict) and "test_extensions" in decision,"missing test_extensions")
    require(isinstance(decision["test_extensions"],dict),"invalid test_extensions")
    mode = decision.get("review_scope","all")
    require(mode in ("all","sample20"),"unexpected review scope")
    _,info = proposal(rows,scopes,decision["test_extensions"])
    if "readiness_sha256" in decision:
        require(decision["readiness_sha256"]==info["components_sha256"],"source bindings changed")
    return dict(info["extension"],review_scope=mode,components_sha256=info["components_sha256"],
                components_bound="readiness_sha256" in decision,independent_execution_authorized=False)


def put(name,files,check=False):
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}",name),"unsafe report ID")
    out = HERE/"reports"/name
    require(out.resolve().is_relative_to(HERE),"unsafe report folder")
    if not check:
        out.mkdir(parents=True,exist_ok=False)
        for key,blob in files.items():
            with (out/key).open("xb") as f:
                f.write(blob)
    require(set(files)=={f.name for f in out.iterdir()} and all((out/k).read_bytes()==v for k,v in files.items()),
            "report differs; keep the prior evidence and create a new version")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--decision",type=Path)
    p.add_argument("--live",action="store_true")
    out = p.add_mutually_exclusive_group()
    out.add_argument("--save")
    out.add_argument("--check")
    a = p.parse_args()
    rows,scopes = audit.validate_plan()
    if a.decision:
        require(not (a.save or a.check or a.live),"decision scope inspection only")
        print(json.dumps(verify_decision(a.decision,rows,scopes),indent=2))
        return
    if a.live:
        q,report = live(scopes)
        if FROZEN.is_file():
            report["recorded_decisions"] = verify_decision(FROZEN,rows,scopes)
        files = {"queue.tsv":tsv(q),"status.json":(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()}
        print(json.dumps(report,indent=2))
    else:
        files,report = proposal(rows,scopes)
        print(json.dumps({k:v for k,v in report.items() if k not in ("components","audit_files")},indent=2))
    if a.save or a.check:
        put(a.save or a.check,files,bool(a.check))


if __name__=="__main__":
    main()
