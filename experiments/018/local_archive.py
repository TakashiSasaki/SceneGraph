"""Check the PC global/local arms, including rejected graphs and every request. No GPU."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

from archives import file_sha,valid_name
from capture import PREPARED,ROOT,WORK,RECORDS,put,packed,require,read,sha
from direct import pack
from local_plan import PLANS,load
import local_prefix
from pc_archive import SERVER,available,checked_servers,script_jobs,utc,validate_path
from stage_archive import RAW,private_check,rows,timing

FIXED=("manifest.json","sources.jsonl","conditions.jsonl","pools.jsonl","requests.jsonl")
HEADER=set(FIXED)|{"record_status.json","summary.json"}|{s+".jsonl" for s in
         "artifacts attempts checks gpu predictions tasks".split()}
MODES=("global-group","local")
PROGRAM="016-local-compare-v1"
CROP=re.compile(r"raw/[0-9a-f]{2}/[0-9a-f]{32}/crop\.jpg")


def ledger(q,n,events):
    """Bind both dispatch actions to the original scripts and plan."""
    require(n in PLANS,"unknown plan")
    run=PREPARED[n-1]
    commands=[["016/local_compare/run.py","execute",run,"Q","G"],
              ["016/local_compare/run.py","report",run,"--out",f"experiments/016/measurements/{run}.json"]]
    seq=list(map(json.loads,events.splitlines()))
    require(len(seq)==5,"two complete actions required")
    pid=seq[0]["pid"]
    prev=None
    out=[]
    for i,cmd in enumerate(commands):
        k=n+i
        a,b=seq[2*i:2*i+2]
        row=q[k]
        key=sha(pack([cmd,row["script_sha256"]]))
        log=f"{i:03d}-{key[:10]}.log"
        require(row["command"].split()==cmd and row["dispatch_sha256"]==key
                and row["script"]=="experiments/"+cmd[0] and file_sha(ROOT/row["script"])==row["script_sha256"],
                "changed comparison command")
        require((a["event"],b["event"])==("start","done") and a["job"]==b["job"]==cmd
                and a["pid"]==b["pid"]==pid and a["key"]==b["key"]==key and a["log"]==b["log"]==log
                and b["exit"]==0 and (not prev or prev<=utc(a["utc"])) and utc(a["utc"])<utc(b["utc"]),
                "unconfirmed comparison command")
        prev=utc(b["utc"])
        out.append(dict(number=k,start=a["utc"],end=b["utc"],log=log,exit=0,
                        seconds=(prev-utc(a["utc"])).total_seconds()))
    last=seq[-1]
    require(last["event"]=="drained" and last["pid"]==pid and last["key"]==sha(pack(commands))
            and last["n"]==2 and prev<=utc(last["utc"]),"unconfirmed end")
    return out


def paths(cfg,servers,artifacts):
    code={"recipe/"+k:v for k,v in cfg["code"].items()}
    require(code and all(re.fullmatch(r"recipe/[a-z0-9_]+\.py",k) for k in code),"source file name")
    files=HEADER|set(code)
    require(len(servers)==2 and all(re.fullmatch(r"[QG]-[a-f0-9]{12}",s) for s in servers),"servers")
    files.update("servers/"+s+"/"+k for s in servers for k in SERVER)
    for a in artifacts:
        path=a["path"]
        aid=a["attempt_id"]
        require((RAW.fullmatch(path) or CROP.fullmatch(path)) and path not in files and path.split("/")[1:3]==[aid[:2],aid]
                and a["artifact_id"]==sha(pack([aid,path])),"artifact identity")
        files.add(path)
    return {k for k in files if not CROP.fullmatch(k)}


def make(folder,path):
    require(read(folder/"summary.json")["first_open"] is None and not path.exists(),"unfinished or existing")
    servers={s.name for s in (folder/"servers").iterdir()}
    with (folder/"artifacts.jsonl").open("rb") as src:
        names=paths(read(folder/"manifest.json")["config"],servers,map(json.loads,src))
    with (folder/"artifacts.jsonl").open("rb") as src:
        for a in map(json.loads,src):
            if CROP.fullmatch(a["path"]):
                image=folder/a["path"]
                validate_path(image,folder)
                require(image.stat().st_size==a["size"] and file_sha(image)==a["sha256"],"changed crop")
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(names):
            p=folder/valid_name(name)
            validate_path(p,folder)
            z.write(p,name)


def frozen(n):
    return {k:load(RECORDS/PLANS[n],k) for k in FIXED}


def inspect(path,plan,measurement):
    """Use frozen input bytes as the trust anchor. Compare answers with the exported report."""
    man=json.loads(plan["manifest.json"])
    cfg=man["config"]
    run=man["run_id"]
    fp=man["config_sha256"]
    require(run+".zip"==path.name and fp==sha(pack(cfg)) and man["program"]==PROGRAM==cfg["program"]
            and man["split"]=="exploratory" and cfg["modes"]==list(MODES) and cfg["models"]==["Q","G"]
            and cfg["pool_sha256"]==sha(plan["pools.jsonl"]) and cfg["requests_sha256"]==sha(plan["requests.jsonl"]),
            "frozen configuration")
    report=json.loads(measurement)
    require(report["run"]==run and report["parent"]==cfg["source_run"] and report["source_pin"]==cfg["source_pin"],
            "different parent")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        servers={s.split("/")[1] for s in names if s.startswith("servers/")}
        require(len(names)==len({k.casefold() for k in names}) and
                set(names)==paths(cfg,servers,rows(z,"artifacts")),"unexpected file inventory")
        for k,data in plan.items():
            require(z.read(k)==data,"changed input "+k)
        for k,h in cfg["code"].items():
            require(sha(z.read("recipe/"+k))==h,"changed recipe")
        for k in names:
            valid_name(k)
            if not k.startswith(("raw/","recipe/")):
                with z.open(k) as src:
                    for line in src:private_check(line,k)
        require(set(report["child_pin"])=={"manifest.json","predictions.jsonl","tasks.jsonl","attempts.jsonl","artifacts.jsonl"}
                and all(sha(z.read(k))==h for k,h in report["child_pin"].items()),"changed input to report")
        models=checked_servers(z,("Q","G"))
        for model,s in models.items():
            data=z.read("servers/"+s["server"]+"/server.log")
            match=re.findall(rb"offloaded\s+(\d+)/(\d+)\s+layers",data)
            # Some PC servers suppress startup messages. Preserve unknown instead of inferring offload.
            s["layer_counts"]=[int(v) for v in match[-1]] if match else None
            samples=[r["values"] for r in rows(z,"gpu") if r["stage"]==model and r.get("values")]
            s["gpu_samples"]=len(samples)
        artifacts={}
        for a in rows(z,"artifacts"):
            k=a["path"]
            require(a["run_id"]==run and a["artifact_id"] not in artifacts,"foreign artifact")
            if CROP.fullmatch(k):
                request=json.loads(z.read(k.removesuffix("crop.jpg")+"input.json"))
                require(request["image_sha256"]==a["sha256"] and a["size"]>0,
                        "wrong JPEG reference")
            else:
                data=z.read(k)
                private_check(data,k)
                require(len(data)==a["size"] and sha(data)==a["sha256"],"altered raw response")
            artifacts[a["artifact_id"]]=a
        tasks={}
        for i,t in enumerate(rows(z,"tasks"),1):
            require(t["event_seq"]==i and t["run_id"]==run and t["config_sha256"]==fp and not t.get("cacheable"),
                    "changed task history")
            tasks[t["task_id"]]=t
        summary=json.loads(z.read("summary.json"))
        require(summary["first_open"] is None and summary["logical_tasks"]==len(tasks)
                and summary["run_id"]==run and summary["states"]=={"finished":len(tasks)}
                and all(t["state"]=="finished" for t in tasks.values()),"incomplete graph set")
        times,calls=timing(z,tasks)
        preds=z.read("predictions.jsonl")
        validate_answers(z,cfg,tasks,artifacts,summary,preds,calls,report,models)
        rec=dict(run=run,config=fp,models=models,files=len(names),tasks=len(tasks),records=len(preds.splitlines()),
                 omitted_crops=sum(bool(CROP.fullmatch(a["path"])) for a in artifacts.values()),
                 attempts=summary["attempt_ends"],calls=len(calls),generated_at_cap=sum(c["generated_tokens"]==4096 for c in calls),
                 calls_sha256=sha(times),predictions=sha(preds),measurement=sha(measurement),
                 archive=dict(name=path.name,bytes=path.stat().st_size,sha256=file_sha(path)))
    return rec,times,preds


def validate_answers(z,cfg,tasks,artifacts,summary,preds,calls,report,models):
    """Check attempt selections and outputs before validating the two graph arms."""
    starts={}
    ends={}
    seen=set()
    for a in rows(z,"attempts"):
        aid=a["attempt_id"]
        tid=a["task_id"]
        require(a["run_id"]==summary["run_id"] and tid in tasks,"foreign attempt")
        if a["event"]=="start":
            require(aid not in starts,"duplicate start")
            starts[aid]=a
            continue
        t=tasks[tid]
        require(a["event"]=="end" and aid not in ends and starts[aid]["task_id"]==tid and
                a["log_ref"]=="raw/"+aid[:2]+"/"+aid and starts[aid]["request_sha256"]==a["request_sha256"],
                "bad attempt link")
        ends[aid]=a
        for ref in a["output_artifact_ids"]:
            item=artifacts[ref]
            require(item["attempt_id"]==aid and item["task_id"]==tid and ref not in seen,"bad raw link")
            seen.add(ref)
        prefix=a["log_ref"]+"/"
        req=json.loads(z.read(prefix+"input.json"))
        out=json.loads(z.read(prefix+"output.json"))
        require(a["response_artifact_id"] in a["output_artifact_ids"] and
                artifacts[a["response_artifact_id"]]["path"]==prefix+"output.json" and
                a["request_sha256"]==out["request_sha256"]==sha(pack([t["config_sha256"],req])) and
                a["outcome"]==out["outcome"] and a["duration_s"]==out["duration_s"],"wrong response")
        if t["stage"]=="relationships":
            require(req["model"]==t["condition_id"].split("-")[1] and "operator" not in req,
                    "wrong model")
        else:
            require(t["stage"] in ("frozen","record") and "operator" in req,"unknown task")
    require(starts.keys()==ends.keys() and len(ends)==summary["attempts"]==summary["attempt_ends"]
            and seen==artifacts.keys(),"missing attempts or artifacts")
    for t in tasks.values():
        a=ends[t["selected_attempt_id"]]
        require(all(t[k]==a[k] for k in ("task_id","output_artifact_ids","request_sha256","outcome",
                "response_artifact_id")),"wrong selected attempt")
    groups={}
    for c in calls:
        t=tasks[c["task"]]
        require(c["stage"]=="relationships" and c["server"] in ("-",models[c["model"]]["server"]),
                "unmatched model server")
        groups.setdefault((t["condition_id"],c["frame"]),[]).append(c)
    sources={s["id"]:s for s in cfg["sources"]}
    wanted={arm+"/"+ident for arm in cfg["conditions"] for ident in sources}
    status=json.loads(z.read("record_status.json"))
    actual={}
    for p in map(json.loads,preds.splitlines()):
        tid=p["task_id"]
        require(tid in wanted and tid not in actual and tid==p["condition"]+"/"+p["id"]
                and p["run_id"]==summary["run_id"],"prediction key")
        t=tasks[tid]
        require(t["stage"]=="record" and p["outcome"]==t["outcome"]
                and p["source_ref"]==artifacts[t["response_artifact_id"]]["path"]
                and all(p[k]==sources[p["id"]][k] for k in ("clip_id","frame_id","sha256","t_ms","time_s")),
                "prediction reference")
        result=json.loads(z.read(p["source_ref"]))["result"] or {}
        for k in ("nodes","edges"):
            require(p[k]==(result.get(k,[]) if p["outcome"]=="ok" else []),"unverified graph")
        actual[tid]=p
    require(wanted==actual.keys() and status["exported_records"]==status["planned_records"]==len(wanted)
            and not status["pending_records"] and Counter(p["outcome"] for p in actual.values())==status["outcomes"],
            "not all frames recorded")
    frozen_pools={p["source_task"]:p for p in rows(z,"pools")}
    observed=set()
    totals={k:Counter() for k in cfg["top"]}
    for row in report["frames"]:
        arm,ident=row["condition"],row["id"]
        pool=frozen_pools[arm+"/"+ident]
        require(row["source_task"]==pool["source_task"] and row["pool_sha256"]==pool["pool_sha256"]
                and row["missing"]==pool["missing"] and row["outcomes"]["all"]==pool["source_outcome"]
                and (arm,ident) not in observed,"report input")
        observed.add((arm,ident))
        count=totals[arm]
        count["frames"]+=1
        leaves=None
        for mode in MODES:
            condition=arm+"-"+mode
            g=actual[condition+"/"+ident]
            require(g["outcome"]==row["outcomes"][mode] and g["source_ref"]==row["evidence"][mode],
                    "report graph mismatch")
            answer=json.loads(z.read(g["source_ref"]))["result"] or {}
            if pool["missing"]:
                require(g["outcome"]=="upstream_failed" and answer["missing"]==pool["missing"],"missing input")
            else:
                require(answer["pool_sha256"]==pool["pool_sha256"] and
                        (leaves is None or leaves==answer["leaves"]),"unpaired groups")
                leaves=answer["leaves"]
                for leaf in leaves:
                    t=tasks[leaf["tasks"][mode]]
                    require(t["unit_id"]==ident and t["condition_id"]==condition,"wrong source image")
                    prefix=ends[t["selected_attempt_id"]]["log_ref"]+"/"
                    req=json.loads(z.read(prefix+"input.json"))
                    require(all(req[k]==leaf[k] for k in ("scope_ids","primary_ids"))
                            and req["pool_sha256"]==pool["pool_sha256"],"wrong candidate scope")
            work=groups.pop((condition,ident),[])
            cost=row["costs"][mode]
            require(cost["calls"]==len({a["task"] for a in work}) and cost["attempts"]==len(work)
                    and cost["unknown_durations"]==sum(a["duration_s"] is None for a in work)
                    and cost["attempt_seconds"]==sum(a["duration_s"] or 0 for a in work),"report timing")
            count[mode+":calls"]+=cost["calls"]
            count[mode+":attempt_seconds"]+=cost["attempt_seconds"]
        if leaves is not None:
            require(row["leaf_groups"]==len(leaves) and
                    row["full_frame_fallbacks"]==sum(x["fallback"] for x in leaves),"fallback count")
            count.update(groups=len(leaves),full_frame_fallbacks=row["full_frame_fallbacks"])
        for mode,value in row["outcomes"].items():count[mode+":"+value]+=1
        expected={a+"_vs_"+b for a,b in (("all","local"),("all","global-group"),MODES)
                  if row["outcomes"][a]==row["outcomes"][b]=="ok"}
        require(expected==row["comparisons"].keys(),"wrong paired denominator")
        for key,x in row["comparisons"].items():
            count[key+":paired"]+=1
            count.update({key+":"+k:v for k,v in x["counts"].items()})
    require(not groups and len(observed)*2==len(wanted) and
            {k:dict(v) for k,v in totals.items()}==report["totals"],"report totals")


def restore(path,dest,report):
    """Recreate image derivatives only from locally supplied, pinned frames."""
    import sys
    from PIL import Image
    from pc_archive import restore_file
    sys.path.insert(0,str(ROOT/"experiments/015"))
    import detector_extras as dx
    require(dest.is_absolute() and dest.name==path.stem and dest==dest.resolve()
            and dest.parent.is_dir() and not dest.exists() and not dest.is_symlink(),"use a fresh run directory")
    with zipfile.ZipFile(path) as z,tempfile.TemporaryDirectory(dir=dest.parent) as root:
        folder=Path(root).resolve()/path.stem
        cfg=json.loads(z.read("manifest.json"))["config"]
        require(file_sha(Path(dx.__file__))==cfg["code"]["detector_extras.py"],"changed crop function")
        src={s["id"]:s for s in cfg["sources"]}
        tasks={t["task_id"]:t for t in rows(z,"tasks")}
        crops=[a for a in rows(z,"artifacts") if CROP.fullmatch(a["path"])]
        required=sum(i.file_size+4096 for i in z.infolist())+sum(a["size"]+4096 for a in crops)
        require(shutil.disk_usage(root).free>required,"not enough space")
        for k in z.namelist():
            restore_file(folder,k,z.read(k))
        last=None
        for a in crops:
            key=a["path"]
            task=tasks[a["task_id"]]
            sid=task["unit_id"]
            if last!=sid:
                p=(ROOT/src[sid]["path"]).resolve()
                require(p.is_relative_to(ROOT) and file_sha(p)==src[sid]["sha256"],"wrong input "+sid)
                with Image.open(p) as original:frame=original.convert("RGB")
                last=sid
            req=json.loads(z.read(key.removesuffix("crop.jpg")+"input.json"))
            data=dx._region(frame,req["rect"])
            require(len(data)==a["size"] and sha(data)==a["sha256"]==req["image_sha256"],"crop bytes "+key)
            restore_file(folder,key,data)
        # Replay upstream reconstruction and all comparisons using the original Python files on disk.
        sys.path.insert(0,str(ROOT/"experiments/016/local_compare"))
        import run as local
        require(all(file_sha(p)==cfg["code"][p.name] for p in local.SCRIPTS),"different comparison code")
        require(pack(local.report(folder))+b"\n"==report,"offline replay differs")
        require(not dest.exists() and not dest.is_symlink(),"destination appeared")
        folder.rename(dest)


def record(n,cache,offline=False,capture=False,restore_to=None):
    run=PREPARED[n-1]
    name=run+".zip"
    rid=f"pc-{n}"
    dest=RECORDS/rid/"closed"
    job=ROOT/".local/scenegraph-jobs"/("sg018-"+rid)
    plan=frozen(n)
    cache.mkdir(exist_ok=True,parents=True)
    if capture:
        require(not restore_to and cache==WORK/rid and not (dest/"receipt.json").exists(),"already recorded")
        events=(job/"events.jsonl").read_bytes()
        jobs=ledger(script_jobs(),n,events)
        logs=[(job/j["log"]).read_bytes() for j in jobs]
        measure=(ROOT/"experiments/016/measurements"/(run+".json")).read_bytes()
        path=cache/name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                temp=Path(tmp).resolve()/name
                make(ROOT/"experiments/016/runs"/run,temp)
                require(not path.exists(),"archive exists")
                temp.rename(path)
    else:
        meta=read(dest/"receipt.json")
        path=available(cache,name,"evidence-018-"+rid,meta["archive"],offline)
        events=(dest/"events.jsonl").read_bytes()
        jobs=ledger(script_jobs(),n,events)
        logs=[load(dest,j["log"]) for j in jobs]
        measure=load(dest,"report.json")
    rec,times,preds=inspect(path,plan,measure)
    if (dest.parent/"prefix").exists():
        with zipfile.ZipFile(path) as z:
            prefix=local_prefix.audit(n,archive=z)
        local_prefix.compare(prefix,times)
    rec.update(number=n,steps=jobs,dispatch=sha(events),stdout=[sha(t) for t in logs])
    files={"events.jsonl":events,"calls.tsv.gz":times,"predictions.jsonl.gz":preds,"report.json.gz":measure}
    files.update({j["log"]+".gz":t for j,t in zip(jobs,logs)})
    files["receipt.json"]=packed(rec)
    for key,raw in files.items():
        if capture:put(dest/key,raw,key.endswith(".gz"))
        else:
            actual=(dest/key).read_bytes()
            require((gzip.decompress(actual) if key.endswith(".gz") else actual)==raw,"public record mismatch "+key)
    if restore_to:restore(path,restore_to,measure)
    print("verified",run,"calls",rec["calls"],"graphs",rec["records"],"referenced JPEGs",rec["omitted_crops"],
          rec["archive"]["sha256"])


def collect(q):
    for n in PLANS:
        rid=f"pc-{n}"
        dest=RECORDS/rid/"closed"
        if (dest.parent/"prefix").exists():local_prefix.audit(n)
        receipt=dest/"receipt.json"
        if not receipt.exists():continue
        rec=read(receipt)
        man=json.loads(load(RECORDS/PLANS[n],"manifest.json"))
        cfg=man["config"]
        events=(dest/"events.jsonl").read_bytes()
        jobs=ledger(q,n,events)
        report=load(dest,"report.json")
        calls=load(dest,"calls.tsv")
        preds=load(dest,"predictions.jsonl")
        require(rec["run"]==man["run_id"]==PREPARED[n-1] and rec["number"]==n and
                rec["config"]==man["config_sha256"] and rec["dispatch"]==sha(events) and rec["steps"]==jobs
                and [sha(load(dest,j["log"])) for j in jobs]==rec["stdout"],"bad execution receipt")
        require(rec["measurement"]==sha(report) and rec["calls_sha256"]==sha(calls)
                and rec["predictions"]==sha(preds) and len(calls.splitlines())-1==rec["calls"]
                and len(preds.splitlines())==rec["records"]==len(cfg["sources"])*len(cfg["conditions"])
                and rec["archive"]["name"]==rec["run"]+".zip" and rec["archive"]["bytes"]>0
                and re.fullmatch("[0-9a-f]{64}",rec["archive"]["sha256"]),"wrong local comparison files")
        verify_public(cfg,rec,json.loads(report),calls,preds)
        for step in jobs:
            yield step["number"],rid,step["seconds"],receipt


def verify_public(cfg,rec,report,calls,preds):
    """Recount paired edges and requests using Git evidence only; no truth labels."""
    require(report["run"]==rec["run"] and report["parent"]==cfg["source_run"] and
            report["source_pin"]==cfg["source_pin"] and report["child_pin"]["predictions.jsonl"]==sha(preds),
            "wrong source")
    requests=list(csv.DictReader(io.StringIO(calls.decode()),delimiter="\t"))
    require(len({r["attempt"] for r in requests})==rec["calls"]==len(requests),"attempt count")
    sets={}
    for c in requests:
        mode=c["task"].split("/")[0]
        require(c["stage"]=="relationships" and mode in cfg["conditions"] and c["model"]==mode.split("-")[1]
                and c["server"] in ("-",rec["models"][c["model"]]["server"]),"wrong model")
        sets.setdefault((mode,c["frame"]),[]).append(c)
    expected={(s["id"],k) for s in cfg["sources"] for k in cfg["top"]}
    graphs={p["task_id"]:p for p in map(json.loads,preds.splitlines())}
    require(len(graphs)==2*len(expected)==rec["records"],"duplicate prediction key")
    for row in report["frames"]:
        sid,k=row["id"],row["condition"]
        require((sid,k) in expected,"unknown comparison")
        expected.remove((sid,k))
        edges=[]
        for mode in MODES:
            name=k+"-"+mode
            g=graphs[name+"/"+sid]
            require(g["outcome"]==row["outcomes"][mode] and g["source_ref"]==row["evidence"][mode]
                    and g["id"]==sid and g["condition"]==name,"graph link")
            arm=sets.pop((name,sid),[])
            seconds=sum(float(c["duration_s"] or 0) for c in arm)
            cost=row["costs"][mode]
            require(len(arm)==cost["attempts"] and len({x["task"] for x in arm})==cost["calls"]
                    and seconds==cost["attempt_seconds"],"response count or duration")
            edges.append({(e["subject_id"],e["predicate"],e["object_id"]) for e in g["edges"]})
        key="global-group_vs_local"
        paired=all(row["outcomes"][m]=="ok" for m in MODES)
        require((key in row["comparisons"])==paired,"wrong pair status")
        if paired:
            c=row["comparisons"][key]["counts"]
            a,b=edges
            require([c.get("edges_"+k,0) for k in ("both","global-group_only","local_only","union")]==
                    [len(a&b),len(a-b),len(b-a),len(a|b)],"different directed edges")
    require(not expected and not sets,"unmatched calls or images")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,choices=tuple(PLANS))
    cli.add_argument("--cache",type=Path)
    cli.add_argument("--capture",action="store_true",help="maintainer only, after execute and report return successfully")
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--restore",type=Path,help="new folder named for the run, requires original frames and source run")
    a=cli.parse_args()
    cache=(a.cache or WORK/f"pc-{a.number}").resolve()
    record(a.number,cache,a.offline,a.capture,a.restore.absolute() if a.restore else None)


def restore(path,dest,report):
    """Recreate image derivatives only from locally supplied, pinned frames."""
    import sys
    from PIL import Image
    from pc_archive import restore_file
    sys.path.insert(0,str(ROOT/"experiments/015"))
    import detector_extras as dx
    require(dest.is_absolute() and dest.name==path.stem and dest==dest.resolve()
            and dest.parent.is_dir() and not dest.exists() and not dest.is_symlink(),"use a fresh run directory")
    with zipfile.ZipFile(path) as z,tempfile.TemporaryDirectory(dir=dest.parent) as root:
        folder=Path(root).resolve()/path.stem
        cfg=json.loads(z.read("manifest.json"))["config"]
        require(file_sha(Path(dx.__file__))==cfg["code"]["detector_extras.py"],"changed crop function")
        src={s["id"]:s for s in cfg["sources"]}
        tasks={t["task_id"]:t for t in rows(z,"tasks")}
        crops=[a for a in rows(z,"artifacts") if CROP.fullmatch(a["path"])]
        required=sum(i.file_size+4096 for i in z.infolist())+sum(a["size"]+4096 for a in crops)
        require(shutil.disk_usage(root).free>required,"not enough space")
        for k in z.namelist():
            restore_file(folder,k,z.read(k))
        last=None
        for a in crops:
            key=a["path"]
            task=tasks[a["task_id"]]
            sid=task["unit_id"]
            if last!=sid:
                p=(ROOT/src[sid]["path"]).resolve()
                require(p.is_relative_to(ROOT) and file_sha(p)==src[sid]["sha256"],"wrong input "+sid)
                with Image.open(p) as original:frame=original.convert("RGB")
                last=sid
            req=json.loads(z.read(key.removesuffix("crop.jpg")+"input.json"))
            data=dx._region(frame,req["rect"])
            require(len(data)==a["size"] and sha(data)==a["sha256"]==req["image_sha256"],"crop bytes "+key)
            restore_file(folder,key,data)
        # Replay upstream reconstruction and all comparisons using the original Python files on disk.
        sys.path.insert(0,str(ROOT/"experiments/016/local_compare"))
        import run as local
        require(all(file_sha(p)==cfg["code"][p.name] for p in local.SCRIPTS),"different comparison code")
        require(pack(local.report(folder))+b"\n"==report,"offline replay differs")
        require(not dest.exists() and not dest.is_symlink(),"destination appeared")
        folder.rename(dest)


def record(n,cache,offline=False,capture=False,restore_to=None):
    run=PREPARED[n-1]
    name=run+".zip"
    rid=f"pc-{n}"
    dest=RECORDS/rid/"closed"
    job=ROOT/".local/scenegraph-jobs"/("sg018-"+rid)
    plan=frozen(n)
    cache.mkdir(exist_ok=True,parents=True)
    if capture:
        require(not restore_to and cache==WORK/rid and not (dest/"receipt.json").exists(),"already recorded")
        events=(job/"events.jsonl").read_bytes()
        jobs=ledger(script_jobs(),n,events)
        logs=[(job/j["log"]).read_bytes() for j in jobs]
        measure=(ROOT/"experiments/016/measurements"/(run+".json")).read_bytes()
        path=cache/name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=cache) as tmp:
                temp=Path(tmp).resolve()/name
                make(ROOT/"experiments/016/runs"/run,temp)
                require(not path.exists(),"archive exists")
                temp.rename(path)
    else:
        meta=read(dest/"receipt.json")
        path=available(cache,name,"evidence-018-"+rid,meta["archive"],offline)
        events=(dest/"events.jsonl").read_bytes()
        jobs=ledger(script_jobs(),n,events)
        logs=[load(dest,j["log"]) for j in jobs]
        measure=load(dest,"report.json")
    rec,times,preds=inspect(path,plan,measure)
    rec.update(number=n,steps=jobs,dispatch=sha(events),stdout=[sha(t) for t in logs])
    files={"events.jsonl":events,"calls.tsv.gz":times,"predictions.jsonl.gz":preds,"report.json.gz":measure}
    files.update({j["log"]+".gz":t for j,t in zip(jobs,logs)})
    files["receipt.json"]=packed(rec)
    for key,raw in files.items():
        if capture:put(dest/key,raw,key.endswith(".gz"))
        else:
            actual=(dest/key).read_bytes()
            require((gzip.decompress(actual) if key.endswith(".gz") else actual)==raw,"public record mismatch "+key)
    if restore_to:restore(path,restore_to,measure)
    print("verified",run,"calls",rec["calls"],"graphs",rec["records"],"referenced JPEGs",rec["omitted_crops"],
          rec["archive"]["sha256"])


def collect(q):
    for n in PLANS:
        rid=f"pc-{n}"
        dest=RECORDS/rid/"closed"
        receipt=dest/"receipt.json"
        if not receipt.exists():continue
        rec=read(receipt)
        man=json.loads(load(RECORDS/PLANS[n],"manifest.json"))
        cfg=man["config"]
        events=(dest/"events.jsonl").read_bytes()
        jobs=ledger(q,n,events)
        report=load(dest,"report.json")
        calls=load(dest,"calls.tsv")
        preds=load(dest,"predictions.jsonl")
        require(rec["run"]==man["run_id"]==PREPARED[n-1] and rec["number"]==n and
                rec["config"]==man["config_sha256"] and rec["dispatch"]==sha(events) and rec["steps"]==jobs
                and [sha(load(dest,j["log"])) for j in jobs]==rec["stdout"],"bad execution receipt")
        require(rec["measurement"]==sha(report) and rec["calls_sha256"]==sha(calls)
                and rec["predictions"]==sha(preds) and len(calls.splitlines())-1==rec["calls"]
                and len(preds.splitlines())==rec["records"]==len(cfg["sources"])*len(cfg["conditions"])
                and rec["archive"]["name"]==rec["run"]+".zip" and rec["archive"]["bytes"]>0
                and re.fullmatch("[0-9a-f]{64}",rec["archive"]["sha256"]),"wrong local comparison files")
        verify_public(cfg,rec,json.loads(report),calls,preds)
        for step in jobs:
            yield step["number"],rid,step["seconds"],receipt


def verify_public(cfg,rec,report,calls,preds):
    """Recount paired edges and requests using Git evidence only; no truth labels."""
    require(report["run"]==rec["run"] and report["parent"]==cfg["source_run"] and
            report["source_pin"]==cfg["source_pin"] and report["child_pin"]["predictions.jsonl"]==sha(preds),
            "wrong source")
    requests=list(csv.DictReader(io.StringIO(calls.decode()),delimiter="\t"))
    require(len({r["attempt"] for r in requests})==rec["calls"]==len(requests),"attempt count")
    sets={}
    for c in requests:
        mode=c["task"].split("/")[0]
        require(c["stage"]=="relationships" and mode in cfg["conditions"] and c["model"]==mode.split("-")[1]
                and c["server"] in ("-",rec["models"][c["model"]]["server"]),"wrong model")
        sets.setdefault((mode,c["frame"]),[]).append(c)
    expected={(s["id"],k) for s in cfg["sources"] for k in cfg["top"]}
    graphs={p["task_id"]:p for p in map(json.loads,preds.splitlines())}
    require(len(graphs)==2*len(expected)==rec["records"],"duplicate prediction key")
    for row in report["frames"]:
        sid,k=row["id"],row["condition"]
        require((sid,k) in expected,"unknown comparison")
        expected.remove((sid,k))
        edges=[]
        for mode in MODES:
            name=k+"-"+mode
            g=graphs[name+"/"+sid]
            require(g["outcome"]==row["outcomes"][mode] and g["source_ref"]==row["evidence"][mode]
                    and g["id"]==sid and g["condition"]==name,"graph link")
            arm=sets.pop((name,sid),[])
            seconds=sum(float(c["duration_s"] or 0) for c in arm)
            cost=row["costs"][mode]
            require(len(arm)==cost["attempts"] and len({x["task"] for x in arm})==cost["calls"]
                    and seconds==cost["attempt_seconds"],"response count or duration")
            edges.append({(e["subject_id"],e["predicate"],e["object_id"]) for e in g["edges"]})
        key="global-group_vs_local"
        paired=all(row["outcomes"][m]=="ok" for m in MODES)
        require((key in row["comparisons"])==paired,"wrong pair status")
        if paired:
            c=row["comparisons"][key]["counts"]
            a,b=edges
            require([c.get("edges_"+k,0) for k in ("both","global-group_only","local_only","union")]==
                    [len(a&b),len(a-b),len(b-a),len(a|b)],"different directed edges")
    require(not expected and not sets,"unmatched calls or images")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,choices=tuple(PLANS))
    cli.add_argument("--cache",type=Path)
    cli.add_argument("--capture",action="store_true",help="maintainer only, after execute and report return successfully")
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--restore",type=Path,help="new folder named for the run, requires original frames and source run")
    a=cli.parse_args()
    cache=(a.cache or WORK/f"pc-{a.number}").resolve()
    record(a.number,cache,a.offline,a.capture,a.restore.absolute() if a.restore else None)
