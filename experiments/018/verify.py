"""Offline checks for 018. Treat the original 472-entry checkpoint as immutable."""
import argparse
import ast
import csv
from datetime import datetime
import gzip
import io
import json
import re
from capture import GROUPS,JOBS,PREPARED,R5_REGISTRY,R5_SHA,RECORDS,read,require,sha,packed
from prepare import HERE,ROOT,BASE,PREV
import dino
import direct
import reports
import throughput
import matched
import stage_index
import local_plan
import local_archive
import local_rank_evidence
import local_pairs
import local_storage
import direct_graphs
import box_direct
import box_refinement
import box_paths
from gpu_choice import allowed_cards
import stage_pairs
import stage_assess
import frame_jobs
import one_archive
import one_assess
import stage_repeat
import direct_assess
import stability
import repeat_dino
import telemetry
import parallel
import search_index
import pc_archive
import refine_checkpoint
import edge_repetition
import refine_pairs
import rank_check
import preflight_ego

EXP=HERE.parent/"016"
def digest(p):return sha(p.read_bytes())
def queue():
    with (ROOT/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        q={int(r["number"]):r for r in csv.DictReader(f,delimiter="\t")}
    require(len(q)==1854 and {n for n,r in q.items() if r["state"]=="完了記録あり"}==set(range(1,473)),
            "check baseline, do not count newer queue entries twice")
    return q

def planned():
    dino.csv=csv
    dino.require=require
    dino.file_hash=digest
    jobs={}
    for ds in ("tum","ego"):
        for parts in (["shuffle","equal"],["rest"]):
            dino.SPEC={"dataset":ds,"parts":parts}
            rows=dino.partition_jobs(ROOT)
            for k in (1,2):
                chunks=dino.balance(rows,k)
                require(len(chunks)==k and sorted(j["number"] for a in chunks for j in a)==
                        sorted(j["number"] for j in rows),"allocation")
            for j in rows:
                require(j["number"] not in jobs,"duplicate registration")
                jobs[j["number"]]=j
    require(len(jobs)==40 and sum(j["frames"] for j in jobs.values())==16352,"wrong plan")
    return jobs

def prior(q):
    p=PREV/"records/sg017-rank-20261230-a2/result.json"
    r=read(p)
    require(r["success"] and [row["number"] for row in r["outputs"]["phases"]]==list(range(473,477)),"017 run")
    for x in r["outputs"]["phases"]:
        require(x["exit"]==0 and q[x["number"]]["command"]==x["command"],"017 command")
        yield x["number"],p.parent.name,x["seconds"],p

def base_check(cmd):
    _,ds,clip,block,model=cmd.split()
    base=EXP/"frame_one"
    out=base/"reports"/clip/("R1-"+model)/block
    pins=[base/"assess.py",base/"split.py",EXP/"history.py",EXP/"bridge.py",
          EXP/"queries"/(ds+".jsonl"),EXP/(ds+"_frames.jsonl"),base/"registration/summary.json"]
    files=[out/name for name in ("answers.json.gz","sources.json.gz","last_ms.tsv","metrics.tsv")]
    require({x.name:digest(x) for x in pins+files}==read(out/"hashes.json"),"changed report "+str(out))
    for f in files[:2]:json.loads(gzip.decompress(f.read_bytes()))

def r5_plan(path,stdout):
    """1102 checks the original requested records, even before any R5 predictions exist."""
    require(digest(R5_REGISTRY)==R5_SHA,"changed R5 registration")
    registry=read(R5_REGISTRY)
    expected=[]
    for ds,clips,count in (("ego",8,915),("tum",6,1185)):
        for model in "QG":
            name=f"{ds}-k2-r5-{model}-v2"
            info=registry[name]
            data={k:gzip.decompress((path/name/(k+".gz")).read_bytes()) for k in info["files"]}
            require({k:sha(b) for k,b in data.items()}==info["files"],"R5 input differs")
            cfg=json.loads(data["manifest.json"])["config"]
            src=list(map(json.loads,data["sources.jsonl"].splitlines()))
            modes=list(map(json.loads,data["conditions.jsonl"].splitlines()))
            req=list(map(json.loads,data["requests.jsonl"].splitlines()))
            require(info["run"]==name and cfg["dataset"]==ds and cfg["model"]==model and
                    len(src)==count and len({s["id"] for s in src})==count and
                    len({s["clip_id"] for s in src})==clips and
                    [m["condition"] for m in modes]==cfg["conditions"]==info["conditions"] and
                    len(req)==info["records"]==count*2 and
                    [(r["task_id"],r["state"]) for r in req]==
                    [(c+"/"+s["id"],"planned") for s in src for c in info["conditions"]],"R5 plan")
            expected.append(f"{name} {clips} {count} {2*count}")
    require(stdout.read_text("utf8").splitlines()==expected,"R5 registration log")

def cpu(q):
    checks=0
    for folder,group in GROUPS.items():
        path=RECORDS/folder
        events=path/"events.jsonl"
        rows=[json.loads(x) for x in events.read_bytes().splitlines()]
        require(tuple(r["number"] for r in rows)==JOBS[group],"unexpected segment")
        for r in rows:
            n=r["number"]
            job=q[n]
            require(r["command"]==job["command"] and r["script_sha256"]==job["script_sha256"]==
                    digest(ROOT/job["script"]),"changed recipe "+str(n))
            require(r["seconds"]>=0 and datetime.fromisoformat(r["started_utc"])<=
                    datetime.fromisoformat(r["finished_utc"]),"bad clock")
            if folder=="pc-frozen-a1":
                require(r["exit"]!=0 and "failure" in r and "log_withheld" in r,"failure not recorded")
                continue
            f=path/f"{n}.stdout"
            require(r["exit"]==0 and digest(f)==r["log_sha256"],"bad PC job "+str(n))
            if n in (483,484):
                base=EXP/("frame_dino" if n==483 else "frame_mix")/"plan"
                for line in f.read_text("utf8").splitlines()[-3:]:
                    name,h=line.split()
                    require(digest(base/name)==h,"changed plan "+name)
            elif n in PREPARED:
                data={k:gzip.decompress((path/str(n)/(k+".gz")).read_bytes()) for k in r["prepared"]}
                require(set(data)=={"manifest.json","conditions.jsonl","pools.jsonl","requests.jsonl","sources.jsonl"}
                        and {k:sha(v) for k,v in data.items()}==r["prepared"],"plan hash")
                m=json.loads(data["manifest.json"])
                require(m["run_id"]==PREPARED[n] and m["config"]["pool_sha256"]==sha(data["pools.jsonl"])
                        and m["config"]["requests_sha256"]==sha(data["requests.jsonl"]),"plan identity")
            elif n==1102:
                r5_plan(path/str(n),f)
            elif n>=622:
                if n%2:
                    require(q[n-1]["command"]==job["command"]+" --save" and
                            f.read_bytes()==(path/f"{n-1}.stdout").read_bytes(),"replay mismatch")
                    base_check(job["command"])
            else:
                a=ast.literal_eval(f.read_text("utf8").strip())
                count=a["frames"]
                require(a["deep"] and a["planned"]==a["images"]==count and a["queries"]==a["arrays"]==5*count
                        and a["records"]==2*count and job["command"].split()[2:]==
                        [a["dataset"],a["clip"],a["part"]],"incomplete deep audit")
                checks+=count
            yield n,folder,r["seconds"],events
    require(checks==2610,"unexpected CPU frame count")

def submissions():
    for path in (RECORDS/"unsubmitted").glob("sg018-*"):
        state=read(path/"observation.json")
        require(state["run_id"]==path.name and state["state"]=="save_error" and
                state["version_number"] is None and state["verified_outputs"]==0 and
                sha(gzip.decompress((path/"source.py.gz").read_bytes()))==state["code_sha256"],
                "wrong failed submission record")
    for path in sorted(RECORDS.glob("sg018-*")):
        s=read(path/"submission.json")
        raw=gzip.decompress((path/"source.py.gz").read_bytes())
        spec=ast.literal_eval(raw.splitlines()[0].decode().removeprefix("SPEC = "))
        require(spec==s["spec"] and spec["base"]==BASE and spec["run_id"]==path.name and
                sha(raw)==s["code_sha256"] and len(raw)==s["code_bytes"],"source mismatch")
        compile(raw,path.name,"exec")
        if not (path/"outcome.json").exists():
            require(not (path/"result.json").exists(),"unconfirmed result")
            continue
        end=read(path/"outcome.json")
        result=(path/"result.json").read_bytes()
        r=json.loads(result)
        require(sha(result)==end["sha256"] and len(result)==end["bytes"] and r["base"]==BASE and
                r["run_id"]==path.name and packed(r)==result,"result mismatch")
        require(r["success"]==(end["scheduler"]=="COMPLETE"),"scheduler/result conflict")
        if not r["success"]:continue
        out=r["outputs"]
        if spec["stage"].startswith("media"):
            ds=spec.get("dataset","tum")  # original media worker predated Ego support
            counts=out["counts"]
            require(sum(counts.values())==dict(tum=8903,ego=7959)[ds] and len(out["files"])==len(counts)+2
                    and out["index_sha256"]==sha(packed(dict(run_id=path.name,files=out["files"]))),"input mismatch")
        if "media_run" in spec:
            parent=read(RECORDS/spec["media_run"]/"result.json")
            require(parent["success"] and parent["outputs"]["index_sha256"]==spec["media_sha256"],"media pin")
        yield path,spec,r

def finished_dino(path,spec,result,plans):
    """Count a GPU/CPU pair only once the whole batch and its raw files have passed."""
    out=result["outputs"]
    devices=result["device"]
    require(isinstance(devices,list) and 1<=len(devices)<=4 and
            allowed_cards(devices),"unverified GPU")
    ds=spec.get("dataset","tum")  # the initial TUM-only code predated the selector
    expected={n:j for n,j in plans.items() if j["args"][0]==ds and j["args"][2] in spec["parts"]}
    rows=out["parts"]
    require(len(rows)==len(expected) and {j["number"] for j in rows}==set(expected),"wrong DINO jobs")
    require(out["exit"] and all(v==0 for v in out["exit"].values()),"worker failed")
    require(all(sum(j[k] for j in rows)==v for k,v in out["counts"].items()),"DINO totals")
    loads={}
    for row in rows:
        n=row["number"]
        j=expected[n]
        receipt=path/f"job-{n:04d}.json"
        require(receipt.is_file() and digest(receipt)==row["receipt_sha256"],"missing DINO receipt "+str(n))
        rec=read(receipt)
        require(all(rec[k]==v for k,v in j.items()) and
                all(row[k]==rec[k] for k in ("number","verify","archive","gpu","run_s","verify_s","verify_exit"))
                and rec["run_exit"]==rec["verify_exit"]==0 and rec["device"]==devices[int(row["gpu"])],
                "incorrect job "+str(n))
        a=rec["audit"]
        f=j["frames"]
        require(sha(packed(a))==rec["audit_sha256"] and a["deep"] and a["planned"]==a["images"]==a["frames"]==f
                and a["queries"]==5*f==a["arrays"]+a.get("failed_queries",0) and a["records"]==2*f
                and [a["dataset"],a["clip"],a["part"]]==j["args"] and a["run"]+".zip"==row["archive"]["name"]
                and all(row[k]==a[k] for k in ("frames","queries","arrays","nodes","records"))
                and a["geometry"]==row["edges"] and a.get("failed_queries",0)==row["failed"],
                "audit mismatch "+str(n))
        require(rec["summary"]["first_open"] is None and rec["summary"]["logical_tasks"]==7*f,"open tasks")
        loads[row["gpu"]]=loads.get(row["gpu"],0)+rec["model_loads"]
        archive=path/f"archive-{n:04d}.json"
        if archive.is_file():
            cached=read(archive)
            require(cached["number"]==n and cached["archive"]==rec["archive"] and cached["npz"]>=a["arrays"]
                    and cached["predictions"]==a["predictions"],"archive mismatch "+str(n))
            observed=path/f"pc-replay-{n:04d}.json"
            if observed.exists():
                replayed=read(observed)
                require(replayed["number"]==n and replayed["sha256"]==rec["archive"]["sha256"] and
                        replayed["audit"]==a and replayed["verify_s"]>0,"inconsistent offline replay")
            times=matched.times(path/f"times-{n:04d}.tsv.gz")
            require(len(times)==a["attempts"] and len({x["attempt"] for x in times})==len(times) and
                    len({x["task"] for x in times})==5*f and
                    all(x["task"].startswith("D/"+a["clip"]+"_") and float(x["seconds"])>=0 for x in times),
                    "wrong timing rows "+str(n))
            yield n,path.name,row["run_s"],receipt
            yield j["verify"],path.name,row["verify_s"],receipt
    require(len(loads)==len(devices) and all(v==1 for v in loads.values()),"wrong model load count")

def verify(write=False):
    q=queue()
    preflight_ego.verify(q)
    frame_jobs.table(q,write)
    plans=planned()
    rows=list(prior(q))+list(cpu(q))
    accepted=list(submissions())
    repeat_dino.verify()
    colab=[]
    if any(RECORDS.glob("sg021-*")):
        import sys
        sys.path.insert(0,str(HERE.parent/"021"))
        import collect_colab
        colab=list(collect_colab.submissions())
        print("confirmed Colab continuations",len(colab))
    rows.extend(stage_index.collect(accepted+colab,q,write))
    if colab:
        import timing as gpu_timing
        import continuations
        import matched_limits
        matched_limits.verify(matched_limits.ISSUES.read_bytes())
        import view_inputs
        view_inputs.check(view_inputs.DETAIL.read_bytes())
        gpu_timing.table(write)
        continuations.table(write)
    stage_pairs.table(write)
    local_storage.recorded(local_plan.table(write))
    rows.extend(stage_assess.collect(q,{r[0] for r in rows}))
    stage_repeat.verify()
    rows.extend(direct_assess.collect(q))
    rows.extend(pc_archive.collect(q))
    rows.extend(pc_archive.collect(q,pc_archive.GAP))
    rows.extend(local_archive.collect(q))
    rows.extend(one_archive.collect(q))
    rows.extend(one_assess.collect(q, set(range(1, 473)) | {r[0] for r in rows}))
    rows.extend(local_rank_evidence.collect(q))
    local_pairs.table(write)
    for path,spec,result in accepted:
        if spec["stage"]=="rank-ego":
            require(any(x[0]==477 for x in rows),"missing job 477")
            rows.extend(rank_check.collect(path,q,write))
        if "dino-" in spec["stage"]:
            rows.extend(finished_dino(path,spec,result,plans))
            if "shuffle" in spec["parts"] and all((path/f"archive-{j['number']:04d}.json").is_file()
                                                  for j in result["outputs"]["parts"]):
                paired=matched.compare(spec.get("dataset","tum"))
                print("matched K2/K4 inputs",paired["dataset"],paired["requests"])
        if spec["stage"].startswith("lookup-"):
            rows.extend(reports.collect(path,spec,result,q))
            stability.audit(spec["dataset"],write)
    nums={r[0] for r in rows}
    require(len(nums)==len(rows) and nums.isdisjoint(range(1,473)),"double counted")
    for model in "QG":
        for source in pc_archive.SOURCES.values():
            sealed,_=direct.verified(model,quiet=True,source=source)
            if sealed:print(source.number,model,"pairs with sealed responses",len(sealed),"of",source.frames)
            if source.number in nums:require(len(sealed)==source.frames,"incomplete direct evidence")
    refine_checkpoint.input_table()
    require("verifyQ" in refine_checkpoint.check_saved(), "missing Qwen refinement checkpoint")
    if pc_archive.GAP.refinement.exists():
        refine_checkpoint.input_table(source=pc_archive.GAP)
        refine_checkpoint.check_saved(source=pc_archive.GAP)
        refine_pairs.table(write,pc_archive.GAP)
    edge_repetition.table(write)
    direct_graphs.table(write)
    if pc_archive.GAP.dest.exists():
        edge_repetition.table(write,pc_archive.GAP)
        box_direct.table(write)
        box_refinement.table(write)
        box_paths.table(write)
    refine_pairs.table(write)
    out=io.StringIO()
    w=csv.writer(out,delimiter="\t",lineterminator="\n")
    w.writerow(["number","run_id","seconds","command","evidence","sha256"])
    for n,rid,t,p in sorted(rows):
        w.writerow([n,rid,t,q[n]["command"],p.relative_to(ROOT).as_posix(),digest(p)])
    target=HERE/"completed.tsv"
    throughput.table(write)
    telemetry.table(write)
    parallel.table(write)
    search_index.table({n:q[n]["command"] for n in nums},write)
    if write:target.write_bytes(out.getvalue().encode())
    require(target.read_bytes()==out.getvalue().encode(),"stale completed.tsv")
    print("scheduled DINO partitions",len(plans),"confirmed Kaggle applications",len(accepted))
    print("baseline",472,"additions",len(nums),"total",472+len(nums),"remaining",len(q)-472-len(nums))
    return nums

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="rebuild the supplemental index")
    verify(parser.parse_args().write)
