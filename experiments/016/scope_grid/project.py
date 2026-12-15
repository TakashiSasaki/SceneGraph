"""Rerun only the threshold-dependent reduction. A stricter threshold visits a subset of the .20 tree."""
from pathlib import Path
import sys
from unittest.mock import patch
from design import EXP, HERE, Trial, s, require
sys.path.insert(0,str(EXP/"local_compare"))
from records import Archive


def parent(t):
    require(t.threshold==30,"only use the stricter threshold")
    return Trial(t.model,t.tiles,t.max_depth,20)


class Subset(s.Frame):
    """Call the original recursion with sealed detections, never instantiate a model."""
    def __init__(self,arc,cfg,row):
        super().__init__(None,cfg,row,arc.raw(row["id"]))
        self.arc = arc
        self.used = {}
        self.words = self.task("r5-words")
        self.output = None
        self.plans = {}

    def result(self,tid):
        require(tid==self.words and self.arc.tasks[tid]["outcome"]=="ok","missing term list")
        return self.fetch(tid)

    def fetch(self,tid):
        req,out,ref,_ = self.arc.evidence(tid)
        row = self.arc.tasks[tid]
        self.used[tid] = dict(request=row["request_sha256"],result=s.digest(out),
                              selected=row["selected_attempt_id"],path=ref)
        return out

    def plan(self,key,stage,parents=(),meta=None):
        tid = self.task(key)
        row = self.arc.tasks[tid]
        require(row["unit_id"]==self.ident and stage==row["stage"]=="grounding" and
                row["meta"]==dict(meta,dependencies=list(parents)) and row["outcome"]=="ok" and
                row["parent_task_ids"]==list(parents),"detector dependencies "+tid)
        self.plans[tid] = meta
        return tid

    def query(self,j,model,tid,data,query,*,crop=False):
        require(j is None and model is None and tid in self.plans,"no live detector")
        req = self.arc.evidence(tid)[0]
        require(req["image_sha256"]==s.digest(data) and req["query"]==query==self.plans[tid]["query"]
                and crop==(self.plans[tid]["rect"]!=self.full),"different detector request")
        return self.fetch(tid)

    def reduce(self,key,stage,parents,output):
        require(key=="r5-pool" and stage=="pool" and self.output is None and
                list(parents)==list(self.used),"incomplete source tree")
        self.output = output

    def compute(self):
        with patch.object(s,"_query",self.query):
            self.detect()
        require(self.output is not None and set(self.plans)==set(self.used)-{self.words},"wrong task subset")
        return self.output,self.used


def verify_source(trial):
    p = parent(trial)
    arc = Archive(p.folder)
    report = s.read(HERE/"reports"/p.name/"receipt.json")
    require(report["run"]==arc.name and report["pin"]==arc.pin and report["config"]==arc.fp and
            report["verified"] and arc.cfg["box"]==.2,"unverified parent")
    return arc


def derive(frame,arc):
    cfg = frame.cfg
    require(cfg["box"]==.3 and cfg["parent_config"]==arc.fp and
            all(arc.cfg[k]==cfg[k] for k in ("sources","weights","code","packages","model","max_depth","tiles")),
            "incompatible source")
    data,used = Subset(arc,cfg,frame.src).compute()
    receipt = dict(operator="threshold_projection",run=arc.name,config=arc.fp,
                   source=frame.src["sha256"],threshold=.3,requests=used)
    tid = frame.reduce("proposed","checkpoint",[],receipt)
    frame.reduce("r5-pool","pool",[tid],data)
    return len(used)-1


def project(trial,cfg):
    arc = verify_source(trial)
    with s.lock(trial.folder/"writer.lock"):
        j = s.Journal(trial.folder,s.digest(cfg))
        j.append("checks",stage="project",event="start",parent=arc.name)
        try:
            n = 0
            for row in cfg["sources"]:
                frame = s.Frame(j,cfg,row,arc.raw(row["id"]))
                n += derive(frame,arc)
            arc.check_pin()
            require(not s.pending(j,cfg,"D"),"incomplete projection")
        except BaseException as exc:
            j.append("checks",stage="project",event="error",message=str(exc))
            raise
        else:
            j.append("checks",stage="project",event="end",queries_reused=n)
            print(trial.name,"projected",n,"requests",s.export(j,cfg))
