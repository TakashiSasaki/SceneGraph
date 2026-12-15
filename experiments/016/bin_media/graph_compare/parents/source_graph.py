"""Read selected raw DINO references and R3 attempts. No writable journal or GPU calls."""
from collections import defaultdict
import json
import os

for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
from roots import HERE, analyze, check
import trial as t
from trace_graph import validate_call
from trial import digest, read, sha
import counts
import report

BASE = HERE.parent/"reports"/t.RUN
PIN = "5a3e5de882b7f52789f7f0743e39c7c40201d5e840bd1c34a8181d0c89d9839b"
D = "R2-D"
Q,G = "R3-Q","R3-G"
ARMS = (D,Q,G)


def body(archive,obs,raw,dino):
    c = obs["condition"]
    tid = obs["task_id"]
    task = archive.tasks[tid]
    row = archive.row(tid)
    check(row["outcome"]=="ok" and task["state"]=="finished" and not task["cacheable"]
          and all(obs[k]==v for k,v in row.items()) and counts.derive(row)==obs["counts"],"observation drift")
    req,out,path,_ = archive.evidence(tid)
    if c==D:
        check(row["imported"] and req==dict(imported=obs["evidence"]["origin"])
              and digest(out)==req["imported"]["imported_result"],"wrong R2 reference")
        return
    parents = {dino["task_id"]:dino}
    expected,pool = t.make(c,raw,parents)
    check(task["parent_task_ids"]==list(parents) and req==expected and pool
          and task["input_artifact_ids"]==[row["sha256"]],"different image, graph request, or D parent")
    # The existing R3 run renumbers no candidates. This is essential for cross-model ID comparisons.
    check(pool==[dict(n,origin=D) for n in dino["nodes"]] and all(x["kept"] and x["old_id"]==x["new_id"]
          for x in req["trace"]),"cannot compare DINO IDs directly")
    info = validate_call(archive,row,raw,req,out,path,c[-1])
    info.update(merged=len(pool),trace=req["trace"])
    decoded = t.r.decode(c[-1],out["data"],pool)
    check(info==obs["evidence"] and all(out[k]==v for k,v in decoded.items()),"changed raw response")
    return out["data"]["edges"]


def source():
    check(sha(BASE/"summary.json")==PIN,"different source report")
    summary = read(BASE/"summary.json")
    arc = t.Archive(t.DEST)
    check(summary["run"]==t.RUN and summary["proof"]["files"]==arc.pin
          and summary["proof"]["config"]==arc.fp and arc.cfg==read(t.HERE/"plan.json"),"parent archive mismatch")
    for path,expected in arc.cfg["code"].items():
        check(sha(t.ROOT/path)==expected,"different recipe "+path)
    blob = (BASE/"observed.jsonl").read_bytes()
    obs = list(map(json.loads,blob.splitlines()))
    check(digest(blob)==summary["hashes"]["observed.jsonl"] and digest(obs)==summary["proof"]["predictions"],
          "changed observations")
    index = {r["task_id"]:r for r in obs}
    check(len(index)==len(obs)==390 and len(arc.sources)==30,"bad source coverage")
    predictions,records = [],{}
    for ident in sorted(arc.sources):
        raw = arc.raw(ident)
        arms = {c:index[c+"/"+ident] for c in ARMS}
        refs = {c:body(arc,arms[c],raw,arms[D]) for c in ARMS}
        pool = {n["id"]:n for n in arms[D]["nodes"]}
        check(len(pool)==len(arms[D]["nodes"]),"duplicate DINO candidate")
        records[ident] = arms
        for c,peer in ((Q,G),(G,Q)):
            info = analyze(arms[c],arms[peer],refs[c],pool)
            predictions.append(dict(id=ident,condition=c,tag=arms[c]["tag"],source_ref=arms[c]["source_ref"],
                attempt=arms[c]["evidence"]["attempt"],response=arms[c]["evidence"]["answer_sha256"],**info))
    arc.check_pin()
    return predictions,records


def ground_truth(records):
    """Access inventory only after all 60 choices and counterfactuals have been fixed."""
    import bin_eval as evaluation
    summary = read(BASE/"summary.json")
    docs = {}
    for tag in t.parent.SPECS:
        group = evaluation.after(tag,t.parent.planning(tag))
        check(not docs.keys()&group.keys(),"overlapping image IDs")
        docs.update(group)
    check(docs.keys()==records.keys() and evaluation.GOLD==summary["truth"],"different annotation set")
    for key in ("scores.jsonl","changes.jsonl"):
        check(sha(BASE/key)==summary["hashes"][key],"changed "+key)
    scores = list(map(json.loads,(BASE/"scores.jsonl").read_bytes().splitlines()))
    selected = {(r["id"],r["condition"],r["rule"]):r for r in scores if r["condition"] in ARMS}
    check(len(scores)==990 and len(selected)==210,"missing original score")
    replicas,groups = {},defaultdict(list)
    for ident,arms in records.items():
        for c,row in arms.items():
            for r in report.score_row(row,docs[ident],evaluation.assign):
                key = (ident,c,r["rule"])
                check(selected[key]==r,"cannot reproduce original score "+str(key))
                replicas[key]=r
                groups["/".join((r["tag"],c,r["rule"]))].append(r)
                groups["/".join((r["tag"],r["view"],c,r["rule"]))].append(r)
    check(replicas==selected and all(report.summarize(g)==summary["groups"][k] for k,g in groups.items()),
          "aggregate does not reproduce the source")
    return docs,selected,evaluation.assign
