"""Image-only 016 graph and count follow-up. Import sealed DINO results, never load a detector."""
import argparse
import os
import sys
from pathlib import Path
from collections import Counter
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent
sys.path.insert(0,str(MEDIA))
import bin_probe as parent
from bin_probe import (EXP,ROOT,need,sha,read,write,packed,digest,lines,store,r,Journal,lock,utc)
sys.path.insert(0,str(EXP/"rack_eval"))
# The CPU archive reader masks CUDA on import. Preserve the launcher's environment for llama-server.
with patch.dict(os.environ, {}):
    from archive import Archive,verify_detector,selected
    from isolation.replay import payload_sha, check_query

RUN = "bin-graphs-v1"
DEST = HERE/".local"/"runs"/RUN
COUNT = ("Count all visible individual objects in the main bin or storage compartment. "
         "Count distinct copies separately even when they look identical. Include partially visible objects. "
         "Exclude the storage compartment itself, objects outside it, and surrounding equipment. "
         "Do not infer hidden contents. Return a JSON object with count as a nonnegative integer.")
CODES = ["R2-D","R1-Q","C-Q","R1-G","C-G",*r.REFINE]
PHASES = ("Q","G","verifyQ","verifyG")
POLICY = dict(direct="C",all_nodes="all",primary="inside",sensitivity="inside_or_on",
              parent="largest central bin-like label, then central kind=container, by area, then ID",
              edge="unique subject to selected immediate parent, exclude conflicting parents and cycles",
              missing_parent="unavailable",no_edges="zero with no evidence of emptiness",
              iou=[.3,.5,.7],primary_iou=.5)


def direct(model,raw):
    return r.v.request(model,COUNT,raw,r.v.obj(count=dict(type="integer",minimum=0)))


def number(data):
    need(isinstance(data,dict) and set(data)=={"count"} and type(data["count"]) is int and data["count"]>=0,
         "not a nonnegative count")
    return data["count"]


def phase(c):
    if c=="R2-D":
        return "import"
    return ("verify" if c in r.REFINE else "")+c[-1]


def parents(c,ident):
    return [p+"/"+ident for p in r.upstream(c)] if c in r.REFINE else []


def load_dino():
    """Use only the primary R2-D, including the original 5 raw archives and 0.30 reduction trace."""
    rows,anchors,runs = [],{},{}
    for tag in parent.SPECS:
        plan = parent.planning(tag)
        src = Archive(MEDIA/".local/runs"/plan["run"])
        man = read(src.folder/"manifest.json")
        need(man["split"]=="development" and {k:v for k,v in src.cfg.items() if k!="assets"}==plan,
             "parent config "+tag)
        runs[tag] = dict(name=src.name,manifest=sha(src.folder/"manifest.json"),files=src.pin,
                         fp=src.fp,assets=digest(src.cfg["assets"]))
        for item in plan["sources"]:
            ident = item["id"]
            src.raw(ident)
            row,deps = verify_detector(src,item,"R2-D",plan["queries"],"gpu")
            with parent.Image.open(ROOT/item["path"]) as image:
                size=image.size
            for query in deps:
                ask,answer,path,_ = src.evidence(query)
                check_query(query,ask,answer,(src.folder/path).with_name("raw.npz"),size)
            tid = row["task_id"]
            need(row["outcome"]=="ok" and tid=="R2-D/"+ident and ident not in anchors,"missing D anchor")
            _,out,ref,_ = src.evidence(tid)
            record = dict(run=src.name,tag=tag,task=tid,source_ref=ref,output=sha(src.folder/ref),
                          source_sha256=item["sha256"],requests={k:selected(src,k) for k in [*deps,tid]},
                          raw_sha256=[src.evidence(k)[1]["raw_sha256"] for k in deps],
                          imported_result=digest(out))
            rows.append(item)
            anchors[ident] = (record,out)
        src.check_pin()
    need(len(rows)==len(anchors)==30 and len({x["sha256"] for x in rows})==30,"source set changed")
    return sorted(rows,key=lambda x:x["id"]),anchors,runs


def make(c,raw,prior):
    """Reproduce recognition.process including original upstream merge, provenance and no-candidates case."""
    if c.startswith("C-"):
        return direct(c[-1],raw),None
    if c.startswith("R1-"):
        return r.graph_request(c[-1],raw),None
    names = r.upstream(c)
    need([k.split("/")[0] for k in prior]==names,"wrong parent order")
    pool,trace = r.merge([(k.split("/")[0],result["nodes"]) for k,result in prior.items()])
    if not pool:
        return dict(no_candidates=True,parents=list(prior)),[]
    return dict(r.graph_request(c[-1],raw,pool),source_scope=names,trace=trace),pool


def task(src,c,a):
    ident = src["id"]
    copy = c=="R2-D"
    inputs = [src["sha256"]]
    if copy:
        inputs.append(a["requests"][a["task"]]["response_artifact_id"])
    return dict(task_id=c+"/"+ident,condition_id=c,unit_id=ident,stage="import" if copy else "record",
                parent_task_ids=parents(c,ident),input_artifact_ids=inputs,
                meta=dict(phase=phase(c),model=None if copy else c[-1]))


def schedule(rows,anchors):
    listing = []
    for item in rows:
        ident = item["id"]
        raw = (ROOT/item["path"]).read_bytes()
        need(digest(raw)==item["sha256"],"different input bytes")
        a,out = anchors[ident]
        for c in CODES:
            spec = task(item,c,a)
            if c=="R2-D":
                extra = dict(source=a,action="reference_only")
            elif c in r.REFINE and not c.startswith("R3-"):
                extra = dict(action="derive_after_R1")
            else:
                req,pool = make(c,raw,{a["task"]:out} if spec["parent_task_ids"] else {})
                extra = dict(action="query" if pool!=[] else "empty",request=digest(req),
                             canonical=payload_sha(req,raw) if pool!=[] else None)
            listing.append(dict(spec,**extra))
    return listing


def preflight(save=False):
    rows,anchors,runs = load_dino()
    listing = schedule(rows,anchors)
    stages = Counter(a["meta"]["phase"] for a in listing)
    need(len(listing)==len({x["task_id"] for x in listing})==390 and
         stages=={"import":30,"Q":60,"G":60,"verifyQ":120,"verifyG":120},"task count")
    code = [HERE/f for f in ("trial.py","trace_graph.py","counts.py","report.py")]
    code += [MEDIA/"source.py",MEDIA/"bin_probe.py",MEDIA/"bin_eval.py",EXP/"recognition.py",
             EXP/"rack_eval/archive.py",EXP/"local_compare/records.py"]
    code += [EXP.parent/"015"/f for f in ("sg_log.py","run_core.py","vision.py","isolation/replay.py")]
    cfg = dict(run=RUN,dataset="bin-graphs",split="development",parents=runs,sources=rows,
               phases=list(PHASES),conditions=CODES,counts=stages,policy=POLICY,direct_prompt=COUNT,
               parent_condition="R2-D",reuse_detector_only=True,cache=False,
               planned=digest(lines(listing)),code={p.relative_to(ROOT).as_posix():sha(p) for p in code})
    store(HERE/"plan.json",packed(cfg)+b"\n",save)
    store(HERE/"tasks.jsonl",lines(listing),save)
    print("verified",RUN,stages,digest(cfg),flush=True)
    return cfg,anchors


def reserve(log,cfg,anchors):
    expected = set()
    for item in cfg["sources"]:
        a,out = anchors[item["id"]]
        need(digest(out)==a["imported_result"] and a["source_sha256"]==item["sha256"],"D binding mismatch")
        for c in CODES:
            ticket = task(item,c,a)
            tid = ticket["task_id"]
            log.plan(tid,c,ticket["stage"],item["id"],parents=ticket["parent_task_ids"],
                     inputs=ticket["input_artifact_ids"],meta=ticket["meta"])
            expected.add(tid)
            if c=="R2-D":
                need(tid==a["task"],"foreign reference")
                saved = log.execute(tid,dict(imported=a),lambda _:out,cacheable=False)
                need(saved==out,"changed imported D output")
    need(expected==set(log.tasks),"different tasks")


def request(server,folder,c,req,raw,pool):
    if not c.startswith("C-"):
        return r.visual(server,folder,req,raw,"graph",pool)
    result = server.call(folder,req,raw,"count")
    if "_outcome" not in result:
        try:
            result["count"] = number(result["data"])
        except ValueError as ex:
            result.update(_outcome="invalid",error=str(ex))
    return result


def export(log,cfg):
    output = []
    for item in cfg["sources"]:
        for c in CODES:
            tid = c+"/"+item["id"]
            work = log.tasks[tid]
            if work["state"] in ("planned","running"):
                continue
            response = log.result(tid) or {}
            ref = log.artifacts[work["response_artifact_id"]]["path"] if "response_artifact_id" in work else None
            output.append(dict(log.base,**{k:v for k,v in item.items() if k!="path"},
                 condition=c,task_id=tid,source_ref=ref,outcome=work.get("outcome",work["state"]),
                 text="",nodes=response.get("nodes",[]),edges=response.get("edges",[]),
                 direct_count=response.get("count"),imported=c=="R2-D"))
    write(log.folder/"predictions.jsonl",lines(output))
    return log.snapshot()


def todo(log,stage):
    selected = []
    for tid,t in log.tasks.items():
        if t["meta"]["phase"]!=stage or t["state"] not in ("planned","running"):
            continue
        need(all(log.tasks[k]["state"] not in ("planned","running") for k in t["parent_task_ids"]),
             "finish Q and G before verification")
        if any(log.tasks[k].get("outcome")!="ok" for k in t["parent_task_ids"]):
            log.skip(tid,"input unavailable")
        else:
            selected.append(tid)
    return selected


def process(log,pending,server):
    for i,tid in enumerate(pending,1):
        work = log.tasks[tid]
        c = work["condition_id"]
        need(c!="R2-D" and server.m==c[-1],"wrong server")
        raw = (ROOT/next(s for s in log.bin_inputs if s["id"]==work["unit_id"])["path"]).read_bytes()
        need(digest(raw)==work["input_artifact_ids"][0],"image changed")
        prior = {k:log.result(k) for k in work["parent_task_ids"]}
        req,pool = make(c,raw,prior)
        if pool==[]:
            log.execute(tid,req,lambda _:dict(nodes=[],edges=[],trace=pool),cacheable=False)
        else:
            log.execute(tid,req,lambda f:request(server,f,c,req,raw,pool),cacheable=False)
        if i%5==0 or i==len(pending):
            print(tid,i,len(pending),log.snapshot()["outcomes"],flush=True)


def run(cfg,anchors,stages):
    need(DEST.resolve()==DEST,"wrong destination")
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(DEST/"writer.lock"):
        current = r.check_model_files()
        need(all(t["assets"]==digest(current) for t in cfg["parents"].values()),"different assets")
        fixed = dict(run_id=RUN,split="development",schema_version=1,experiment="016",config=cfg,config_sha256=digest(cfg))
        f = DEST/"manifest.json"
        if not f.exists():
            write(DEST/"sources.jsonl",lines(cfg["sources"]))
            write(DEST/"conditions.jsonl",lines([dict(condition=c) for c in CODES]))
            write(f,dict(fixed,created=utc()))
        else:
            prev = read(f)
            need(all(prev[k]==v for k,v in fixed.items()),"configuration changed")
        log = Journal(DEST,digest(cfg))
        reserve(log,cfg,anchors)
        log.bin_inputs = cfg["sources"]
        print(export(log,cfg),flush=True)
        for stage in stages:
            log.append("checks",stage=stage,event="start",pid=os.getpid(),argv=sys.argv)
            try:
                pending = todo(log,stage)
                if pending:
                    with r.monitor(log,stage),r.v.Server(stage[-1],DEST).running() as server:
                        process(log,pending,server)
            except BaseException as ex:
                log.append("checks",stage=stage,event="error",message=str(ex))
                raise
            finally:
                print(stage,export(log,cfg),flush=True)
            log.append("checks",stage=stage,event="end")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["plan","check","all",*PHASES])
    a=p.parse_args()
    opts,imported = preflight(a.stage=="plan")
    if a.stage not in ("plan","check"):
        run(opts,imported,PHASES if a.stage=="all" else [a.stage])
