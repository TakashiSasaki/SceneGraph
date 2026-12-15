"""Bind the 015 independent comparison to development evidence. No inference or schedule writes."""
import argparse
from pathlib import Path
import json
import shutil
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"pretest"))
import bindings as b
from bindings import register,require,read,sha,packed,digest,ROOT
from test_extensions import selection

RUNS = EXP/"runs"
REPORTS = EXP/"measurements"
PARENT = "test-v1"
CHILD = "test-extra-v1"
TIMED = "budget-test-v1"
FROZEN = register.FROZEN
PREVIEW = HERE/"protocol.json"


def protocol(evidence,rows,scopes):
    require(evidence==read(b.RECEIPT),"different pretest evidence")
    sample = scopes["sample20"]
    require(sample==read(b.EVAL/"summary.json")["independent"]["sample_ids"],"different sample")
    ext = dict(mode="pending_review",sample_ids=sample,**selection.PENDING)
    trial = dict(test_extensions=ext,review_scope="all")
    first = b.inspect(trial,evidence,rows,scopes)
    trial.update(first["expected_sha256"])
    final = b.inspect(trial,evidence,rows,scopes)
    require(final["core_review_images"]==60 and final["child_review_images"]==20 and
            not final["unbound"] and final["extra_outputs"]==2180,"unbound decision")
    rosters = evidence["bundle"]["negative_rosters"]
    require(all(x["blank"]==x["rows"] for part in rosters.values() for x in part.values()),
            "review received: reassess only the exploratory selection")
    setup = evidence["bundle"]["parent"]
    require(setup["planned"]==dict(base=360,detector=660,graph=2160) and
            setup["fixed_conditions"]==36,"different fixed matrix")
    data = dict(schema_version=1,experiment="015",cohort="Open Images test",**trial,
            runs=dict(parent=PARENT,extra=CHILD,timing=TIMED),
            sample=dict(images=60,groups=4,per_group=15,ids_sha256=digest(scopes["test"]),
                        primary_fact_per_photo=1,extras_common20=digest(sample)),
            annotations=dict(negative_rosters=rosters,human_review_complete=False,
                unreviewed_is_unknown=True,core_all_predictions=60,extra_all_predictions=20),
            endpoints=dict(iou=.50,diagnostic_iou=[.30,.70],requires=["labels","positions","predicate","direction"],
                failed_is_miss=True,first_and_selected=True,precision_requires_review=True),
            core=setup,extra_outputs=final["extra_outputs"],choice_basis="preregistered exploratory; reviews pending",
            timing=dict(development="budget-dev8-v1",methods=36,reference=["A-OQ-PQ","A-OG-PG"],
                        bounds=[.80,1.20],use_development_only=True,skip_when_none=True),
            inputs={k:sha(EXP/k) for k in ("DINO.md","EVALUATION.md","BUD3.md","RECORDS.md",
                    "dataset/evaluation/annotations.jsonl","dataset/evaluation/selection.jsonl",
                    "readiness/reports/pending-v2/negative_scope.tsv","readiness/reports/pending-v2/separate_run.tsv",
                    "core_tables.py","readiness/isolate.py","readiness/review_edges.py")},
            procedure=sha(HERE/"PROTOCOL.md"))
    return data


def evidence(scopes):
    core = read(REPORTS/"dev40-v1.json")
    extra = read(REPORTS/"dev40-v1-extras.json")
    require(core["run_id"]==extra["run_id"]=="dev40-v1" and core["complete"] and extra["complete"] and
            core["planned_graphs"]==1440 and core["planned_images"]==extra["planned_images"]==40 and
            len(extra["t02_ids"])==8 and not core["pending_graphs"],"unfinished development")
    status,stages = b.readiness.journal(RUNS/"dev40-v1")
    require(status["core_terminal"]==1440 and status["config"]==core["config_sha256"] and
            not status["states"].get("planned") and not status["states"].get("running"),"unsettled development tasks")
    audit = EXP/f"readiness/reports/dev40-v1-{core['event_seq']}/status.json"
    proof = read(audit)
    require(proof["graph_count"]==1440 and proof["fingerprint"]==core["config_sha256"],"isolation proof")
    campaign = RUNS/"budget-dev8-v1"
    _,receipt,selected = register.audit.audit_timing(campaign,"time8",scopes["time8"],None)
    require(receipt["finished"] and set(receipt["conditions"])==set(register.budget.CONDITIONS),
            "missing cost arms")
    timing = read(campaign/"manifest.json")["config"]
    base = read(RUNS/"dev8-v1/manifest.json")["config"]
    require(timing["sources"]==base["sources"] and timing["weights"]==base["weights"] and
            timing["versions"]==base["versions"] and timing["settings"]==b.vision.SETTINGS and
            timing["code"]=={n:sha(EXP/n) for n in register.budget.SCRIPTS},"timing drift")
    if selected:
        chosen,_ = register.budget.development_selection(campaign,base["weights"],timing["code"])
        require(selected==chosen,"inconsistent timing selection")
    documents = [audit,EXP/"still_next/summary.json",EXP/"factorial/pilot/reports/dev40-01/summary.json",
                 *(REPORTS/("dev40-v1"+suffix+".json") for suffix in ("","-detector","-extras","-tables")),
                 *(campaign/n for n in ("summary.json","manifest.json","all_times.json","comparison.json","timings.json"))]
    return dict(development={p.relative_to(EXP).as_posix():sha(p) for p in documents},eligible=selected,
                dev40_artifact_bytes=core["cost"]["physical_run"]["artifact_bytes"],
                dev40_events=core["event_seq"],stages=stages)


def plan(timing):
    commands = [
        "015/independent/launch_plan.py check",
        "core test-v1 test prepare Q G D",
        "core test-v1 test linksQ linksG assemble",
        "015/readiness/isolate.py test-v1 --save",
        "015/readiness/isolate.py test-v1 --check",
        "015/test_extensions/run.py preview test",
        "015/test_extensions/run.py run test-v1 test-extra-v1 prepare D",
        "015/test_extensions/run.py run test-v1 test-extra-v1 Q G assemble --resume",
        "015/test_extensions/score.py test-extra-v1 --audit-only",
        "015/evaluate_core.py test-v1 --out experiments/015/measurements/test-v1.json",
        "015/core_tables.py test-v1 --save",
        "015/core_tables.py test-v1",
        "015/test_extensions/score.py test-extra-v1 --out experiments/015/measurements/test-extra-v1.json",
        "015/test_extensions/score.py test-extra-v1 --check experiments/015/measurements/test-extra-v1.json",
        "015/readiness/review_edges.py prepare test-v1 --child test-extra-v1 --save test-v1-packet"]
    if timing:
        commands.append("budget test-v1 budget-test-v1 test --development budget-dev8-v1")
    return ("\n".join(commands)+"\n").encode()


def verify_file(path,blob,save):
    if save and not path.exists():
        with path.open("xb") as f:
            f.write(blob)
    require(path.read_bytes()==blob,"changed decision "+str(path))


def main(mode):
    ev,rows,scopes = b.bindings(weights=mode!="preview")
    inputs = protocol(ev,rows,scopes)
    verify_file(PREVIEW,packed(inputs)+b"\n",mode=="preview")
    if mode in ("preview","validate"):
        print("protocol",digest(inputs),inputs["core"]["planned"],inputs["extra_outputs"])
        return
    dev = evidence(scopes)
    commands = plan(dev["eligible"])
    freeze = dict(**inputs,**dev,protocol_sha256=sha(PREVIEW),queue_sha256=digest(commands),
                  authoring_code=sha(Path(__file__)))
    if mode=="freeze" and not FROZEN.exists():
        require(all(not (RUNS/k).exists() for k in inputs["runs"].values()),"test runs already present")
    verify_file(HERE/"queue.txt",commands,mode=="freeze")
    verify_file(FROZEN,packed(freeze)+b"\n",mode=="freeze")
    verified = b.readiness.verify_decision(FROZEN,rows,scopes)
    require(verified["components_bound"] and verified["review_scope"]=="all","proposal not verified")
    print("freeze",sha(FROZEN),"timing",dev["eligible"],"free GiB",round(shutil.disk_usage(ROOT).free/2**30,2))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("preview","validate","freeze","check"))
    main(p.parse_args().mode)
