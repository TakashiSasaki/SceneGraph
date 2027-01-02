"""Index staged R1 evidence without installing models or counting a partial run as complete."""
import csv
import gzip
import io
import json
from collections import Counter
from datetime import datetime

from capture import HERE, RECORDS, ROOT, read, require, sha
from prepare import PREV
from stage_archive import NAME
import archives
from gpu_choice import gpu_family

def selected(q,ds,n):
    command=q[n]["command"]
    script,mode,*args=command.split()
    require(mode=="run" and script=="016/frame_stage/run_stage.py" and args[0]==ds and
            q[n+1]["command"]==" ".join([script,"verify",*args]),"wrong stage number")
    for i in (n,n+1):
        require(archives.file_sha(ROOT/q[i]["script"])==q[i]["script_sha256"],"stage script changed")
    path=ROOT/"experiments/016/frame_stage/plan/runs.tsv"
    with path.open(encoding="utf-8-sig",newline="") as f:
        plan,=[x for x in csv.DictReader(f,delimiter="\t") if
               [x[k] for k in ("dataset","clip_id","part","model")]==args]
    return dict(args=args,name=plan["run"],frames=int(plan["frames"]),order=plan["ordered_ids"],
                number=n,verify=n+1)

def history(spec,n):
    prev=[]
    for rid,h in spec["resume"].items():
        archives.tag(rid)
        p=RECORDS/rid/"result.json"
        require(archives.file_sha(p)==h,"wrong predecessor")
        res=read(p)
        require(res["success"] and res["outputs"]["media_sha256"]==spec["media_sha256"],
                "unverified predecessor")
        for a in res["outputs"]["staged"]:
            if a["number"]==n:
                require(not a["all_complete"],"already finished")
                prev.append((p.parent,a))
    require(len(prev)==int(n in spec["continuations"]),"ambiguous predecessor")
    return prev

def validate_job(path,spec,result,j,n):
    out=result["outputs"]
    r,=[v for v in out["staged"] if v["number"]==n]
    p=path/f"stage-{n:04d}.json"
    require(archives.file_sha(p)==r["receipt_sha256"],"changed stage receipt")
    row=read(p)
    require(all(row[k]==v for k,v in j.items()) and row["run_exit"]==row["verify_exit"]==0 and
            datetime.fromisoformat(row["started"])<=datetime.fromisoformat(row["ended"])<=
            datetime.fromisoformat(row["sealed_utc"]),"job or clock mismatch")
    gpu=int(row["gpu"])
    require(result["device"][gpu]==row["device"] and gpu_family(row["device"]) is not None
            and row["loaded"]==row["total"]>0 and n in out["lanes"][gpu],"wrong accelerator")
    require(all(row.get(k)==r.get(k) for k in
                ("number","verify","gpu","frames","archive","previous_frames","run_s","verify_s")) and
            NAME.fullmatch(row["archive"]["name"]) and row["archive"]["name"]==j["name"]+".zip" and
            row["run_s"]>0 and row["verify_s"]>0,"stage summary mismatch")
    a=row["audit"]
    f=j["frames"]
    require(a["run"]==j["name"] and a["order"]==j["order"] and
            all(a[k]==r[k] for k in ("frames_replayed","records","all_complete","tasks_replayed"))
            and a["all_complete"]==(a["records"]==2*f) and 0<a["records"]<=2*f
            and a["records"]+a["unverified_records"]==2*f and
            a["records"]==sum(a["outcomes"].values()) and
            a["records"]//2==row["status"]["finished_frames"] and
            a["frames_replayed"]==(a["records"]+1)//2 and
            (a["tasks_total"]==a["tasks_replayed"] or not a["all_complete"]),"replay mismatch")
    previous=history(spec,n)
    if previous:
        _,before=previous[0]
        require(row["continued_from"]==before["archive"]["sha256"] and
                row["previous_frames"]==before["records"]//2 and a["records"]>=before["records"],
                "invalid continuation")
        if row["previous_frames"]==row["status"]["finished_frames"]:
            require(row.get("time_reserve") and row["previous_frames"]>0 and
                    row.get("continued_calls",0)>0 and not a["all_complete"],"no additional progress")
        else:require("continued_calls" not in row,"unexpected continuation marker")
    else:require(not {"continued_from","previous_frames","continued_calls"}.intersection(row),
                 "unregistered continuation")
    return row,p,previous

def limit_reason(c,context):
    outcome=c["outcome"]
    generated=int(c["generated_tokens"] or 0)
    size=context["slots"].get(c["server"])
    if outcome=="http_error":
        e=context["http_errors"][c["attempt"]]
        require(e["response"]==c["response_sha256"],"HTTP failure identity")
        if e.get("status")==400 and size and e.get("n_ctx")==size and e.get("n_prompt_tokens",0)>size:
            return "prompt_overflow"
        return "http_other"
    if outcome!="truncated":return outcome
    if generated==4096:return "max_tokens"
    if (size and c["finish"]=="length" and c["prompt_tokens"] and generated<4096
            and int(c["prompt_tokens"])+generated==size):
        return "context_limit"
    return "other_truncation"

def attempt_history(calls):
    """Validate the full per-task history before slicing at an interval boundary."""
    latest={}
    for row in calls:
        previous=latest.get(row["task"])
        number=int(row["number"])
        require(number==(int(previous["number"])+1 if previous else 1),"broken attempt numbering")
        if previous:
            require(previous["request_sha256"]==row["request_sha256"] and
                    previous["attempt"]!=row["attempt"],"changed retry request")
        latest[row["task"]]=row


def failure_counts(calls):
    failed=[v for v in calls if v["outcome"]=="failed"]
    return dict(new_failed=len(failed),new_failed_s=round(sum(float(v["duration_s"] or 0) for v in failed),4),
                new_retries=sum(int(v["number"])>1 for v in calls))


def recorded(path,n,row,previous):
    p=path/f"archive-{n:04d}.json"
    if not p.exists():return None
    summary=read(p)
    c=gzip.decompress((path/f"calls-{n:04d}.tsv.gz").read_bytes())
    g=gzip.decompress((path/f"graphs-{n:04d}.jsonl.gz").read_bytes())
    require(summary["number"]==n and summary["archive"]==row["archive"] and
            sha(c)==summary["calls_sha256"] and sha(g)==summary["predictions"],"unverified tables")
    calls=list(csv.DictReader(io.StringIO(c.decode()),delimiter="\t"))
    attempt_history(calls)
    context=read(path/f"context-{n:04d}.json")
    require(len(context["slots"])==summary["servers"] and set(context["slots"].values())=={8192}
            and set(context["http_errors"])=={r["attempt"] for r in calls if r["outcome"]=="http_error"},
            "changed context or HTTP audit")
    for v in calls:v["limit_reason"]=limit_reason(v,context)
    graphs=[json.loads(x) for x in g.splitlines()]
    require(len({x["attempt"] for x in calls})==len(calls)==summary["calls"] and
            len({x["task_id"] for x in graphs})==len(graphs)==row["audit"]["records"] and
            all(x["run_id"]==row["name"] and x["task_id"]==x["condition"]+"/"+x["id"] and
                x["condition"] in row["status"]["conditions"] for x in graphs)
            and Counter(x["outcome"] for x in graphs)==row["audit"]["outcomes"] and
            sum(x["generated_tokens"]=="4096" for x in calls)==summary["at_limit"] and
            sum(int(x["repeat_period_at_limit"])>0 for x in calls)==summary["periodic"],"staged table totals")
    prior=0
    if previous:
        folder,_=previous[0]
        earlier=gzip.decompress((folder/f"calls-{n:04d}.tsv.gz").read_bytes())
        require(c.startswith(earlier),"prior model calls modified")
        prior=len(earlier.splitlines())-1
        saved={x["task_id"]:x for x in graphs}
        for line in gzip.decompress((folder/f"graphs-{n:04d}.jsonl.gz").read_bytes()).splitlines():
            old=json.loads(line)
            require(saved[old["task_id"]]==old,"prior record modified")
    if "continued_calls" in row:
        current=[x for x in calls[prior:] if x["server"]==row["server_folder"]]
        require(previous and row.get("time_reserve") and
                len(current)==summary["http_in_last_server"]==row["continued_calls"]>0,
                "no verified within-frame progress")
    return calls[prior:]

def measure(accepted,q,*,parents=None):
    """Collect measurements. A supplied predecessor is only valid for an open continuation."""
    rows=[]
    attempts=[]
    extending=parents is not None
    parents=dict(parents or {})
    totals={}
    issued=set()
    items=[x for x in accepted if x[1]["stage"].startswith("stage-")]
    assets=PREV/"records/sg017-assets-20261230-a1/result.json"
    for path,spec,res in sorted(items,key=lambda x:x[2]["started_utc"]):
        out=res["outputs"]
        pins=path/"pins.json"
        expected=read(assets)["outputs"]
        pinset=read(pins)
        require(archives.file_sha(pins)==out["pins_sha256"] and
                pinset.pop("linux/llama-server")==spec["server_sha256"]==expected["binary_sha256"] and
                spec["assets_sha256"]==expected["manifest_sha256"] and len(pinset)==expected["count"],
                "wrong stage model or runtime")
        rows_by_num={x["number"]:x for x in out["staged"]}
        require(rows_by_num and len(rows_by_num)==len(out["staged"]) and
                sorted(n for lane in out["lanes"] for n in lane)==sorted(spec["jobs"]) and
                len(out["exit"])==len(out["lanes"]) and all(v==0 for v in out["exit"].values()),
                "unassigned work or failed lane")
        seen=set()
        for lane in out["lanes"]:
            ran=[n for n in lane if n in rows_by_num]
            require(ran and ran==lane[:len(ran)] and seen.isdisjoint(ran)
                    and all(rows_by_num[x]["all_complete"] for x in ran[:-1]),"lane discontinuity")
            seen.update(ran)
        require(seen==rows_by_num.keys() and
                sum(r["records"]//2-r.get("previous_frames",0) for r in out["staged"])==out["counts"]["new_frames"]
                and sum(r["all_complete"] for r in out["staged"])==out["counts"]["full_jobs"],"stage totals")
        for n in sorted(seen):
            j=selected(q,spec["dataset"],n)
            row,p,prev=validate_job(path,spec,res,j,n)
            require((n not in parents and not prev) or (prev and parents.get(n)==prev[0][0]),
                    "duplicate or missing predecessor")
            parents[n]=path
            totals[n]=totals.get(n,0)+row["run_s"]
            calls=recorded(path,n,row,prev)
            if calls is None:continue
            ids={v["attempt"] for v in calls}
            require(ids.isdisjoint(issued),"re-counted attempts")
            issued.update(ids)
            audit=row["audit"]
            tok=sum(int(v["generated_tokens"] or 0) for v in calls)
            decode=sum(float(v["predicted_ms"] or 0) for v in calls)/1000
            reasons=Counter(v["limit_reason"] for v in calls)
            attempts.append(dict(run=path.name,number=n,model=j["args"][-1],device=row["device"],
                   loaded_layers=row["loaded"],started=row["started"],ended=row["ended"],
                   load_s=row["startup"]["seconds"],run_s=row["run_s"],verify_s=row["verify_s"],
                   new_frame_pairs=audit["records"]//2-row.get("previous_frames",0),planned_frames=j["frames"],
                   records_to_date=audit["records"],ok_to_date=audit["outcomes"].get("ok",0),
                   full=audit["all_complete"],new_calls=len(calls),new_at_limit=sum(v["generated_tokens"]=="4096"
                   for v in calls),new_repeated=sum(int(v["repeat_period_at_limit"])>0 for v in calls),
                   new_context_limit=reasons["context_limit"],new_prompt_overflow=reasons["prompt_overflow"],
                   new_other_truncation=reasons["other_truncation"],new_http_other=reasons["http_other"],
                   new_invalid=reasons["invalid"],new_ok=reasons["ok"],**failure_counts(calls),
                   new_tokens=tok,new_generation_s=round(decode,4),new_request_s=round(sum(
                       float(v["duration_s"] or 0) for v in calls),4)))
            if not audit["all_complete"]:continue
            require(not extending,"a completed stage requires the full index")
            rows.extend([(n,path.name,totals[n],p),(n+1,path.name,row["verify_s"],p)])
    return rows,attempts


def collect(accepted,q,write=False):
    rows,attempts=measure(accepted,q)
    dest=HERE/"stage-times.tsv"
    if attempts:
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=attempts[0].keys(),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(attempts)
        if write:dest.write_bytes(buf.getvalue().encode())
        require(dest.read_bytes()==buf.getvalue().encode(),"stale stage-times.tsv")
    else:require(not dest.exists(),"no corresponding stage runs")
    return rows
