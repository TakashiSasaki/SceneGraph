"""Capture/verify the final job 477 journal. Reuse the original frozen R2 files on restore."""
import argparse
from collections import Counter,defaultdict
import csv
from datetime import datetime
import gzip
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

from archives import file_sha,valid_name,fetch,RELEASES
from capture import ROOT,WORK,read,require,put,sha,packed
from direct import DEST,LIVE,CFG,pack,repeat
from stage_archive import private_check

TAG="evidence-018-pc-477"
NAME="ego-k2-v1-vlm.zip"
FULL=DEST/"closed"
HOLD=WORK/"pc-477"
JOB=ROOT/".local/scenegraph-jobs/sg018-pc-477"
LOG="000-885271d63b.log"
BASE="k2-detector-ego"
PREFIX=".local/k2-detectors-016/runs/ego-k2-v1/"
HEADER={"manifest.json","summary.json","recipe/recognition.py"}|{s+".jsonl" for s in
        "artifacts attempts checks conditions gpu model predictions sources tasks".split()}
DETECT={"D","R2-D","R2-low","R2-cap12","R2-geo"}
DIRECT={"R0-Q","R1-Q","R0-G","R1-G"}
REFINE={a+"-"+m for a in ("R3","R4","R6-noD","R6-withD") for m in "QG"}
SERVER={"start.json","ready.json","stop.json","props.json","server.log"}
STAGES=("Q","G","verifyQ","verifyG")

def group(task):return task.split("/")[0]
def utc(t):return datetime.fromisoformat(t)

def script_jobs():
    with (ROOT/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        return {int(r["number"]):r for r in csv.DictReader(f,delimiter="\t")}

def dispatch(q,raw):
    start,end,drained=map(json.loads,raw.splitlines())
    job=q[477]
    command=job["command"].split()
    key=sha(pack([command,job["script_sha256"]]))
    require(job["dispatch_sha256"]==key and command==["ego","ego-k2-v1","all",*STAGES] and
            file_sha(ROOT/job["script"])==job["script_sha256"],"changed PC command")
    require((start["event"],end["event"],drained["event"])==("start","done","drained") and
            start["key"]==end["key"]==key and start["job"]==end["job"]==command and
            start["pid"]==end["pid"]==drained["pid"] and start["log"]==end["log"]==LOG and
            end["exit"]==0 and drained["n"]==1 and drained["key"]==sha(pack([command])) and
            utc(start["utc"])<utc(end["utc"])<=utc(drained["utc"]),"unconfirmed job 477")
    return start,end

def validate_path(p,folder):
    require(p.is_file() and not p.is_symlink() and p==p.resolve() and p.is_relative_to(folder.resolve()),
            "unexpected file or link "+str(p))

def names(source):
    require(read(source/"summary.json")["first_open"] is None,"work still in progress")
    files=set(HEADER)
    for folder in (source/"servers").iterdir():
        require(re.fullmatch("[QG]-[a-f0-9]{12}",folder.name) and folder.is_dir(),"bad server")
        files.update("servers/"+folder.name+"/"+s for s in SERVER)
    with (source/"artifacts.jsonl").open("rb") as f:
        for item in map(json.loads,f):
            if group(item["task_id"]) in DETECT:continue
            name=item["path"]
            require(re.fullmatch(r"raw/[a-f0-9]{2}/[a-f0-9]{32}/(?:input\.json|response\.bin|output\.json)",name)
                    and name not in files,"unrecognized or duplicate artifact path")
            files.add(name)
    return files

def make(source,target):
    files=names(source)
    require(not target.exists() and target.parent==target.parent.resolve(),"wrong archive target")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(files):
            p=source/valid_name(name)
            validate_path(p,source)
            z.write(p,name)

def sequence(z,key):
    with z.open(key+".jsonl") as f:
        for line in f:
            require(line.endswith(b"\n"),"incomplete journal")
            yield json.loads(line)

def classify(k):
    cond=group(k)
    if cond in DETECT:return "D"
    return ("" if cond in DIRECT else "verify")+cond[-1]

def checked_servers(z):
    folders={n.split("/")[1] for n in z.namelist() if n.startswith("servers/")}
    stages=defaultdict(list)
    for c in sequence(z,"checks"):
        if c["stage"] in STAGES:stages[c["stage"]].append(c)
    require(tuple(stages)==STAGES,"unexpected VLM stage order")
    names={}
    for stage,events in stages.items():
        first,last=events
        require(first["event"]=="start" and last["event"]=="end","stage did not close normally")
        candidates=[]
        for server in folders:
            require(re.fullmatch("[QG]-[a-f0-9]{12}",server),"bad server name")
            prefix="servers/"+server+"/"
            start,ready,stop,props=[json.loads(z.read(prefix+s+".json")) for s in ("start","ready","stop","props")]
            if not utc(first["utc"])<=utc(start["utc"])<=utc(last["utc"]):continue
            require(server.startswith(stage[-1]+"-") and
                    utc(start["utc"])<=utc(ready["utc"])<=utc(stop["utc"])<=utc(last["utc"])
                    and start["cmd"][5:13]==["-ngl","99","--reasoning","off","-c","8192","-np","1"]
                    and props["total_slots"]==1 and props["default_generation_settings"]["n_ctx"]==8192,
                    "unexpected model server")
            candidates.append(dict(server=server,start=first["utc"],end=last["utc"],
                                   startup_s=ready["seconds"],stop_code=stop["exit"]))
        row,=candidates
        names[stage]=row
    require(folders=={r["server"] for r in names.values()} and len(folders)==4,"unexpected server history")
    return names

def check_response(z,k,end,task,src,servers):
    prefix=end["log_ref"]+"/"
    request=json.loads(z.read(prefix+"input.json"))
    out=json.loads(z.read(prefix+"output.json"))
    result=out["result"] or {}
    stage=classify(k)
    require(all(out[name]==end[name] for name in ("duration_s","outcome","request_sha256"))
            and sha(pack([task["config_sha256"],request]))==task["request_sha256"]==end["request_sha256"]
            and utc(servers[stage]["start"])<=utc(end["utc"])<=utc(servers[stage]["end"]),
            "wrong result identity")
    values=dict(task=k,attempt=end["attempt_id"],stage=stage,end_utc=end["utc"],outcome=end["outcome"],
                seconds=end["duration_s"],server=result.get("server","-"),prompt_tokens="",generated_tokens="",
                predicted_ms="",finish="",period_at_limit=0)
    if request.get("no_candidates"):
        require(request["parents"]==task["parent_task_ids"] and not result["nodes"] and not result["edges"]
                and group(k) in REFINE,"wrong empty pool")
        values["finish"]="no_candidates"
    else:
        require(request["image_sha256"]==src["sha256"] and request["settings"]==dict(temperature=0,
                seed=20261208,max_tokens=4096,cache_prompt=False,repeat_penalty=1.0),"changed settings")
        if "response_sha256" in result:
            data=z.read(prefix+"response.bin")
            require(result["server"]==servers[stage]["server"] and sha(data)==result["response_sha256"],
                    "wrong server response")
            if result.get("finish_reason"):
                response=json.loads(data)
                choice,=response["choices"]
                usage=response["usage"]
                tok=usage["completion_tokens"]
                require(result["finish_reason"]==choice["finish_reason"] and result["usage"]==usage
                        and tok==response["timings"]["predicted_n"],"mismatched timing")
                values.update(prompt_tokens=usage["prompt_tokens"],generated_tokens=tok,
                              predicted_ms=response["timings"]["predicted_ms"],finish=choice["finish_reason"],
                              period_at_limit=repeat(choice["message"]["content"]) if tok==4096 else 0)
    return values,result

def inspect(path,rid="ego-k2-v1",count=915):
    with zipfile.ZipFile(path) as z:
        files=set(z.namelist())
        require(len(files)==len(z.namelist()),"duplicate archive member")
        for f in files:valid_name(f)
        manifest=json.loads(z.read("manifest.json"))
        cfg=manifest["config"]
        fp=sha(pack(cfg))
        require(manifest["run_id"]==rid and manifest["config_sha256"]==fp and cfg["dataset"]=="ego"
                and len(cfg["sources"])==count and cfg["code"]["recognition.py"]==sha(z.read("recipe/recognition.py")),
                "changed registration")
        if rid=="ego-k2-v1":
            require(count==915 and fp==CFG and z.read("manifest.json")==gzip.decompress(
                    (DEST/"manifest.json.gz").read_bytes()),"not the original PC run")
        sources={r["id"]:r for r in cfg["sources"]}
        require(len(sources)==count and list(sequence(z,"sources"))==[
              dict(s,run_id=rid,schema_version=1) for s in cfg["sources"]],"source mismatch")
        conditions=[r["condition"] for r in sequence(z,"conditions")]
        require(conditions==cfg["conditions"] and set(conditions)==(DETECT-{"D"})|DIRECT|REFINE,
                "wrong conditions")
        servers=checked_servers(z)
        expected=HEADER|{"servers/"+info["server"]+"/"+f for info in servers.values() for f in SERVER}
        states={}
        for pos,t in enumerate(sequence(z,"tasks"),1):
            k=t["task_id"]
            prev=states.get(k,{}).get("state")
            require((prev,t["state"]) in {(None,"planned"),("planned","running"),("running","finished"),
                    ("planned","upstream_failed")} and pos==t["event_seq"] and t["run_id"]==rid and
                    t["config_sha256"]==fp and t["unit_id"]==k.split("/")[1] and
                    sources[t["unit_id"]]["sha256"] in t["input_artifact_ids"],"task transition "+k)
            states[k]=t
        all_ids={c+"/"+i for i in sources for c in conditions}|{f"D/{i}/{v}" for i in sources for v in range(5)}
        require(set(states)==all_ids,"incomplete task coverage")
        counters=Counter(t["state"] for t in states.values())
        outcomes=Counter(t.get("outcome","pending") for t in states.values())
        summary=json.loads(z.read("summary.json"))
        require(set(counters)<={"finished","upstream_failed"} and counters==summary["states"]
                and outcomes==summary["outcomes"] and summary["first_open"] is None and
                pos==summary["events"] and summary["logical_tasks"]==len(states),"incomplete summary")
        for t in states.values():
            any_failed=any(states[k].get("outcome")!="ok" for k in t["parent_task_ids"])
            require((t["state"]=="upstream_failed")==any_failed,"incorrect dependency handling")
        starts={}
        ends={}
        for a in sequence(z,"attempts"):
            k=a["task_id"]
            t=states[k]
            require(a["run_id"]==rid and a["attempt_no"]==1 and a["attempt_id"]==t["selected_attempt_id"]
                    and a["request_sha256"]==t["request_sha256"] and a["parent_attempt_ids"]==
                    [states[key]["selected_attempt_id"] for key in t["parent_task_ids"]],"attempt chain")
            if a["event"]=="start":
                require(k not in starts,"double start")
                starts[k]=a["utc"]
            else:
                require(a["event"]=="end" and k in starts and k not in ends and a["duration_s"]>=0
                        and all(a[v]==t[v] for v in ("outcome","output_artifact_ids","response_artifact_id"))
                        and re.fullmatch(r"[a-f0-9]{32}",a["attempt_id"])
                        and a["log_ref"]=="raw/"+a["attempt_id"][:2]+"/"+a["attempt_id"],"unpaired end")
                ends[k]=a
        require(set(ends)==set(starts)=={k for k,t in states.items() if t["state"]=="finished"} and
                len(ends)==summary["attempts"]==summary["attempt_ends"]==len({e["attempt_id"] for e in ends.values()}),
                "inconsistent trials")
        raw={}
        omitted={}
        for a in sequence(z,"artifacts"):
            k=a["task_id"]
            e=ends[k]
            aid=e["attempt_id"]
            part={"request":"input.json","response":"output.json","raw":"raw.npz" if group(k)=="D" else "response.bin"}
            f=e["log_ref"]+"/"+part[a["kind"]]
            key=sha(pack([aid,f]))
            require(a["path"]==f and a["artifact_id"]==key and a["attempt_id"]==aid and key not in raw
                    and key in e["output_artifact_ids"],"wrong artifact")
            raw[key]=a
            if group(k) in DETECT:
                omitted[f]=(a["sha256"],a["size"])
                continue
            data=z.read(f)
            require(len(data)==a["size"] and sha(data)==a["sha256"],"bad raw file")
            private_check(data,f)
            expected.add(f)
        require(set(raw)=={i for e in ends.values() for i in e["output_artifact_ids"]} and files==expected,
                "unexpected archive member or missing data")
        for name in files:
            if name.startswith("raw/"):continue
            with z.open(name) as f:
                for line in f:private_check(line,name)
        calls=[]
        seen=set()
        for row in sequence(z,"predictions"):
            k=row["task_id"]
            t=states[k]
            s=sources[t["unit_id"]]
            require(k not in seen and row["run_id"]==rid and row["condition"]==group(k)
                    and all(row[key]==s[key] for key in ("id","frame_id","sha256","t_ms","clip_id")),
                    "unidentified graph")
            seen.add(k)
            if k not in ends:
                require(row["outcome"]=="upstream_failed" and not row["nodes"] and not row["edges"]
                        and not row["text"] and row["source_ref"] is None,"fabricated output")
                continue
            end=ends[k]
            require(row["outcome"]==end["outcome"] and row["source_ref"]==raw[t["response_artifact_id"]]["path"]
                    ==end["log_ref"]+"/output.json","prediction provenance")
            if group(k) in DETECT:continue
            timing,result=check_response(z,k,end,t,s,servers)
            calls.append(dict(start_utc=starts[k],**timing))
            valid=result if row["outcome"]=="ok" else {}
            require(row["nodes"]==valid.get("nodes",[]) and row["edges"]==valid.get("edges",[]) and
                    row["text"]==(valid.get("text","") if group(k).startswith("R0-") else ""),"graph differs")
        require(seen=={k for k in states if group(k)!="D"} and len(omitted)==23*count,"unlinked outputs")
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=calls[0].keys(),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(calls,key=lambda c:c["start_utc"]))
        times=buf.getvalue().encode()
        preds=z.read("predictions.jsonl")
        result=dict(run=rid,config=fp,archive=dict(bytes=path.stat().st_size,sha256=file_sha(path),name=path.name),
                    frames=count,servers=servers,tasks=len(states),attempts=len(ends),states=dict(counters),
                    outcomes=dict(outcomes),prediction_sha256=sha(preds),calls_sha256=sha(times),model_attempts=len(calls),
                    files=len(files),prior_files=len(omitted),prior_index_sha256=sha(pack(omitted)))
        return result,times,preds,omitted


def restore_file(dest,name,data):
    if not dest:return
    p=dest/valid_name(name)
    require(p.resolve().is_relative_to(dest),"bad output")
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(data)

def restore_and_check(path,base_zip,omitted,dest=None,compare_live=False):
    """Validate every byte in the two archives before exposing a reconstructed run."""
    entry=read(ROOT/"reproduce/assets.json")["files"][BASE]
    require(file_sha(base_zip)==entry["sha256"] and base_zip.stat().st_size==entry["bytes"],"different R2 ZIP")
    if dest:
        require(dest.is_absolute() and dest.resolve()==dest and dest.name==LIVE.name and
                not dest.exists() and not dest.is_symlink() and dest.parent.is_dir(),"need a fresh destination")
        with zipfile.ZipFile(path) as delta:
            needed=sum(i.file_size+4096 for i in delta.infolist())+sum(n+4096 for h,n in omitted.values())
        require(shutil.disk_usage(dest.parent).free>needed+5*2**30,"reserve disk space")
    def take(folder,name,data):
        if compare_live:
            p=LIVE/valid_name(name)
            validate_path(p,LIVE)
            require(p.read_bytes()==data,"mismatch with original "+name)
        restore_file(folder,name,data)
    with tempfile.TemporaryDirectory(dir=dest.parent if dest else WORK) as tmp:
        temp=Path(tmp).resolve()/LIVE.name if dest else None
        with zipfile.ZipFile(path) as delta,zipfile.ZipFile(base_zip) as z:
            saved={k[len(PREFIX):]:(h,n) for k,h,n in json.loads(z.read("index.json")) if k.startswith(PREFIX)}
            require(saved.keys()==HEADER|omitted.keys(),"original archive coverage changed")
            for name,(digest,size) in saved.items():
                raw=z.read("sha256/"+digest)
                require(sha(raw)==digest and len(raw)==size,"damaged R2 ZIP")
                if name in omitted:
                    require(omitted[name]==(digest,size),"changed detector output")
                    take(temp,name,raw)
                elif name=="predictions.jsonl":
                    prior={r["task_id"]:r for r in map(json.loads,raw.splitlines())}
                    current={r["task_id"]:r for r in sequence(delta,"predictions") if r["condition"] in DETECT}
                    require(prior==current and len(prior)==3660,"changed R2 records")
                elif name=="summary.json":
                    require(json.loads(raw)["attempt_ends"]==8235,"wrong checkpoint")
                else:require(delta.read(name).startswith(raw),"changed R2 record "+name)
            for name in delta.namelist():
                take(temp,name,delta.read(name))
        if dest:
            require(not dest.exists() and temp.parent==Path(tmp).resolve(),"restore destination changed")
            temp.rename(dest)

def direct_match(path):
    with zipfile.ZipFile(path) as z:
        done={}
        for t in sequence(z,"tasks"):
            if group(t["task_id"]) in DIRECT and t["state"]=="finished":done[t["task_id"]]=t
        require(len(done)==3660,"missing direct outcomes")
        for p in sorted(DEST.glob("[QG]-*.jsonl.gz")):
            with gzip.open(p,"rb") as f:
                for item in map(json.loads,f):
                    key=item["task"]["task_id"]
                    require(item["task"]==done.pop(key),"different final task")
                    for a in item["trials"][-1]["artifacts"]:
                        require(a["text"].encode()==z.read(a["metadata"]["path"]),"changed direct response")
        require(not done,"incomplete PC checkpoints")

def available(cache,name,tag,entry,offline):
    target=cache/name
    if not target.exists():
        require(offline or shutil.disk_usage(cache).free>entry["bytes"]+5*2**30,"disk reserve")
    fetch(f"{RELEASES}/{tag}/{name}",target,entry["bytes"],entry["sha256"],offline)
    return target

def record(cache,offline,restore,capture=False):
    cache.mkdir(exist_ok=True,parents=True)
    WORK.mkdir(exist_ok=True,parents=True)
    q=script_jobs()
    if capture:
        require(not restore and cache==HOLD and not (FULL/"receipt.json").exists(),"existing result or wrong target")
        raw=(JOB/"events.jsonl").read_bytes()
        log=(JOB/LOG).read_bytes()
        dispatch(q,raw)
        path=cache/NAME
        if not path.exists():
            require(shutil.disk_usage(cache).free>6*2**30,"disk reserve")
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                candidate=Path(tmp).resolve()/NAME
                make(LIVE,candidate)
                require(not path.exists(),"changed destination")
                candidate.rename(path)
    else:
        raw=(FULL/"events.jsonl").read_bytes()
        log=gzip.decompress((FULL/"dispatch.log.gz").read_bytes())
        r=read(FULL/"receipt.json")
        path=available(cache,NAME,TAG,r["archive"],offline)
    start,end=dispatch(q,raw)
    report,times,preds,omitted=inspect(path)
    direct_match(path)
    item=read(ROOT/"reproduce/assets.json")["files"][BASE]
    base=ROOT/".local/evidence"/(BASE+".zip") if capture else cache/(BASE+".zip")
    if not base.exists():base=available(cache,base.name,item["release"],item,offline)
    report.update(dispatch=sha(raw),stdout=sha(log),detector_zip=item["sha256"],exit=end["exit"],
                  start=start["utc"],end=end["utc"],seconds=(utc(end["utc"])-utc(start["utc"])).total_seconds())
    records={"events.jsonl":raw,"dispatch.log.gz":log,"calls.tsv.gz":times,
             "predictions.jsonl.gz":preds,"receipt.json":packed(report)}
    if not capture:
        for name,data in records.items():
            old=(FULL/name).read_bytes()
            require((gzip.decompress(old) if name.endswith(".gz") else old)==data,"changed public evidence "+name)
    restore_and_check(path,base,omitted,restore,capture)
    if capture:
        for name,data in records.items():put(FULL/name,data,name.endswith(".gz"))
    print("verified",report["run"],report["frames"],"frames",report["attempts"],"attempts",
          report["files"]+report["prior_files"],"files",report["archive"]["sha256"])

def collect(q):
    p=FULL/"receipt.json"
    if not p.exists():return []
    r=read(p)
    raw=(FULL/"events.jsonl").read_bytes()
    start,end=dispatch(q,raw)
    require(r["run"]==LIVE.name and r["config"]==CFG and r["frames"]==915 and
            r["tasks"]==19215 and r["prior_files"]==21045 and r["archive"]["name"]==NAME
            and re.fullmatch("[a-f0-9]{64}",r["archive"]["sha256"]) and r["dispatch"]==sha(raw)
            and r["start"]==start["utc"] and r["end"]==end["utc"] and r["exit"]==0 and
            r["seconds"]==(utc(end["utc"])-utc(start["utc"])).total_seconds(),"changed completion record")
    for name,key in [("dispatch.log","stdout"),("calls.tsv","calls_sha256"),("predictions.jsonl","prediction_sha256")]:
        require(sha(gzip.decompress((FULL/(name+".gz")).read_bytes()))==r[key],"changed journal "+name)
    return [(477,"pc-477",r["seconds"],p)]

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache",type=Path,default=HOLD)
    cli.add_argument("--capture",action="store_true",help="maintainer: require completed original job and checkpoints")
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--restore",type=Path,help="new directory named ego-k2-v1, under an existing directory")
    a=cli.parse_args()
    record(a.cache.resolve(),a.offline,a.restore.absolute() if a.restore else None,a.capture)
