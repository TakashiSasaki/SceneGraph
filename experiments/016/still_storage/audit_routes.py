"""Recreate every selected request and answer from disk using an immutable ledger."""
import argparse
import json
from collections import Counter,defaultdict
from pathlib import Path
import sys

from routed import (Flow,RUN,PLAN,STAGES,info,prepare,baseline,require,read,sha,digest,packed,
                    EXP,HERE,save_or_check,stream_rows)
from replay_base import Archive,validate_call,compress
from compare import evaluate,load_base
from routes import CONDITIONS


class Ledger:
    def __init__(self,arc):
        self.arc = arc
        self.tasks = arc.tasks
        self.checked = set()
        self.physical = defaultdict(dict)
        self.ends = {}
        for event in arc.rows("attempts"):
            aid = event["attempt_id"]
            if event["event"]=="end":
                require(aid not in self.ends,"duplicate end")
                self.ends[aid] = event
        for event in arc.rows("attempts"):
            if event["event"]=="start":
                aid = event["attempt_id"]
                end = self.ends[aid]
                require(end["task_id"]==event["task_id"] and end["request_sha256"]==event["request_sha256"],
                        "broken attempt")
                self.physical[event["task_id"]][aid] = end["duration_s"] or 0

    def plan(self,tid,condition,stage,unit,parents,inputs,meta):
        t = self.tasks[tid]
        wanted = dict(condition_id=condition,stage=stage,unit_id=unit,parent_task_ids=parents,
                      input_artifact_ids=inputs,meta=meta)
        require(all(t.get(k)==v for k,v in wanted.items()) and set(parents)<=self.checked,
                "changed plan or earlier dependency "+tid)

    def skip(self,tid,reason):
        t = self.tasks[tid]
        require(t["state"]=="upstream_failed" and t["reason"]==reason and not self.physical[tid],
                "unexplained missing output "+tid)
        self.checked.add(tid)

    def result(self,tid):
        require(tid in self.checked,"unverified input "+tid)
        if self.tasks[tid].get("outcome")=="ok":
            return self.arc.evidence(tid)[1]

    def verify(self,job,spec,image,decoder):
        tid = job["tid"]
        row = self.tasks[tid]
        req,out,ref,_ = self.arc.evidence(tid)
        require(req==spec and all(self.tasks[t].get("outcome")=="ok" for t in job["parents"]),
                "different source or prompt "+tid)
        aid = row["selected_attempt_id"]
        end = self.ends[aid]
        origin = row.get("reused_from",tid)
        require(aid in self.physical[origin] and end["task_id"]==origin and
                (origin==tid or (origin in self.checked and self.tasks[origin]["meta"]["model"]==job["model"]
                and not self.physical[tid])),"bad reuse "+tid)
        if job["stage"] in ("import","graph"):
            require(out==job["value"] and row["outcome"]==out.get("_outcome","ok"),"reduction drift "+tid)
        else:
            if job["stage"]=="P" or "rect" in job:
                require((self.arc.folder/ref).with_name("crop.jpg").read_bytes()==image,"wrong crop "+tid)
            validate_call(self.arc,row,image,req,out,ref,job["model"])
            if decoder and row["outcome"]=="ok":
                parsed = decoder(out["data"])
                require(all(parsed[k]==out[k] for k in parsed),"decoder drift "+tid)
            if decoder and row["outcome"]=="invalid" and "data" in out:
                try:
                    decoder(out["data"])
                except (ValueError,TypeError,KeyError,AttributeError,IndexError):
                    pass
                else:
                    require("error" in out,"unexplained invalid payload")
        self.checked.add(tid)

    def ancestry(self,tid):
        found = set()
        todo = [tid]
        while todo:
            k = todo.pop()
            if k in found:
                continue
            t = self.tasks[k]
            found.add(k)
            todo.extend(t["parent_task_ids"])
            if "reused_from" in t:
                todo.append(t["reused_from"])
        return found


def replay(cfg,base,arc,basecost):
    ledger = Ledger(arc)
    flow = Flow(cfg,base,ledger,ledger.verify)
    for stage in STAGES:
        flow.execute(stage)
    require(ledger.checked==set(arc.tasks),"unexpected tasks")
    outputs = flow.export()
    require(list(arc.pred.values())==outputs and len(outputs)==len(cfg["arms"])*len(cfg["panel"]),"graph export")
    provenance,costs = [],{}
    for g in outputs:
        i,arm = g["id"],g["condition"]
        allowed = set(arm.split("/")[0].split("+"))
        records = sorted(ledger.ancestry(g["task_id"]))
        selected,calls,external = set(),{},[]
        for k in records:
            t = arc.tasks[k]
            require(t["unit_id"]==i,"cross-image use")
            if t["meta"]["model"]:
                selected.add(t["meta"]["model"])
            if t["stage"]=="import":
                origin = k.split("/")[0]
                tag = "R2-D" if origin=="D" else "R1-"+origin[-1]
                external.append(tag)
                selected.add(origin[-1])
                calls.update(basecost[i,tag])
            calls.update(ledger.physical[k])
        require(selected<=allowed and (g["outcome"]!="ok" or selected==allowed or len(g["nodes"])<2),
                "unexpected model attribution "+arm)
        costs[i,arm] = calls
        provenance.append(dict(task=g["task_id"],eligibility=sorted(allowed),used=sorted(selected),
             parents=records,base=external,seconds=sum(calls.values()),attempts=len(calls),
             rescued=sum(1 for n in g["nodes"] if n["origin"].endswith("-crop"))))
    arc.check_pin()
    return outputs,provenance,costs


def report(save):
    cfg = info()
    meta = prepare(cfg,False)
    base = baseline(cfg)
    _,basecost = load_base("all")
    arc = Archive(RUN)
    require(arc.fp==meta["config_sha256"],"different transfer config")
    checks = list(stream_rows(RUN/"checks.jsonl"))
    require(all([r["event"] for r in checks if r["stage"]==p][-1:]==["end"] for p in STAGES),"missing stage")
    outputs,source,costs = replay(cfg,base,arc,basecost)
    report = HERE/"reports/transfer"
    save_or_check(report/"lineage.jsonl.gz",compress(source),save)
    save_or_check(report/"graphs.jsonl.gz",compress(outputs),save)
    events = [dict(id=t["task_id"],stage=t["stage"],origin=t.get("reused_from"),
              attempt=t.get("selected_attempt_id"),parents=t["parent_task_ids"],meta=t["meta"],
              outcome=t.get("outcome",t["state"]),state=t["state"],
              path=arc.art[t["response_artifact_id"]]["path"] if t.get("response_artifact_id") else None,
              reason=t.get("reason"),input=t.get("request_sha256")) for t in arc.tasks.values()]
    save_or_check(report/"tasks.jsonl.gz",compress(events),save)
    save_or_check(report/"attempts.jsonl.gz",compress(list(arc.rows("attempts"))),save)
    compared = [(f+"/plain",f+"/recover") for f in CONDITIONS]
    for post in ("/plain","/recover"):
        compared.extend([(a+post,b+post) for a,b in (("Q","Q+D"),("G","G+D"),("Q+G","Q+G+D"))])
    evaluate(outputs,costs,cfg["arms"],compared,report,"収納静止画　開発40枚で選んだ構成の比較",
             "plainとrecoverの間は、同じ物体候補生成方式で見落としを指摘した領域だけを追加する。"
             "他の系統間で選択した候補生成方式・判定法が異なる場合は構成全体の差となる。"
             "DINOの追加だけを揃えた対照は14条件のR6を参照。",save)
    print("verified",Counter(x["outcome"] for x in outputs),"tasks",len(events))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    report(cli.parse_args().save)
