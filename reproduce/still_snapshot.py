"""Compare the initial public-v1 release to the frozen base stage by task, not row order."""
import argparse
from datetime import datetime
import re
from statistics import mean
import json
import gzip
from zipfile import ZipFile

import still38 as s
from still_view import table
from restore import catalog, sha
from tum_lookup import check,unique,tsv,write_or_verify

NAME="public-v1"
OLD=s.EX/"runs"/NAME
NEW=s.SNAPSHOTS/NAME
TABLE=s.HERE/"inventory/recognition/public-base"
TARGET=s.DATA/"direct"
PINNED="016-observations"


def snapshot(folder,archive=False):
    # These files were fixed before Q/G completion. Other ledgers grew by appending events.
    shared=("manifest.json","conditions.jsonl","sources.jsonl","recipe/recognition.py")
    append=("checks.jsonl","artifacts.jsonl","tasks.jsonl","attempts.jsonl","model.jsonl","gpu.jsonl")
    def content(name):
        return (folder/name).read_bytes()
    def check_old(old):
        for name in shared:
            check(content(name)==old(name),"old files changed "+name)
        for name in append:
            check(content(name).startswith(old(name)),"rewritten event history "+name)
        return unique((json.loads(line) for line in old("predictions.jsonl").splitlines()),"task_id")
    if folder==OLD or archive:
        source=s.ROOT/".local/evidence/016-observations.zip"
        check(sha(source)==catalog()["files"][PINNED]["sha256"],"unverified initial archive")
        with ZipFile(source) as z:
            index={p:h for p,h,_ in json.loads(z.read("index.json"))}
            return check_old(lambda name:z.read("sha256/"+index[(OLD/name).relative_to(s.ROOT).as_posix()]))
    check(folder==NEW,"unexpected public run")
    return check_old(lambda name:(OLD/name).read_bytes())


def service(folder,new,replies):
    events=list(s.rows(folder/"checks.jsonl"))[-4:]
    check([(e["stage"],e["event"])for e in events]==[(m,e)for m in "QG"for e in ("start","end")],
          "Q and G stages are not both closed")
    samples=list(s.rows(folder/"gpu.jsonl"))
    additions=[r for r in new if r["phase"]=="additional"]
    for start,end in zip(events[::2],events[1::2],strict=True):
        lo,hi=(datetime.fromisoformat(v["utc"])for v in (start,end))
        stage=start["stage"]
        gpu=[v for v in samples if v["stage"]==stage and lo<=datetime.fromisoformat(v["utc"])<=hi]
        check(gpu and all(v["fields"]==["MiB","percent","C"] for v in gpu),"bad GPU log")
        values=[list(map(int,v["values"].split(",")))for v in gpu]
        part=[replies[r["task"],]for r in additions if r["condition"].endswith("-"+stage)]
        check(len(part)==66 and all(r["kind"]=="reply" for r in part),"new reply count")
        server,={v["server"]for v in part}
        check(re.fullmatch(stage+"-[a-f0-9]{12}",server),"server ID")
        ready=s.read(folder/"servers"/server/"ready.json")
        check(lo<=datetime.fromisoformat(ready["utc"])<=hi and
              all(abs(float(r["ready_s"])-ready["seconds"])<1e-5 for r in part),"startup timing")
        ready_s=ready["seconds"]
        wall=(hi-lo).total_seconds()
        occupied=sum(float(r["seconds"]) for r in part)
        capped=sum(float(r["seconds"])for r in part if r["outcome"]=="truncated")
        check(0<=capped<=occupied<=wall and 0<ready_s<=wall,"timing bounds")
        yield dict(stage=stage,start=start["utc"],end=end["utc"],wall_s=f"{wall:.3f}",
                   replies=len(part),attempt_s=f"{occupied:.3f}",truncated_s=f"{capped:.3f}",
                   server=server,ready_s=f"{ready_s:.3f}",ready_pct=f"{100*ready_s/wall:.3f}",
                   samples=len(values),mean_gpu_pct=f"{mean(v[1]for v in values):.2f}",
                   peak_mib=max(v[0] for v in values),peak_c=max(v[2]for v in values))


def audit(folder,archive=False):
    prior=snapshot(folder,archive=archive)
    new=unique(s.rows(folder/"predictions.jsonl"),"task_id")
    check(len(prior)==252 and len(new)==384 and all(new[k]==v for k,v in prior.items()),
          "mismatched prediction export")
    check(s.freeze_base(folder)==gzip.decompress((TARGET/"predictions.jsonl.gz").read_bytes()),
          "changed direct predictions")
    tasks={v["task_id"]:v for v in s.rows(folder/"tasks.jsonl")}
    attempts=unique((a for a in s.rows(folder/"attempts.jsonl")if a["event"]=="end"),"attempt_id")
    direct=unique(table(TABLE,"tasks.tsv"),"task")
    check(len(direct)==152 and len(tasks)==798,"wrong task scope")
    result=[]
    for key,p in sorted(new.items()):
        name=p["condition"]
        t=tasks[key[0]]
        selected=t.get("selected_attempt_id")
        state="existing" if key in prior else "additional"
        check(state=="existing" or name in s.DIRECT,"new item outside this phase")
        if selected:
            a=attempts[selected,]
            check(a["task_id"]==key[0] and a["outcome"]==t["outcome"],"selected response changed")
        if name in s.DIRECT:
            raw=direct[key]
            check(raw["attempt"]==selected and p["outcome"]==raw["outcome"],"wrong direct alignment")
        result.append(dict(condition=name,task=key[0],photo=p["clip_id"][6:],phase=state,outcome=p["outcome"],
             selected=selected or "-",nodes=len(p["nodes"]),edges=len(p["edges"]),characters=len(p["text"] or ""),
             record_sha256=s.sha(s.packed(p))))
    overview=[]
    for name in sorted({r["condition"]for r in result}):
        group=[r for r in result if r["condition"]==name]
        ok=[x for x in group if x["outcome"]=="ok"]
        overview.append(dict(condition=name,exported=len(group),existing=sum(r["phase"]=="existing"for r in group),
            additional=sum(r["phase"]=="additional"for r in group),ok=len(ok),
            objects=sum(bool(x["nodes"])for x in ok),relations=sum(bool(x["edges"])for x in ok),
            descriptions=sum(not x["nodes"] and bool(x["characters"])for x in ok),
            empty=sum(not any(x[k]for k in ("nodes","edges","characters")) for x in ok),
            truncated=sum(x["outcome"]=="truncated"for x in group),
            invalid=sum(x["outcome"]=="invalid"for x in group),
            upstream=sum(x["outcome"]=="upstream_failed"for x in group)))
    check(sum(v["additional"]for v in overview)==132,"addition count")
    return {"snapshot.tsv":tsv(overview),"versions.tsv":tsv(result),
            "resources.tsv":tsv(list(service(folder,result,direct)))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original",action="store_true",help="maintainer, source ZIP and sealed run before stage copy")
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    write_or_verify(TARGET,audit(OLD if a.original else NEW),a.save)
