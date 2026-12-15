"""Verify a scoped extension and then score its fixed graph, detector and common-pair cohorts."""
from collections import ChainMap,Counter,defaultdict
import argparse
import json
from pathlib import Path

from selection import EXP,outputs,require,resolve,summary
import run
import sg_log as log
import evaluate_core as ec
import evaluate_extras as ee
import detector_extras as dx


class Snapshot(ee.Snapshot):
    def __init__(self,folder,source):
        super().__init__(folder)
        cfg=self.config
        require(cfg["kind"]=="scoped-extensions" and cfg["source_run"]==source.run_id
                and cfg["source_sha256"]==source.hashes and cfg["source_config_sha256"]==source.fp
                and cfg["sources"]==source.config["sources"] and cfg["phase"]==source.config["phase"],
                "Wrong source run")
        require(self.tasks.keys().isdisjoint(source.tasks),"Source task shadowed")
        for k,v in cfg["code"].items():
            require(log.sha(EXP/k)==v==log.sha(self.folder/"recipe"/k),"Code drift "+k)
        self.source=source
        self.local=self.tasks
        self.tasks=ChainMap(self.tasks,source.tasks)
        self.history=ChainMap(self.history,source.history)
        self.plan=cfg["plan"]
        for r in cfg["sources"]:
            p=(log.ROOT/r["path"]).resolve()
            require(p.is_relative_to(log.ROOT) and log.sha(p)==r["sha256"],"Changed source image "+r["id"])
            for tid in [f"D00/{r['id']}",*[f"{m}/objects/{r['id']}" for m in "QG"]]:
                source.check_raw(tid)
            for tid in source.tasks[f"D00/{r['id']}"]["parent_task_ids"]:
                source.check_raw(tid)
        if cfg["phase"]=="test":
            require(log.sha(run.FREEZE)==cfg["freeze_sha256"] and
                    run.plan_for("test",cfg["sources"])==self.plan,"Changed independent decision")
        choice=self.plan["decision"]
        ids=[s["id"] for s in cfg["sources"]]
        require(resolve(choice,ids,choice["sample_ids"],cfg["phase"])==self.plan,"Scope changed")
        expected=[dict(run_id=self.run_id,task_id=t,order=n,config_sha256=self.fp)
                  for n,t in enumerate(outputs(self.plan),1)]
        require(list(ec.prefix(folder/"inventory.jsonl"))==expected,"Changed output inventory")
        for artifact in ec.prefix(folder/"artifacts.jsonl"):
            path=(self.folder/artifact["path"]).resolve()
            require(path.is_relative_to(self.folder) and log.sha(path)==artifact["sha256"]
                    and artifact["artifact_id"]==log.digest([artifact["attempt_id"],artifact["path"]]),
                    "Corrupt extension artifact "+artifact["path"])
            self.artifacts[artifact["artifact_id"]]=artifact
        self.verify()

    def load(self,tid,request=False):
        if tid in self.source.tasks:
            return self.source.load(tid,request)
        return super().load(tid,request)

    def status(self,tid,first):
        if tid in self.source.tasks:
            # Keep the parent scorer's per-edge handling. ee.score checks the
            # dependencies of any saved graph consumed by the *specific* child view.
            return self.source.status(tid,first)
        status=super().status(tid,first)
        ref=self.local.get(tid,{}).get("external")
        if ref and status=="ok":
            return self.source.status(ref["source_task"],first)
        return status

    def direct(self,tid):
        if tid in self.source.tasks:
            return self.source.direct(tid)
        parents=super().direct(tid)
        ref=self.local[tid].get("external")
        return parents+[ref["source_task"]] if ref else parents

    def verify(self):
        for key,t in self.local.items():
            if t["state"] not in ("finished","reused"):
                continue
            end=self.history[t.get("reused_from",key)][-1]
            require(t["output_artifact_ids"]==end["output_artifact_ids"],"Changed output references")
            if t["state"]=="finished":
                require(end["parent_attempt_ids"]==[self.tasks[p]["selected_attempt_id"]
                        for p in t["parent_task_ids"]],"Changed parent attempts "+key)
            req=self.load(key,True)
            result=self.load(key)
            if t["outcome"]!="ok":
                continue
            files={Path(self.artifacts[a]["path"]).name:self.artifacts[a]["sha256"]
                   for a in t["output_artifact_ids"]}
            if "external" in t:
                ref=t["external"]
                origin=self.source.find(t,req["request"])
                require(ref==req["external"] and ref["source_task"]==origin and origin
                        and ref["source_run"]==self.source.run_id
                        and ref["source_response"]==self.source.tasks[origin]["response_artifact_id"]
                        and ref["source_attempt"]==self.source.tasks[origin]["selected_attempt_id"]
                        and ref["source_request"]==self.source.tasks[origin]["request_sha256"]
                        and result==self.source.load(origin),"Different reused response "+key)
            elif t["stage"]=="dino_query":
                require(files.get("raw.npz")==result["raw_sha256"] and
                        req["image_sha256"]==result["image_sha256"] and req["query"]==result["query"],
                        "Missing raw detector query "+key)
            elif req.get("model") in ("Q","G"):
                require(files.get("response.bin")==result["response_sha256"],"Missing VLM bytes "+key)
            elif t["stage"]=="dino_postprocess":
                parents=t["parent_task_ids"]
                require(req["tasks"]==parents and req["responses"]==[
                        self.tasks[p]["response_artifact_id"] for p in parents],"Wrong detector parents")
                ident=t["unit_id"]
                if key.startswith("V03/"):
                    pairs=dx.fixed_pairs(ident,self.source.result(f"D00/{ident}",False)["nodes"])
                    inputs=[f"V03/{ident}/{n}-{k}-{pred}" for n in range(len(pairs))
                            for k in (0,1) for pred in (*dx.PREDICATES,"and")]
                    require(parents==[f"D00/{ident}",*inputs] and len(result["pairs"])==len(pairs),
                            "Missing V03 controls")
                    for pair,record in zip(pairs,result["pairs"],strict=True):
                        require([r["id"] for r in record["local"]]==[r["id"] for r in pair]
                                and len(record["decisions"])==8,"Different V03 pair")
                if key.startswith("D07/"):
                    require(len(set(parents))==41,"Missing tile query")
            elif t["stage"] in ("graph","consensus"):
                self.direct(key)
                ee.check_counts(self,key,result)


def audit(s):
    wanted=set(outputs(s.plan))
    actual={k for k,t in s.local.items() if t["stage"] in ("graph","consensus","dino_postprocess")}
    require(actual<=wanted,"Out-of-scope outputs "+str(sorted(actual-wanted)[:4]))
    allowed={r["id"]:r for r in s.plan["records"]}
    by_code=defaultdict(Counter)
    for key in sorted(wanted):
        f=key.split("/")[1] if key.count("/")==2 else key.split("/")[0]
        if key in s.local:
            t=s.local[key]
            require(t["unit_id"]==key.split("/")[-1] and t["condition_id"]==f,
                    "Wrong condition or image for "+key)
        by_code[f][s.status(key,False)]+=1
    for key,t in s.local.items():
        r=allowed[t["unit_id"]]
        if key.startswith(("V03/","consensus/T02-","graph/T02-")):
            require(r["v03"] and (key.startswith("V03/") or r["t02"]),"Outside common subset")
        if t["stage"]=="dino_query":
            require(key.split("/")[0] in r["detectors"] or
                    ("D02" in r["detectors"] and key.startswith("D01/")) or
                    (key.startswith("combo/H09/") and r["h09"]),"Unselected detector query "+key)
    pending=sum(v for row in by_code.values() for status,v in row.items() if status in ec.PENDING)
    physical=[t for t in s.local.values() if t["state"]=="finished" and "external" not in t]
    calls=Counter(t["stage"] for t in physical if t["stage"] not in ("graph","consensus","dino_postprocess"))
    return dict(**summary(s.plan),event_seq=s.seq,terminal_outputs=len(wanted)-pending,pending_outputs=pending,
                states=dict(by_code),external_references=sum("external" in t for t in s.local.values()),
                reused=sum(t["state"]=="reused" for t in s.local.values()),
                new_inference_tasks=calls,actual_attempts=sum(len(s.history[t["task_id"]]) for t in physical),
                local_failures=Counter(t["outcome"] for t in physical if t["outcome"]!="ok"),
                all_attempt_seconds=sum(a["duration_s"] or 0 for t in s.local if "external" not in s.local[t]
                                        for a in s.history.get(t,[])),
                terminal=not pending and not any(t["state"] in ec.PENDING for t in s.local.values()))


def detectors(s,gt,first,views):
    i=gt["id"]
    rows={}
    for name in ["D00",*views]:
        k=name[:3]+"/"+i
        state=s.status(k,first)
        obj=s.result(k,first)
        if obj and name!="D00":
            obj=obj[name]
        if obj and obj.get("status")=="invalid":
            state="invalid_coordinate"
        nodes=[dict(n,uid=n["id"]) for n in obj["nodes"]] if obj and state=="ok" else []
        data=ec.detect(gt,nodes)
        rows[name]=dict(**data,state=state,hit=data["both"],e=0,
                        normal_empty=state=="ok" and not nodes,
                        sensitivity={str(t):ec.detect(gt,nodes,t)["both"] for t in (.3,.7)})
    return rows


def phrases(s,gt,first):
    i=gt["id"]
    p=s.result("D00/"+i,first)
    nodes=[dict(n,uid=n["id"]) for n in p["nodes"]] if p else []
    d=ec.detect(gt,nodes)
    pairs=dx.fixed_pairs(i,nodes)
    allowed={frozenset(r["id"] for r in pair) for pair in pairs}
    eligible=any(frozenset((a,b)) in allowed for a in d["subject"]["matches"] for b in d["object"]["matches"])
    resp=s.result("V03/"+i,first)
    states=s.status("V03/"+i,first)
    rules=dx.rules(nodes)
    rows={}
    for code in ("V01","V02","V03"):
        source=resp if code=="V03" else rules[code]
        state=states if code=="V03" else s.status("D00/"+i,first)
        edges=[e for e in source["edges"] if frozenset((e["subject_id"],e["object_id"])) in allowed] if source else []
        found,rev,_,_=ec.match(gt,d,edges)
        rows[code]=dict(id=i,group=gt["group"],state=state,both=d["both"],target_in_scope=eligible,
                        sampled_pairs=len(allowed),e=len(edges),hit=bool(found),reverse=bool(rev))
    rows["V03"]["reasons"]=Counter(t["reason"] for r in (resp or {}).get("pairs",[]) for t in r["decisions"])
    return rows


def paired(rows,base,weights):
    results={}
    for code,values in rows.items():
        if code==base:
            continue
        ids=tuple(r["id"] for r in values)
        if ids not in weights:
            weights[ids]=ec.bootstrap_weights(values)
        results[code]=dict(base=base,**ec.compare(rows[base],values,weights[ids]))
    if "V03" in rows:
        ids=tuple(r["id"] for r in rows["V03"])
        results["V03_vs_V02"]=dict(base="V02",**ec.compare(rows["V02"],rows["V03"],weights[ids]))
    return dict(rows=dict(rows),comparisons=results,
                summary={k:dict(images=len(rs),states=Counter(r["state"] for r in rs),
                                 hits=sum(r["hit"] for r in rs),both=sum(r["both"] for r in rs),
                                 edges=sum(r["e"] for r in rs)) for k,rs in rows.items()})


def evaluate(s,targets):
    status=audit(s)
    require(status["terminal"],"Complete scoped tasks before scoring")
    require([t["id"] for t in targets]==[r["id"] for r in s.plan["records"]],"Target order changed")
    weights={}
    def view(first):
        rows,core=defaultdict(list),defaultdict(list)
        detection,phrase=defaultdict(list),defaultdict(list)
        for r,gt in zip(s.plan["records"],targets,strict=True):
            for name,value in detectors(s,gt,first,s.plan["detector_views"]).items():
                detection[name].append(value)
            if r["v03"]:
                for name,value in phrases(s,gt,first).items():
                    phrase[name].append(value)
            for family,kind in [("graphs","graph"),("consensus","consensus")]:
                for code in r[family]:
                    tid=f"{kind}/{code}/{r['id']}"
                    dependencies=s.closure([tid])
                    for suffix in ee.secondary(code):
                        k=code+(":"+suffix if suffix else "")
                        rows[k].append(ee.score(s,gt,tid,suffix,dependencies,first))
        controls=ee.contrasts(set(rows)|set(s.core))
        for model in "QG":
            if f"H10-{model}-low" in rows:
                controls[f"X02-{model}-tiles",f"H10-{model}-low"]=["tile_endpoint_coverage"]
        need={k for pair in controls for k in pair if k in s.core}
        for gt in targets:
            pools,det=ec.pools(s.source,gt,first)
            for code in sorted(need):
                c=s.core[code]
                result=ec.score(s.source,gt,c,first,pools[c["nodes"]],det[c["nodes"]])
                core[code].append({k:result[k] for k in ("id","group","state","both","hit","e")})
        return dict(**ee.summarize_view(rows,core,controls,weights),detector=paired(detection,"D00",weights),
                    phrase=paired(phrase,"V01",weights),core_controls=dict(core))
    return dict(run_id=s.run_id,source=s.source.run_id,config_sha256=s.fp,phase=s.config["phase"],
                inventory=status,first=view(True),selected=view(False),bootstrap=dict(seed=ec.SEED,reps=ec.REPS),
                caveat="First-attempt derivatives requiring recovered parent graph inputs are censored. "
                       "One designated positive per image. Detection hits mean endpoints. V03 uses the same "
                       "sampled D00 pairs as V01 and V02 in the phrase table. No human precision labels. "
                       "Timing excludes server startup, storage and referenced parent calls. Not BUD3.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("--audit-only",action="store_true")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--out",type=Path)
    group.add_argument("--check",type=Path)
    args=parser.parse_args()
    folder=run.directory(args.run)
    cfg=log.read(folder/"manifest.json")["config"]
    source=run.Source(run.directory(cfg["source_run"]))
    snap=Snapshot(folder,source)
    if args.audit_only:
        result=audit(snap)
    else:
        require(audit(snap)["terminal"],"No partial test scoring")
        targets,checksum=ec.targets(snap)
        result=evaluate(snap,targets)
        result.update(annotation_sha256=checksum,aliases_sha256=log.sha(ec.ALIASES))
    require(source.hashes==run.seal(source.folder),"Source changed during validation")
    blob=log.packed(result)+b"\n"
    if args.out:
        path=args.out.resolve()
        require(not any(path.is_relative_to(p.resolve()) for p in
                        (run.RUNS,EXP/"dataset",EXP/"diagnostics")),"Choose an independent report path")
        with path.open("xb") as f:
            f.write(blob)
    if args.check:
        require(args.check.read_bytes()==blob,"Report differs from saved bytes")
    print(json.dumps(result.get("inventory",result),indent=2))


if __name__=="__main__":
    main()
