"""Single-owner transfer run. Questions, annotations and reference masks are not read."""
import argparse
from collections import defaultdict,Counter
from contextlib import nullcontext,ExitStack
from functools import lru_cache
from itertools import combinations
import io
import sys
from pathlib import Path

from PIL import Image
import routes as p
from routes import (HERE,ROOT,EXP,RUN,PLAN,s,v,info,baseline,require,sha,digest,read,packed,
                    save_or_check,stream_rows,CAP,LOCAL_CAP,CROPS)
from sg_log import Journal,lock,write
import recognition as r

DESCRIPTION = ("In English describe only the visible objects and storage structures in this single photograph. "
               "Identify separate instances by visible position, distinguishing text and color. State direct "
               "containment, support, adjacent books and furniture placement explicitly when evident. "
               "Do not invent unseen contents. Use at most 350 words.")
STAGES = ("sourcesQ","sourcesG","linksQ","linksG","assemble")


def key(x):
    return x["models"]


def prepare(cfg,save):
    manifest = dict(experiment="016",run_id=RUN.name,split="development",
        config=dict(settings=digest(cfg),sources=cfg["panel"],arms=cfg["arms"],
           baseline=sha(HERE/"baseline/all/receipt.json"),assets=read(HERE/"baseline/plan.json")["assets"]))
    manifest["config_sha256"] = digest(manifest["config"])
    save_or_check(RUN/"manifest.json",packed(manifest)+b"\n",save)
    return manifest


def material(job):
    k,m,b = job["stage"],job.get("model"),job["raw"]
    size = job["size"]
    if k in ("import","graph"):
        result = job["value"]
        return dict(operation=k,receipt=digest(result),inputs=job["parents"]),None,None
    rect = job.get("rect")
    if rect:
        with Image.open(io.BytesIO(b)) as raw:
            b = s.dx._region(raw.convert("RGB"),rect)
    if k in ("objects","crop"):
        if k=="crop" and job["source"].startswith("J"):
            return r.graph_request(m,b),b,lambda d:p.local_graph(m,d,rect,size,True)
        box = rect or [0,0,*size]
        limit = LOCAL_CAP if rect else CAP
        spec = s.visual_request(m,"objects",b,limit)
        def decode(d):
            data = s.normalize_items(d,"objects",m,box,size,limit)
            return dict(nodes=data["items"],edges=[],hit_limit=data["hit_limit"])
        return spec,b,decode
    if k=="probe":
        return p.search_request(m,b,job["pool"]),b,lambda d:p.select_region(m,b,d)
    if k=="description":
        return v.request(m,DESCRIPTION,b),b,None
    require(k in ("F","P","text"),"unknown request")
    spec,b,meta = p.relation(m,job["unit"],b,job["pool"],k,job.get("desc"))
    # Preserve the ID conversion as local provenance, outside the prompt.
    spec["coordinates"] = meta
    return spec,b,lambda d:p.relation_output(d,meta)


def invoke(server,job,spec,image,decoder,folder):
    if job["stage"] in ("import","graph"):
        return job["value"]
    if (job["stage"]=="P" or "rect" in job) and image is not None:
        write(folder/"crop.jpg",image)
    stage = "inventory" if job["stage"]=="objects" else job["stage"]
    answer = server.call(folder,spec,image,stage)
    if "_outcome" not in answer and decoder:
        try:
            answer.update(decoder(answer["data"]))
        except (ValueError,TypeError,KeyError,AttributeError,IndexError) as exc:
            answer.update(_outcome="invalid",error=str(exc))
    return answer


class Flow:
    """Expand each request batch before dispatch. Replay uses the same generators with a read-only consumer."""
    def __init__(self,cfg,base,j,audit=None):
        self.cfg,self.base,self.j,self.audit = cfg,base,j,audit
        self.routes = cfg["conditions"]
        self.origin = sorted({c["nodes"].split("+")[0] for c in self.routes})
        self.desc = {c["relation_model"] for c in self.routes if c["method"]=="text"}
        self.inputs = {}
        for x in cfg["panel"]:
            raw = (ROOT/x["path"]).read_bytes()
            require(digest(raw)==x["sha256"],"image changed")
            with Image.open(io.BytesIO(raw)) as im:
                self.inputs[x["id"]] = (raw,im.size,x["sha256"])
        self.consumed = set()
        self.cache = {}
        self.pool_cache = {}

    def result(self,k):
        if k not in self.cache:
            self.cache[k] = self.j.result(k)
        return self.cache[k]

    def job(self,tid,stage,i,parents=(),model=None,**fields):
        raw,size,h = self.inputs[i]
        return dict(tid=tid,stage=stage,unit=i,raw=raw,size=size,image=h,
                    parents=list(dict.fromkeys(parents)),model=model,**fields)

    def batch(self,jobs,server):
        work = {}
        for job in jobs:
            tid,k,i = job["tid"],job["stage"],job["unit"]
            fields = dict(condition=job.get("arm",job.get("source",k)),stage=k,unit=i,
                          parents=job["parents"],inputs=[job["image"]],
                          meta=dict(model=job["model"],region=job.get("rect"),signature=job.get("signature")))
            if tid in work:
                require(work[tid]==job,"incompatible repeated request")
                continue
            self.j.plan(tid,**fields)
            work[tid] = job
        for tid,job in work.items():
            if tid in self.consumed:
                continue
            self.consumed.add(tid)
            if job.get("skip"):
                self.j.skip(tid,job["skip"])
                continue
            if not self.audit and self.j.tasks[tid]["state"] in ("finished","reused"):
                continue
            spec,image,decoder = material(job)
            if self.audit:
                self.audit(job,spec,image,decoder)
            else:
                cache = job["stage"] in ("F","P","text")
                self.j.execute(tid,spec,lambda folder:invoke(server,job,spec,image,decoder,folder),cacheable=cache)

    def initial(self,m):
        for i in self.inputs:
            for origin in self.origin+(["D"] if m=="Q" else []):
                if origin!="D" and origin[-1]!=m:
                    continue
                if origin.startswith("O"):
                    yield self.job(origin+"/"+i,"objects",i,model=m,source=origin)
                else:
                    a = self.base[i,"R2-D" if origin=="D" else "R1-"+m]
                    data = p.limited(a) if a["outcome"]=="ok" else {"_outcome":"upstream_failed"}
                    yield self.job(origin+"/"+i,"import",i,source=origin,
                        value=dict(**data,external=digest(a),receipts=a["receipts"],original_outcome=a["outcome"]))
            if m in self.desc:
                yield self.job("desc-"+m+"/"+i,"description",i,model=m)

    def probes(self,m,crops):
        for origin in self.origin:
            if origin[-1]!=m:
                continue
            for i in self.inputs:
                base = origin+"/"+i
                g = self.result(base)
                if g is None:
                    continue
                probe = "probe-"+base
                if not crops:
                    yield self.job(probe,"probe",i,[base],m,source=origin,pool=g["nodes"])
                else:
                    result = self.result(probe)
                    if result and result["rect"]:
                        yield self.job(origin+"-crop/"+i,"crop",i,[probe],m,source=origin,rect=result["rect"])

    def candidates(self,i,c,arm):
        name = c["nodes"]
        index = (i,name,arm)
        if index not in self.pool_cache:
            primary = name.split("+")[0]
            source = primary+"/"+i
            tasks = [source]
            first = self.result(source)
            extra = det = None
            if first is not None and arm=="recover":
                probe = "probe-"+source
                tasks.append(probe)
                proposal = self.result(probe)
                if proposal and proposal["rect"]:
                    tasks.append(primary+"-crop/"+i)
                    extra = self.result(tasks[-1])
            if name.endswith("+D"):
                tasks.append("D/"+i)
                det = self.result(tasks[-1])
            missing = [t for t in tasks if self.result(t) is None]
            g = None if missing else p.pool(first,extra,det,primary)
            self.pool_cache[index] = (g,tasks)
        return self.pool_cache[index]

    def links(self,i,c,arm,confirm=False):
        pool,parents = self.candidates(i,c,arm)
        m,method = c["relation_model"],c["method"]
        if not pool or method=="joint" or len(pool["nodes"])<2:
            return
        if confirm and method!="verify":
            return
        desc = None
        if method=="text":
            text = self.result("desc-"+m+"/"+i)
            if text is None:
                return
            desc = text["text"]
        ns = pool["nodes"]
        if method=="verify":
            if not confirm:
                method = "F"
            else:
                first = next(self.links(i,c,arm))
                result = self.result(first["tid"])
                if not result:
                    return
                seen = {frozenset((e["subject_id"],e["object_id"])) for e in result["edges"]}
                pairs = [pair for pair in combinations(ns,2) if frozenset(x["id"] for x in pair) in seen]
                method = "P"
        elif method=="P":
            pairs = combinations(ns,2)
        for group in pairs if method=="P" else [ns]:
            group = list(group)
            evidence = sorted({n["origin"]+"/"+i for n in group})
            if method=="text":
                evidence.append("desc-"+m+"/"+i)
            signature = digest([m,i,method,group,evidence,desc])
            tid = "/".join(("link",m,method,i,signature[:24]))
            yield self.job(tid,method,i,evidence,m,pool=group,desc=desc,signature=signature)

    def link_batch(self,m,confirm=False):
        for i in self.inputs:
            for c in self.routes:
                if c["relation_model"]==m:
                    for arm in CROPS:
                        yield from self.links(i,c,arm,confirm)

    def final(self):
        for i in self.inputs:
            for c in self.routes:
                for arm in CROPS:
                    a = key(c)+"/"+arm
                    g,parents = self.candidates(i,c,arm)
                    deps = list(parents)
                    if c["method"]=="text":
                        deps.append("desc-"+c["relation_model"]+"/"+i)
                    steps = [t["tid"] for t in self.links(i,c,arm)]
                    checks = [t["tid"] for t in self.links(i,c,arm,True)]
                    deps.extend(steps+checks)
                    failures = [t for t in deps if self.result(t) is None]
                    if failures:
                        yield self.job(a+"/"+i,"graph",i,deps,arm=a,skip=dict(failed=failures))
                        continue
                    edges = g["edges"] if c["method"]=="joint" else [
                            dict(e,via=tid) for tid in steps for e in self.result(tid)["edges"]]
                    if c["method"]=="verify":
                        kept = {p.old.edge_key(e) for tid in checks for e in self.result(tid)["edges"]}
                        edges = [e for e in edges if p.old.edge_key(e) in kept]
                    selected = {}
                    for e in edges:
                        selected.setdefault(p.old.edge_key(e),e)
                    value = dict(**{k:g[k] for k in ("nodes","trace")},edges=list(selected.values()),
                                 id=i,arm=a,method=c["condition_id"],inputs=deps,
                                 origin_counts=Counter(x["origin"] for x in g["nodes"]))
                    yield self.job(a+"/"+i,"graph",i,deps,arm=a,value=value)

    def execute(self,stage,server=None):
        if stage.startswith("sources"):
            self.batch(self.initial(stage[-1]),server)
            self.batch(self.probes(stage[-1],False),server)
            self.batch(self.probes(stage[-1],True),server)
        elif stage.startswith("links"):
            self.batch(self.link_batch(stage[-1]),server)
            self.batch(self.link_batch(stage[-1],True),server)
        else:
            require(stage=="assemble","unknown stage")
            self.batch(self.final(),server)

    def export(self):
        outputs = []
        for i in self.inputs:
            for name in self.cfg["arms"]:
                tid = name+"/"+i
                t = self.j.tasks[tid]
                require(t["state"] not in ("running","planned"),"unfinished final graph")
                g = self.result(tid) or {}
                outputs.append(dict(id=i,run_id=RUN.name,task_id=tid,condition=name,image=self.inputs[i][2],
                    outcome=t.get("outcome",t["state"]),nodes=g.get("nodes",[]),edges=g.get("edges",[])))
        return outputs


def stage(cfg,phase):
    base = baseline(cfg)
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(RUN/"writer.lock"):
        manifest = prepare(cfg,True)
        if phase!="assemble":
            require(digest(r.check_model_files())==manifest["config"]["assets"],"model assets changed")
        journal = Journal(RUN,manifest["config_sha256"])
        flow = Flow(cfg,base,journal)
        journal.append("checks",event="start",stage=phase)
        try:
            with r.monitor(journal,phase),(v.Server(phase[-1],RUN).running() if phase!="assemble" else nullcontext()) as server:
                flow.execute(phase,server)
            if phase=="assemble":
                save_or_check(RUN/"predictions.jsonl",b"".join(packed(x)+b"\n" for x in flow.export()),True)
        except BaseException as exc:
            journal.append("checks",event="error",stage=phase,message=str(exc))
            raise
        else:
            journal.append("checks",event="end",stage=phase)
        finally:
            print(phase,journal.snapshot(),flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase",choices=("freeze","check",*STAGES))
    a = cli.parse_args()
    cfg = info(a.phase=="freeze")
    if a.phase in STAGES:
        stage(cfg,a.phase)
