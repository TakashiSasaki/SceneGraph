"""Read-only re-execution of staged reducers, requests, decoder and projected outputs."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
import run_stage as cli
from run_stage import s,stage_v2,require,digest,read
sys.path.insert(0,str(cli.EXP/"local_compare"))
from records import Archive


def registrations(folder,cfg):
    common=dict(schema_version=1,run_id=folder.name)
    conditions=[dict(condition=c,mode=m,steps=s.steps([m])) for c,m in
                zip(cfg["conditions"],cfg["modes"],strict=True)]
    requests=[dict(task_id=c+"/"+r["id"],condition=c,unit_id=r["id"],state="planned")
              for r in cfg["sources"] for c in cfg["conditions"]]
    for key,data in (("sources",cfg["sources"]),("conditions",conditions),("requests",requests)):
        expected=b"".join(s.packed(dict(**common,**row))+b"\n" for row in data)
        require((folder/(key+".jsonl")).read_bytes()==expected,"different pre-registration "+key)


def crop_check(path,data):
    require(path.name=="crop.jpg" and not path.exists(),"unexpected image artifact")
    require(read(path.with_suffix(".json"))==dict(bytes=len(data),sha256=digest(data)),"crop mismatch")


class OriginalResponse:
    """Use the saved HTTP bytes with the same decoder. No sockets, server launch or writes."""
    def call(self,folder,spec,data,stage):
        saved=read(folder/"output.json")["result"]
        actual=(folder/"response.bin").read_bytes()
        require(digest(actual)==saved["response_sha256"],"raw response checksum")
        server=object.__new__(stage_v2.InventoryServer)
        server.m=spec["model"]
        server.folder=Path(saved["server"])
        server.url="replay"
        code=saved["http_status"]
        response=SimpleNamespace(status_code=code,ok=code<400,content=actual,json=lambda:json.loads(actual))
        server.client=SimpleNamespace(post=lambda *a,**kw:response)
        def verify(path,raw):
            require(path==folder/"response.bin" and raw==actual,"unexpected write attempted")
        with patch.object(s.v,"write",verify):
            result=server.call(folder,spec,data,stage)
        result["seconds"]=saved["seconds"]
        return result


class Review:
    """Refuse to create tasks; regenerate and compare their public protocol instead."""
    def __init__(self,archive):
        self.a=archive
        self.tasks={}

    def plan(self,tid,condition,stage,unit,parents=(),inputs=(),meta=None):
        require(tid not in self.tasks,"duplicate simulated request")
        t=self.a.tasks[tid]
        expected=dict(task_id=tid,condition_id=condition,stage=stage,unit_id=unit,
                      parent_task_ids=list(parents),input_artifact_ids=list(inputs),meta=meta or {},
                      cacheable=False,state="finished")
        require(all(t[k]==v for k,v in expected.items()),"different dependencies "+tid)
        self.tasks[tid]=t

    def result(self,tid):
        return self.a.evidence(tid)[1] if self.tasks[tid]["outcome"]=="ok" else None

    def execute(self,tid,request,function,cacheable=True):
        require(not cacheable,"unexpected reuse")
        prior,out,ref,_=self.a.evidence(tid)
        require(request==prior,"different request "+tid)
        folder=(self.a.folder/ref).parent
        if "operator" in request:
            require(request["output_sha256"]==digest(out) and out==function(folder),"reduction differs "+tid)
        elif "response_sha256" in out:
            require(request["settings"]["cache_prompt"] is False and request["model"]==self.a.cfg["model"],
                    "wrong prompt cache or model")
            require(out==function(folder),"decoder or projection differs "+tid)
        else:
            require(self.tasks[tid]["outcome"] in ("failed","interrupted"),"missing HTTP evidence "+tid)
        return self.result(tid)


def verify(folder,cfg,clip,rows,partial=False):
    registrations(folder,cfg)
    require((folder/"predictions.jsonl").exists(),"no exported records yet; use status")
    src=Archive(folder)
    require(src.cfg==cfg and list(src.sources.values())==[cli.source(r) for r in rows],"source mismatch")
    cli.uncached(src.tasks)
    ids=[r["id"] for r in cfg["sources"]]
    submitted=list(dict.fromkeys(t["unit_id"] for t in src.tasks.values()))
    require(submitted==ids[:len(submitted)],"out-of-order recognition")
    by_id={r["id"]:r for r in cfg["sources"]}
    intake=list(s.stream_rows(folder/"intake.jsonl"))
    require(all(h["run_id"]==folder.name and h["sha256"]==by_id[h["id"]]["sha256"] for h in intake),
            "changed frame receipt")
    entered=list(dict.fromkeys(h["id"] for h in intake))
    require(entered==ids[:len(entered)] and len(submitted)<=len(entered)<=len(submitted)+1,"intake order")
    expected={c+"/"+r["id"] for r in cfg["sources"] for c in cfg["conditions"]}
    finished={t["task_id"] for t in src.tasks.values() if t["stage"]=="record" and t["state"]=="finished"}
    require(finished==src.pred.keys() and finished<=expected and (partial or finished==expected),
            "missing or surplus records")
    timed=sorted(cfg["sources"],key=lambda r:(r["t_ms"],r["frame_id"]))
    require(list(src.pred)==[c+"/"+r["id"] for r in timed for c in cfg["conditions"] if c+"/"+r["id"] in finished],
            "not in playback order")
    selected=[r for r in rows if any(c+"/"+cli.source(r)["id"] in finished for c in cfg["conditions"])]
    row_counts=Counter()
    seen=set()
    with closing(cli.entries(clip,selected)) as packets,patch.object(s,"write",crop_check):
        for original,data,_ in packets:
            journal=Review(src)
            frame=s.Frame(journal,cfg,original,data,server=OriginalResponse())
            frame.propose()
            frame.modes=[m for m in cfg["modes"] if frame.task(s.condition(cfg["model"],m)) in finished]
            frame.verify()
            for mode in frame.modes:
                tid=frame.task(s.condition(cfg["model"],mode))
                row=src.row(tid)
                require(row["condition"]==s.condition(cfg["model"],mode) and row["text"]=="","foreign record")
                row_counts[row["outcome"]]+=1
            seen.update(journal.tasks)
            src.verified.clear()
    require(finished<=seen and (partial or seen==src.tasks.keys()),"missing replayed tasks")
    stats=read(folder/"record_status.json")
    require(stats==dict(planned_records=len(expected),exported_records=len(finished),
                        pending_records=len(expected)-len(finished),outcomes=dict(row_counts)),"count mismatch")
    src.check_pin()
    return dict(run=folder.name,frames_replayed=len(selected),records=len(finished),tasks_replayed=len(seen),
                tasks_total=len(src.tasks),outcomes=dict(row_counts),unverified_records=len(expected)-len(finished),
                all_complete=finished==expected,order=cfg["source_order_sha256"])
