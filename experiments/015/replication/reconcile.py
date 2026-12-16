"""Map scoped child views to the original ledger without altering signed inputs or parent journals."""
import argparse
from collections import Counter,defaultdict
import csv
from pathlib import Path
import re
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"readiness"))
import register
from register import audit, ledger, require, sha, read, digest
from sg_log import packed
# Import the signed package first. Its directory also contains test_extensions.py.
sys.path.insert(0,str(EXP/"test_extensions"))
import score as child

LOCK = EXP/"dataset/evaluation/freeze.json"
BASE = EXP/"coverage_plan"
ASSIGNMENT = EXP/"readiness/reports/pending-v2/separate_run.tsv"
OUT = HERE/"reports"
TERMINAL = {"ok","empty","partial","failure","upstream_failed"}


def scope():
    rows, population = audit.validate_plan()
    frozen = read(LOCK)
    assignment, details = register.inventory(rows,population,frozen["test_extensions"])
    require(details["child_outputs"]==frozen["extra_outputs"]==2180 and
            details["child_digest"]==frozen["child_outputs_sha256"] and
            ledger.tsv(assignment)==ASSIGNMENT.read_bytes(), "different selection")
    mapping = {v["task"]:v for v in assignment}
    wanted = {k.format(id=i) for k,v in mapping.items() for i in population[v["scope"]]}
    require(len(rows)==717 and len(mapping)==len(assignment)==37 and len(wanted)==2180, "scope drift")
    tasks = []
    for r in rows:
        if r["command"]!="test-extra":
            continue
        slot = mapping.get(r["task"])
        require((slot is None)==(r["family"]=="T02") and r["phase"]=="test", "outside decision")
        if slot:
            require(r["population"]==slot["scope"] and r["condition"] in slot["old_rows"].split("|") and
                    slot["owner"]==frozen["runs"]["extra"], "wrong owner")
        for i in population[r["population"]]:
            tasks.append((r,i,r["task"].format(id=i),bool(slot)))
    require(len(tasks)==3260 and sum(v for _,_,_,v in tasks)==2940 and
            {t for _,_,t,v in tasks if v}==wanted and
            len({r["key"] for r,_,_,v in tasks if v})==51, "missing logical view")
    return frozen, rows, population, tasks, wanted


def details(snapshot, tasks, wanted):
    selected = {}
    for k in wanted:
        t = snapshot.local[k]
        if t.get("outcome")=="ok":
            selected[k] = snapshot.load(k)
    proxy = SimpleNamespace(tasks=snapshot.local, values=selected, cfg=snapshot.config)
    output = []
    for rule,i,tid,active in tasks:
        t = snapshot.local.get(tid,{})
        require(bool(t)==active, "selection mismatch "+tid)
        status = audit.Trial.state(proxy,rule,i) if active else "not_selected"
        require(not active or status in TERMINAL,"not terminal "+tid)
        attempts = snapshot.history.get(t.get("reused_from",tid),[])
        first = attempts[0] if attempts else {}
        output.append(dict(key=rule["key"],image_id=i,task_id=tid,status=status,
                attempt=t.get("selected_attempt_id",""),event=t.get("event_seq",""),
                first_attempt=first.get("attempt_id",""),first_outcome=first.get("outcome",""),
                outcome=t.get("outcome",""),reused_from=t.get("reused_from","")))
    return output


def extra(data):
    frozen,_,_,tasks,wanted = data
    run = frozen["runs"]
    folder = child.run.directory(run["extra"])
    source = child.run.Source(child.run.directory(run["parent"]))
    snapshot = child.Snapshot(folder, source)
    require(source.fp==frozen["parent_config_sha256"] and set(child.outputs(snapshot.plan))==wanted,
            "source or child selection changed")
    status = child.audit(snapshot)
    report = EXP/"measurements"/(run["extra"]+".json")
    scored = read(report)
    require(status["terminal"] and status["terminal_outputs"]==len(wanted) and
            scored["run_id"]==snapshot.run_id and scored["config_sha256"]==snapshot.fp and
            packed(scored["inventory"])==packed(status),"missing or inconsistent extension score")
    units = details(snapshot,tasks,wanted)
    require(source.hashes==child.run.seal(source.folder),"changed parent")
    blobs = {"child_views.tsv":ledger.tsv(units)}
    proof = dict(registration=sha(LOCK),code=sha(Path(__file__)),assignment=sha(ASSIGNMENT),report=sha(report),
                 parent=source.hashes,child=child.run.seal(folder),run=snapshot.run_id,
                 inventory_sha256=sha(folder/"inventory.jsonl"),views=digest(blobs["child_views.tsv"]),
                 distinct_outputs=len(wanted),active=sum(r["status"]!="not_selected" for r in units),
                 states=Counter(x["status"] for x in units))
    blobs["receipt.json"] = packed(proof)+b"\n"
    return blobs


def table(path):
    with path.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def overlay(parent,child_views):
    index = {(v["key"],v["image_id"]): v for v in child_views}
    require(len(index)==len(child_views), "duplicate view")
    joined = []
    for v in parent:
        patch = index.pop((v["key"],v["image_id"]),None)
        if patch is not None:
            require(v["task_id"]==patch["task_id"] and v["status"] in ("conditional","not_planned") and
                    not v["attempt"] and patch["status"] in TERMINAL|{"not_selected"},
                    "would overwrite an actual parent result")
        joined.append(patch or v)
    require(not index, "unknown ledger entries")
    return joined


def totals(rows, original, joined):
    states = defaultdict(dict)
    for item in joined:
        i,key = item["image_id"],item["key"]
        require(i not in states[key], "duplicate image in row")
        states[key][i] = item["status"]
    result = []
    for r,old in zip(rows,original,strict=True):
        key = r["key"]
        require(key==old["key"], "row order")
        sample = states.get(key,{})
        if not sample:
            require(old["status"] in ("manual_check","review_pending","review_recorded"), "missing cohort")
            result.append(old)
            continue
        counts = Counter(sample.values())
        require(set(counts)<=set(audit.STATES) and len(sample)==int(old["expected"]), "wrong row size")
        def eligible(k):
            return {i for i,v in states[k].items() if v in audit.SAFE}
        usable = eligible(key)
        pairs = usable.copy()
        for other in r["controls"].split("|"):
            if other:
                pairs.intersection_update(eligible(r["phase"]+"/"+other))
        state = "measured" if len(usable)==len(sample) else "incomplete"
        if len(counts)==1 and next(iter(counts)) in ("not_selected","conditional"):
            state = next(iter(counts))
        revised = dict(old,status=state,usable=len(usable),paired=len(pairs),
                       **{s:counts[s] for s in audit.STATES})
        if r["command"]!="test-extra":
            require(all(str(revised[t])==str(old[t]) for t in revised if t!="paired"), "base drift "+key)
        result.append(revised)
    return result


def join(data,name):
    require(re.fullmatch(r"checked-v[0-9]+",name), "invalid audit name")
    frozen, rules, _, _, _ = data
    base = BASE/name
    report = read(base/"audit.json")
    trial = report["runs"]["test"]
    evidence = OUT/"extra"
    proof = read(evidence/"receipt.json")
    runs = frozen["runs"]
    child_path = child.run.directory(runs["extra"])
    require(proof["registration"]==sha(LOCK)==report["freeze_sha256"] and
            report["ledger"]==read(BASE/"sources.json")["ledger"] and
            report["audit_sha256"]==sha(Path(audit.__file__)) and
            proof["code"]==sha(Path(__file__)) and proof["views"]==sha(evidence/"child_views.tsv") and
            proof["parent"]==child.run.seal(child.run.directory(runs["parent"])) and
            proof["child"]==child.run.seal(child_path) and proof["inventory_sha256"]==sha(child_path/"inventory.jsonl")
            and proof["report"]==sha(EXP/"measurements"/(runs["extra"]+".json")) and
            proof["assignment"]==sha(ASSIGNMENT) and trial["fingerprint"]==frozen["parent_config_sha256"] and
            trial["events"]==read(EXP/"measurements/test-v1.json")["event_seq"], "different journals or audit")
    selected = report["runs"]["time_test"]
    require(selected["finished"] and selected["conditions"]==frozen["eligible"] and
            set(selected["children"])==set(frozen["eligible"]), "timing scope")
    scoped = table(evidence/"child_views.tsv")
    joined = overlay(table(base/"image_tasks.tsv"),scoped)
    final = totals(rules,table(base/"status.tsv"),joined)
    extra_timing = [k for k in frozen["eligible"] if "time_test/"+k not in {r["key"] for r in rules}]
    require(len(extra_timing)==3 and len(final)==717 and
            not any(r["status"]=="conditional" for r in final if r["command"]=="test-extra"),"unresolved scope")
    files = {"status.tsv":ledger.tsv(final),"image_tasks.tsv":ledger.tsv(joined)}
    summary = dict(parent=name,inputs={k:sha(base/k) for k in ("audit.json","status.tsv","image_tasks.tsv")},
                   owners={"test-extra":proof["run"],"test":runs["parent"]},child_receipt=sha(evidence/"receipt.json"),
                   trial_rows=len(final),by_status=Counter(v["status"] for v in final),
                   by_phase={phase:dict(Counter(row["status"] for row in final if row["key"].startswith(phase+"/")))
                             for phase in sorted({r["phase"] for r in rules})},
                   views=proof["active"],distinct=proof["distinct_outputs"],all_timing=frozen["eligible"],
                   timing_outside_original_six=extra_timing,
                   unassigned=[p for p in report["unassigned_manifests"]
                               if p!=(child_path/"manifest.json").relative_to(EXP).as_posix()],
                   files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(summary)+b"\n"
    return files


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("step",choices=("plan","extra","join"))
    ap.add_argument("--audit")
    ap.add_argument("--save",action="store_true")
    args = ap.parse_args()
    require((args.step=="join")==bool(args.audit) and not (args.save and args.step=="plan"), "invalid arguments")
    data = scope()
    if args.step=="plan":
        print("registered",len(data[-1]),"outputs",len(data[-2]),"planned views including unselected")
    else:
        content = extra(data) if args.step=="extra" else join(data,args.audit)
        dest = OUT/("extra" if args.step=="extra" else args.audit)
        dest.mkdir(parents=True,exist_ok=True)
        for k,v in content.items():
            if args.save and not (dest/k).exists():
                with (dest/k).open("xb") as f:
                    f.write(v)
            require((dest/k).read_bytes()==v,"different output "+k)
        print(args.step,digest(content["receipt.json"]))
