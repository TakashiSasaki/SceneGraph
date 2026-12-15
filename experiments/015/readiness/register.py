"""Prospective routes and controls. No model, annotation reading, freeze creation or queue writes."""
from collections import Counter,defaultdict
import csv
import io
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP/"coverage_plan"),str(EXP)]
import audit
from audit import require
import ledger
import run_budget as budget
from catalog import FIXED
from sg_log import ROOT,digest,sha,read
from test_preflight import prospective
from test_extensions import selection as ext

SCRIPTS = ("catalog.py","conditions.tsv","run_core.py","graphs.py","sg_log.py","vision.py","detector.py",
           "detector_extras.py","run_detector.py","run_budget.py","run_extra.py","combinations.py","solo_extras.py",
           "evaluate_core.py","evaluate_extras.py","evaluate_detector.py","review_human.py","review.html",
           "test_extensions/selection.py","test_extensions/dispatch.py","test_extensions/run.py",
           "test_extensions/score.py","isolation/replay.py","coverage_plan/ledger.py","coverage_plan/audit.py",
           "preflight/provisional.tsv","preflight/preview.json","test_preflight.py","dataset/images.jsonl","dataset/sources.jsonl",
           "coverage_plan/sources.json","../003/config.json","readiness/register.py","readiness/check.py",
           "readiness/isolate.py","readiness/review_edges.py",
           "dataset/evaluation/summary.json","coverage_plan/requirements.tsv","coverage_plan/populations.tsv",
           *[n for n in ledger.DOCS if n not in ("catalog.py","conditions.tsv")])
TIMING = {"time8":"dev8","time_test":"test"}
FROZEN = EXP/"dataset/evaluation/freeze.json"


def tsv(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def pinned():
    return {str((EXP/f).resolve().relative_to(ROOT).as_posix()):sha(EXP/f) for f in SCRIPTS}


def routes(rows,scopes):
    core = {r["condition_id"]:r for r in FIXED}
    require(len(core)==len(FIXED)==36 and set(core)==set(budget.CONDITIONS),"fixed conditions")
    single = {m:sorted(r["solo_method"] for r in FIXED if r["models"]==m) for m in "QG"}
    require(all(methods==[f"S{k}" for k in range(1,8)] for methods in single.values()),"solo inventory")
    out = []
    for phase in TIMING:
        original = {r["condition"] for r in rows if r["phase"]==phase}
        require(original==set(budget.PRIMARY),"BUD3 changed initial comparison set")
        for code,c in core.items():
            models = budget.route(c)
            m = c["relation_model"]
            require(set(models)==set(c["models"].split("+")) and (len(models)==1)==(c["solo_method"]!="-"),
                    "foreign model route "+code)
            comparator = budget.reference(m)
            require(comparator in core,"missing S3")
            out.append(dict(phase=phase,run_id=ledger.RUNS[phase],condition=code,
                            task=budget.graph_key(c,"{id}"),images=len(scopes[phase]),
                            when="all_core" if phase=="time8" else "if_dev8_selected",
                            old_ledger="listed" if code in original else "additional",
                            source_order="+".join(models),solo=c["solo_method"],reference=comparator))
    return out


def review_counts(rows,scopes):
    out = []
    for r in rows:
        if r["kind"]!="judgment":
            continue
        ids = scopes[r["population"]]
        stats = audit.negative(r,ids)
        out.append(dict(scope=r["phase"],kind=r["task"],images=len(ids),**stats))
    return out


def lookup(rows):
    by_family = defaultdict(list)
    for row in rows:
        if row["phase"]=="dev40" and row["kind"] in ("task","view") and row["task"]:
            by_family[row["task"].removesuffix("/{id}")].append(row)
    return by_family


def decision_closure(plan,by_task):
    """Check each distinct direct comparison, not secondary diagnostics of an auxiliary control."""
    choice = plan["decision"]
    desired = set()
    hybrid = choice["hybrid"]
    if hybrid:
        desired.update(f"{hybrid[:3]}-{m}-{hybrid[4:]}" for m in "QG")
    if choice["detector"]:
        desired.add(choice["detector"])
    # D02-text25 shares D01-forward in the dev ledger and in the scoped execution.
    detector_names = set(plan["detector_views"])
    required = set()
    for shared in (True,False):
        record = next((r for r in plan["records"] if r["v03"]==shared),None)
        if record is None:
            continue
        tasks = {f"graph/{c}" for c in record["graphs"]} | set(record["detectors"])
        tasks.update("consensus/"+s for s in record["consensus"])
        selected = set()
        for task in tasks:
            require(task in by_task,"unmapped extra "+task)
            for r in by_task[task]:
                if r["family"].startswith("D") and ledger.DETECT[r["family"]][r["condition"].split("-",2)[2]] not in detector_names:
                    continue
                selected.add(r["condition"])
        available = selected | {c["condition_id"] for c in FIXED} | {"D00-D-baseline"}
        require(desired<=available,"selected output missing "+str(sorted(desired-available)))
        for task in tasks:
            for r in by_task[task]:
                c = r["condition"]
                if c not in selected:
                    continue
                direct = r["family"].startswith(("BUD","V","T")) or c in desired
                if direct:
                    controls = {v for v in r["controls"].split("|") if v}
                    require(controls<=available,"missing comparator "+str(sorted(controls-available)))
                    required.update(controls)
        require(record["v03"]==shared and record["t02"]==(choice["triple"]=="T02" and shared)
                and record["t03"]==(choice["triple"]=="T03"),"sample gate")
    return sorted(required)


def alternatives(rows):
    by_task = lookup(rows)
    counts = Counter()
    for d,h,t in product([None,*sorted(ext.DETECTOR)],[None,*sorted(ext.HYBRIDS)],[None,"T02","T03"]):
        decision = dict(mode="reviewed",sample_ids=["one"],detector=d,hybrid=h,triple=t)
        plan = ext.resolve(decision,["one","two"],["one"],"fixture")
        expected = decision_closure(plan,by_task)
        tasks = list(ext.outputs(plan))
        require(len(tasks)==len(set(tasks)) and expected,"duplicate tasks or missing references")
        counts[t or "none"] += 1
    return dict(counts)


def inventory(rows,scopes,decision=None):
    sample,ids = scopes["sample20"],scopes["test"]
    jobs,_ = prospective(ids,sample)
    preview = read(EXP/"preflight/preview.json")
    body = ("block\ttask_id\n"+"".join(f"{a}\t{b}\n" for a,b in jobs)).encode()
    require((EXP/"preflight/provisional.tsv").read_bytes()==body and digest(body)==preview["ledger"],
            "independent schedule changed")
    require(all(sha(ROOT/name)==value for name,value in preview["files"].items()),"prior input binding changed")
    choice = decision if decision is not None else dict(mode="pending_review",sample_ids=sample,**ext.PENDING)
    plan = ext.resolve(choice,ids,sample,"test")
    controls = decision_closure(plan,lookup(rows))
    base = [k for kind,k in jobs if kind!="extended"]
    child = list(ext.outputs(plan))
    require(set(base).isdisjoint(child) and len(set(child))==len(child),"parent/child collision")
    old = [r for r in rows if r["phase"]=="test" and r["command"]=="test-extra"]
    scope = defaultdict(set)
    for tid in child:
        op,i=tid.rsplit("/",1)
        require(i in ids,"unknown source")
        scope[op].add(i)
    report = []
    for op,keys in sorted(scope.items()):
        shared = op=="V03" or op.startswith(("graph/T02-","consensus/T02-"))
        require(keys==set(sample if shared else ids),"wrong cohort "+op)
        refs = [r for r in old if r["task"]==op+"/{id}"]
        report.append(dict(owner="test-extra-v1",task=op+"/{id}",images=len(keys),
                           old_rows="|".join(r["condition"] for r in refs),
                           old_fields="|".join(r["field"] for r in refs if r["field"]),
                           status="prospective",scope="sample20" if shared else "test"))
    if decision is None:
        active = {r["task"].removesuffix("/{id}") for r in old if r["family"]!="T02"}
        require(active==scope.keys(),"pending-review ledger drift")
    return report,dict(mode=choice["mode"],selection={k:v for k,v in choice.items() if k!="sample_ids"},
                       parent_outputs=len(base),child_outputs=len(child),total=len(base)+len(child),
                       parent_digest=digest(base),child_digest=digest(child),controls=controls,
                       sample_hash=digest(sample),test_hash=digest(ids),
                       possible_legacy_views=sum(bool(r["field"]) for r in old))


def proposal(rows,scopes,decision=None):
    times = routes(rows,scopes)
    negatives = review_counts(rows,scopes)
    extended,plan = inventory(rows,scopes,decision)
    choices = alternatives(rows)
    files = {"timing.tsv":tsv(times),"separate_run.tsv":tsv(extended),"negative_scope.tsv":tsv(negatives)}
    pending = [dict(group=r["condition"].rsplit("-",1)[0],cell=r["condition"].rsplit("-",1)[1],
                    phase=r["phase"],ledger=r["key"],state="awaiting_development_selection",
                    recall_change="",error_change="",run="",reason_if_incompatible="")
               for r in rows if r["command"]=="followup"]
    require(len(pending)==12 and all({r["cell"] for r in pending if r["group"]==g}
            =={"neither","recall","errors","both"} for g in ("solo","with-D","three")),
            "missing two-factor comparison")
    files["followup.tsv"] = tsv(pending)
    pins = pinned()
    report = dict(purpose="prospective audit only; never grants inference",timing_rows=len(times),
                  development_added=sum(r["old_ledger"]=="additional" and r["phase"]=="time8" for r in times),
                  development_timing_images=sum(r["images"] for r in times if r["phase"]=="time8"),
                  test_timing="conditional on verified dev8 campaign within 20 percent of own S3",
                  extension=plan,fixture_combinations=choices,components=pins,components_sha256=digest(pins),
                  audit_files={k:digest(v) for k,v in files.items()})
    files["registration.json"]=(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()
    return files, report
