"""Read-only projection for isolation/replay.py after dev diagnostics, and for a frozen test parent."""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP/"isolation"),str(EXP/"coverage_plan"),str(EXP)]
from replay import Replay, Trial, RESULTS, require, digest
from sg_log import sha, read
from catalog import FIXED, catalog
from solo_extras import _model_only

CORE = {c["condition_id"] for c in FIXED}
EXTRAS = {c["condition_id"] for c in catalog()} - CORE


def core_projection(tr):
    """Filter the final recorded-output check only. All actual dependencies remain enforceable."""
    kept = {}
    diagnostic = Counter()
    for tid,t in tr.tasks.items():
        if tid.startswith("graph/"):
            _,condition,unit = tid.split("/")
            require(unit==t["unit_id"] and t["condition_id"]==condition, "foreign graph or image "+tid)
            if condition not in CORE:
                require(condition in EXTRAS, "unknown condition "+tid)
                diagnostic[condition] += 1
                continue
        elif not tid.startswith(("Q/","G/","D00/","link/")):
            continue
        kept[tid] = t
    for tid,t in kept.items():
        refs = set(t["parent_task_ids"]) | set(tr.parents.get(tid,()))
        if t.get("reused_from"):
            refs.add(t["reused_from"])
        require(refs <= kept.keys(),"noncore dependency "+tid)
        require(all(kept[p]["unit_id"]==t["unit_id"] for p in refs),"mixed images "+tid)
    view = copy.copy(tr)
    view.tasks = kept
    return view,dict(diagnostic)


def check_solo_extras(tr):
    """Reuse the existing model-specific allowlist; also include unsuccessful planned evidence."""
    checked = {}
    seen = Counter()
    for tid,t in tr.tasks.items():
        if t["state"] not in RESULTS:
            continue
        if tid.startswith("solo/"):
            _,m,ident,*_ = tid.split("/")
            require(m in ("Q","G") and ident==t["unit_id"],"foreign solo request")
            actual = tr.models.get(tid)
            require(actual==m,"wrong solo producer "+tid)
            _model_only(tr,tid,m,ident,checked.setdefault((m,ident),set()))
            seen[m+"_requests"] += 1
        elif tid.startswith("graph/X"):
            _,code,ident = tid.split("/")
            m = code.split("-")[1]
            require(m in ("Q","G") and ident==t["unit_id"],"wrong solo graph")
            for parent in tr.parents.get(tid,()):
                _model_only(tr,parent,m,ident,checked.setdefault((m,ident),set()))
            seen[m+"_graphs"] += 1
    return dict(seen)


def verified(tr):
    view,diagnostic = core_projection(tr)
    results = Replay(view).run()
    summary = json.loads(results["summary.json"])
    require(summary["graph_count"]==36*len(tr.cfg["sources"]), "wrong core graph inventory")
    details = dict(summary,extra_graph_counts=diagnostic,solo_extra_lineage=check_solo_extras(tr),
                   conditions_sha256=digest(results["conditions.tsv"]))
    results["status.json"] = (json.dumps(details,sort_keys=True,indent=2)+"\n").encode()
    return results,details


def verify_run(name):
    require(re.fullmatch("[a-zA-Z0-9_-]{1,60}",name),"bad source name")
    root = EXP/"runs"/name
    pins = ("manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl","checks.jsonl")
    before = {k:sha(root/k) for k in pins}
    tr = Trial(root)
    phase = tr.cfg["phase"]
    require(phase in ("smoke","dev8","dev40","test") and read(root/"manifest.json")["experiment"]=="015",
            "not a 015 core parent")
    from run_core import select
    require(select(phase)==tr.cfg["sources"],"wrong image population")
    results,details = verified(tr)
    require(before=={k:sha(root/k) for k in pins},"run changed during check")
    return results,details


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run")
    opts = cli.add_mutually_exclusive_group()
    opts.add_argument("--save",action="store_true")
    opts.add_argument("--check",action="store_true")
    a = cli.parse_args()
    files,proof = verify_run(a.run)
    output = HERE/"reports"/f"{a.run}-{proof['events']}"
    if a.save:
        output.mkdir(parents=True,exist_ok=False)
        for f,blob in files.items():
            with (output/f).open("xb") as stream:
                stream.write(blob)
    if a.save or a.check:
        require(all((output/f).read_bytes()==blob for f,blob in files.items()),"report changed")
    print(json.dumps(proof,ensure_ascii=False,indent=2))
