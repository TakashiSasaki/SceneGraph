"""Derive scored subsets only from DINO boxes and each model's direct count."""
import argparse
import json
import os
from pathlib import Path
import sys

for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
HERE = Path(__file__).resolve().parent
GRAPH = HERE.parent
COUNTS = GRAPH.parents[1]/"bin_counts"
sys.path[:0] = [str(GRAPH),str(COUNTS)]
import rules
import trial
import trace_graph
from trial import need,read,sha,digest,lines,packed,store,ROOT

POLICIES = ("original","full")
MODELS = ("base","C-Q","C-G")
SEALED = HERE/"selected"


def limit(proposals,policy,count):
    """No item names, data identifiers, model identity or ground truth are allowed here."""
    need(policy in POLICIES and (count is None or type(count) is int and count>=0),"invalid count or policy")
    support = rules.choose(proposals,policy)["selected"]
    order = sorted(support,key=lambda i:(-proposals[i]["score"],proposals[i]["bbox"],i))
    keep = sorted(order[:count]) if count is not None else None
    return dict(parent=support,rank=order,kept=keep,requested=count,
                deficit=max(0,count-len(order)) if count is not None else None)


def parents():
    # Re-read the original detector requests/outputs and the image-only direct prompts.
    cfg,anchors = trial.preflight()
    rows,pin = trace_graph.verify(trial.DEST,cfg,anchors)
    previous = GRAPH/"reports"/trial.RUN/"observed.jsonl"
    need(lines(rows)==previous.read_bytes(),"graph observations changed")
    file = COUNTS/"decisions-v1"/"decisions.jsonl"
    lock = read(file.with_name("manifest.json"))
    need(sha(file)==lock["digest"] and lock["code"][(COUNTS/"rules.py").relative_to(ROOT).as_posix()]
         ==sha(COUNTS/"rules.py"),"changed suppression decisions")
    prior = {(r["id"],r["policy"]):r for r in map(json.loads,file.read_bytes().splitlines())
             if r["condition"]=="R2-D" and r["policy"] in POLICIES}
    need(len(prior)==60,"missing R2-D decisions")
    return rows,prior,dict(graph=pin,observed=sha(previous),decisions=lock["digest"],parents=cfg["parents"])


def select(rows,prior):
    table = {(r["id"],r["condition"]):r for r in rows}
    need(len(table)==len(rows),"duplicate observations")
    for row in rows:
        if row["condition"]!="R2-D":
            continue
        ident = row["id"]
        nodes = row["nodes"]
        need(row["outcome"]=="ok" and len(nodes)==len({n["id"] for n in nodes}),"failed DINO")
        projected = [{k:n[k] for k in ("bbox","score")} for n in nodes]
        for policy in POLICIES:
            old = prior[ident,policy]
            need(old["task"]==row["task_id"] and old["before"]==digest(nodes),"wrong parent")
            for model in MODELS:
                direct = None if model=="base" else table[ident,model]
                if direct is not None:
                    need(all(row[k]==direct[k] for k in ("id","tag","frame_id","sha256")) and
                         not direct["nodes"] and not direct["edges"] and
                         (direct["outcome"]=="ok")== (direct["direct_count"] is not None),
                         "unrelated or invalid direct observation")
                total = len(nodes) if direct is None else direct["direct_count"]
                trace = limit(projected,policy,total)
                support = [nodes[i] for i in trace["parent"]]
                need(trace["parent"]==old["trace"]["selected"] and old["after"]==digest(support),
                     "different parent candidate set")
                if direct is None:
                    trace.update(requested=None,deficit=None)
                kept = trace["kept"]
                selected = None if kept is None else [nodes[i] for i in kept]
                yield dict(id=ident,tag=row["tag"],sha256=row["sha256"],frame_id=row["frame_id"],
                           model=model,policy=policy,dino_task=row["task_id"],before=old["before"],
                           parent_hash=old["after"],direct=direct["task_id"] if direct else None,
                           status=direct["outcome"] if direct else "ok",trace=trace,
                           selected_ids=[n["id"] for n in selected] if selected is not None else None,
                           output=digest(selected))


def generate(save=False):
    observed,prior,pin = parents()
    entries = list(select(observed,prior))
    need(len(entries)==len({(x["id"],x["model"],x["policy"]) for x in entries})==180,
         "wrong count limit grid")
    output = lines(entries)
    code = (HERE/"PLAN.md",HERE/"choose_limits.py",GRAPH/"trial.py",GRAPH/"trace_graph.py",COUNTS/"rules.py")
    receipt = dict(split="development",post_hoc=True,additional_inference=0,rows=len(entries),parents=pin,
                   decisions=digest(output),code={p.relative_to(ROOT).as_posix():sha(p) for p in code})
    store(SEALED/"decisions.jsonl",output,save)
    store(SEALED/"receipt.json",packed(receipt)+b"\n",save)
    return entries,{r["id"]:r for r in observed if r["condition"]=="R2-D"},receipt


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    _,_,receipt = generate(p.parse_args().save)
    print(receipt["rows"],receipt["decisions"])
